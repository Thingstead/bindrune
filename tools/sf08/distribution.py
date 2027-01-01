"""Offline D23 distribution integration over supplied snapshots. Never run a member."""
from contextlib import contextmanager
from dataclasses import dataclass
import os
from pathlib import Path
import re
import stat
import tarfile
from tempfile import TemporaryDirectory
import zlib

from spikes.sf09a.run import check
from . import candidate, manifest, packaging

PRODUCT = "bindrune"
SOURCES = {"source": "bindrune-source", "source-offline": "bindrune-offline-source"}
MODES = {PRODUCT: 0o755, "LICENSE": 0o644, "README.md": 0o644, packaging.NOTICES: 0o644}


@dataclass(frozen=True)
class Profile:
    """Caller-supplied expectations, never inferred from the downloaded set."""
    policy: manifest.Policy
    targets: tuple[str, ...]
    version: str
    revision: str
    recipe: str
    qualifications: dict[str, str]
    executables: dict[str, str]


@dataclass(frozen=True)
class Limits:
    stored: int          # All managed bytes, including both metadata files
    expanded: int        # All uncompressed tar bytes, including framing
    members: int         # Regular files across all archives
    member_bytes: int    # Maximum single file

    def __post_init__(self):
        check(all(type(v) is int and v > 0 for v in vars(self).values()), "invalid limits")


def _names(profile):
    check(profile.policy is manifest.Policy.BINDRUNE, "distribution requires Bindrune policy")
    targets = profile.targets
    check(targets and targets == tuple(t for t in candidate.TARGETS if t in targets)
          and set(targets) == profile.qualifications.keys() == profile.executables.keys(),
          "target selection")
    return {key: f"{PRODUCT}_{profile.version}_{key.replace('/', '_')}.tar.gz"
            for key in (*targets, *SOURCES)}


def _paths(tree):
    """Reject aliases and file/directory collisions, including on case-folding hosts."""
    seen = {}
    for name in tree:
        parts = name.split("/")
        check(re.fullmatch(r"[A-Za-z0-9_./+-]+", name) and len(name) <= 1024
              and len(parts) <= 64 and all(len(p) <= 255 and p.lower() not in
              {"", ".", "..", ".git"} for p in parts), "unsafe member path")
        for i in range(1, len(parts)+1):
            prefix = "/".join(parts[:i])
            value = (prefix, i == len(parts))
            check(seen.setdefault(prefix.lower(), value) == value, "member path collision")


def _native(target, data):
    if target == "linux/amd64":
        check(len(data) >= 64 and data[:7] == b"\x7fELF\x02\x01\x01"
              and data[16:20] == b"\x02\x00\x3e\x00", "Linux AMD64 header")
    else:
        check(target == "darwin/arm64" and len(data) >= 32
              and data[:8] == bytes.fromhex("cffaedfe 0c000001")
              and data[12:16] == b"\x02\0\0\0", "Darwin ARM64 header")


def _modules(inventory, notices):
    """Accept the pinned Go vendor and Markdown table dialects without replacements."""
    modules, listed = {}, {}
    current = None
    for line in inventory.decode("utf-8").splitlines():
        if line.startswith("# "):
            match = re.fullmatch(r"# ([A-Za-z0-9._+/-]+) (v[0-9]+\.[0-9]+\.[0-9]+[-.0-9A-Za-z+]*)", line)
            check(match is not None, "unsupported module header")
            current, version = match.groups()
            check(current not in modules, "duplicate module")
            modules[current] = version
        elif line.startswith("##"):
            check(current and re.fullmatch(r"## (explicit|(?:explicit; )?go [0-9]+(?:\.[0-9]+){1,2})",
                                           line), "unsupported module metadata")
        else:
            check(current and (line == current or line.startswith(current + "/"))
                  and re.fullmatch(r"[A-Za-z0-9._+/-]+", line), "invalid module package")
    for line in notices.decode("utf-8").splitlines():
        if "|" not in line or line in ("| Module | Version | Terms |", "|---|---|---|"):
            continue
        match = re.fullmatch(r"\| (\S+) \| (\S+) \| ([^|]+) \|", line)
        check(match and match[3].strip(), "unsupported module notice")
        check(match[1] not in listed, "duplicate module notice")
        listed[match[1]] = match[2]
    check(modules and modules == listed, "module inventory")
    return modules


def _check_contents(profile, trees):
    source, offline = trees["source"], trees["source-offline"]
    check(all(source.get(k, (None, b""))[1] for k in
              ("LICENSE", packaging.NOTICES, "go.mod", "go.sum")), "incomplete source")
    check(all(k.split("/")[0].lower() != "vendor" and offline.get(k) == entry
              for k, entry in source.items()), "source drift")
    extra = offline.keys() - source.keys()
    check(all(k.startswith("vendor/") and offline[k][0] == 0o644 for k in extra)
          and "vendor/modules.txt" in extra, "offline inventory")
    modules = _modules(offline["vendor/modules.txt"][1], source[packaging.NOTICES][1])
    required = {f"vendor/{m}/LICENSE" for m in modules}
    if "go.yaml.in/yaml/v4" in modules:
        required.add("vendor/go.yaml.in/yaml/v4/NOTICE")
    required.update(f"vendor/{m}/PATENTS" for m in modules
                    if m in ("golang.org/x/sync", "golang.org/x/sys", "golang.org/x/time"))
    check(required <= extra, "vendor licenses")
    for target in profile.targets:
        tree = trees[target]
        check({k: mode for k, (mode, _) in tree.items()} == MODES
              and all(data.strip() for _, data in tree.values())
              and tree["LICENSE"] == source["LICENSE"], "native layout")
        notices = tree[packaging.NOTICES][1]
        check(notices.startswith(source[packaging.NOTICES][1])
              and all(offline[k][1].strip() and b"## " + k.encode() + b"\n\n" + offline[k][1] in notices
                      for k in extra
                      if k.rsplit("/", 1)[-1] in {"LICENSE", "NOTICE", "PATENTS"}), "notices")
        binary = tree[PRODUCT][1]
        check(packaging.sha(binary) == profile.executables[target], "executable digest")
        _native(target, binary)


def _header(root, name, mode, size):
    entry = tarfile.TarInfo(f"{root}/{name}")
    entry.mode, entry.size = mode, size
    return entry.tobuf(format=tarfile.PAX_FORMAT)


def _round(size, unit):
    return ((size + unit - 1) // unit) * unit


def _sizes(members, names, limits):
    """Derive exact tar bounds from independent descriptors before inflating anything."""
    check(members.keys() == names.keys() and sum(map(len, members.values())) <= limits.members,
          "archive set or member count")
    sizes = {}
    for key, tree in members.items():
        _paths(tree)
        total = 1024  # Two zero blocks before record padding
        for name, (mode, length, digest) in tree.items():
            check(mode in (0o644, 0o755) and type(length) is int and 0 <= length <= limits.member_bytes
                  and re.fullmatch("[0-9a-f]{64}", digest), "member descriptor")
            total += len(_header(SOURCES.get(key, PRODUCT), name, mode, length)) + _round(length, 512)
        sizes[key] = _round(total, tarfile.RECORDSIZE)
    check(sum(sizes.values()) <= limits.expanded, "expanded byte limit")
    return sizes


def build(profile, limits, *, binaries, guides, source, vendor, notices):
    """Produce synthetic managed bytes from in-memory inputs, without selecting a revision."""
    names = _names(profile)
    check(binaries.keys() == guides.keys() == set(profile.targets), "unexpected build targets")
    check("LICENSE" in source and not source.keys() & vendor.keys(), "source input")
    trees = {t: {PRODUCT: (0o755, binaries[t]), "README.md": (0o644, guides[t]),
                 "LICENSE": source["LICENSE"], packaging.NOTICES: (0o644, notices)}
             for t in profile.targets}
    trees.update({"source": source, "source-offline": source | vendor})
    members = {k: {path: (mode, len(data), packaging.sha(data))
                   for path, (mode, data) in tree.items()} for k, tree in trees.items()}
    _sizes(members, names, limits)
    _check_contents(profile, trees)
    assets, items = {}, []
    for key, name in names.items():
        data = packaging.pack(SOURCES.get(key, PRODUCT), trees[key])
        assets[name] = data
        item = dict(kind=key, filename=name, bytes=len(data), sha256=packaging.sha(data))
        if key in profile.targets:
            system, arch = key.split("/")
            item.update(kind="binary", os=system, architecture=arch,
                        qualificationSha256=profile.qualifications[key],
                        executableSha256=profile.executables[key])
        items.append(item)
    raw = candidate.encode(dict(schemaVersion="v1alpha2", product=PRODUCT, version=profile.version,
                                channel="alpha", source=dict(repository=candidate.REPO,
                                revision=profile.revision), toolchain=dict(go=packaging.GO),
                                recipeSha256=profile.recipe, artifacts=items))
    manifest.validate(raw, policy=profile.policy, targets=profile.targets)
    assets[candidate.MANIFEST] = raw
    assets["SHA256SUMS"] = candidate.checksums(assets)
    check(sum(map(len, assets.values())) <= limits.stored, "stored byte limit")
    return assets


def _unpack(data, size, root, expected):
    # Never ask a tar parser to follow attacker-controlled paths, links or size fields.
    check(data[:10] == bytes.fromhex("1f8b08000000000002ff"), "gzip header")
    stream = zlib.decompressobj(31)
    try:
        raw = stream.decompress(data, size + 1)
    except zlib.error as exc:
        raise ValueError("invalid gzip") from exc
    check(stream.eof and not stream.unused_data and len(raw) == size, "gzip framing or size")
    pos, tree = 0, {}
    for name, (mode, length, digest) in sorted(expected.items()):
        header = _header(root, name, mode, length)
        check(raw.startswith(header, pos), "unexpected tar member or metadata")
        pos += len(header)
        content = raw[pos:pos+length]
        end = pos + _round(length, 512)
        check(len(content) == length and packaging.sha(content) == digest
              and not any(raw[pos+length:end]), "member digest or padding")
        pos = end
        tree[name] = mode, content
    check(not any(raw[pos:]), "unexpected tar suffix")
    return tree


def _verify(assets, profile, limits, pins, members):
    names = _names(profile)
    check(type(assets) is dict, "expected an inventory of unique files")
    files = assets.copy()
    check(files.keys() == pins.keys() == {*names.values(), candidate.MANIFEST, "SHA256SUMS"},
          "managed file inventory")
    check(all(type(data) is bytes for data in files.values())
          and sum(map(len, files.values())) <= limits.stored, "snapshot or stored byte limit")
    for name, data in files.items():
        check(pins[name] == (len(data), packaging.sha(data)) and type(pins[name][0]) is int,
              "independent asset pin")
    sums = files.pop("SHA256SUMS")
    expected = b"".join(f"{packaging.sha(files[k])}  {k}\n".encode() for k in sorted(files))
    check(sums == expected, "checksum set")
    raw = files.pop(candidate.MANIFEST)
    manifest.validate(raw, policy=profile.policy, targets=profile.targets)
    doc = candidate.parse(raw)
    check(candidate.encode(doc) == raw and doc["version"] == profile.version
          and doc["source"]["revision"] == profile.revision
          and doc["recipeSha256"] == profile.recipe, "manifest binding")
    sizes = _sizes(members, names, limits)
    trees = {}
    for (key, name), item in zip(names.items(), doc["artifacts"], strict=True):
        data = files[name]
        check(item["filename"] == name and (item["bytes"], item["sha256"]) == pins[name],
              "artifact binding")
        if key in profile.targets:
            check(item["qualificationSha256"] == profile.qualifications[key]
                  and item["executableSha256"] == profile.executables[key], "target evidence")
        trees[key] = _unpack(data, sizes[key], SOURCES.get(key, PRODUCT), members[key])
    _check_contents(profile, trees)
    return trees


@contextmanager
def extract(assets, parent, *, select, profile, limits, pins, members):
    """Verify the complete snapshot, then stage one tree under a trusted private parent."""
    trees = _verify(assets, profile, limits, pins, members)
    check(select in trees, "unselected archive")
    parent = Path(parent)
    info = parent.lstat()
    check(parent == parent.resolve(strict=True) and stat.S_ISDIR(info.st_mode)
          and info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700, "private parent")
    tree = trees[select]
    with TemporaryDirectory(dir=parent) as temp:
        root = Path(temp) / SOURCES.get(select, PRODUCT)
        directories = {Path(".")}
        for name in tree:
            directories.update(Path(name).parents)
        for relative in sorted(directories):
            directory = root / relative
            directory.mkdir(mode=0o700)
            directory.chmod(0o755)
        for name, (mode, data) in tree.items():
            path = root / name
            with path.open("xb") as out:
                out.write(data)
                os.fchmod(out.fileno(), mode)
        paths = {path.relative_to(root) for path in root.rglob("*")}
        check(paths | {Path(".")} == directories | {Path(k) for k in tree}, "staged inventory")
        for relative in directories:
            info = (root / relative).lstat()
            check(stat.S_ISDIR(info.st_mode) and stat.S_IMODE(info.st_mode) == 0o755, "directory")
        for name, (mode, data) in tree.items():
            path = root / name
            info = path.lstat()
            check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size == len(data)
                  and stat.S_IMODE(info.st_mode) == mode, "unexpected staged entry")
            with path.open("rb") as staged:
                content = staged.read(len(data) + 1)
            check(content == data, "staged content")
            if select in profile.targets and name == PRODUCT:
                check(packaging.sha(content) == profile.executables[select], "staged executable")
                _native(select, content)
        yield root
