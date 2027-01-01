"""Independent byte expectations for a single-target, local D23 rehearsal."""
from dataclasses import dataclass
import gzip
from hashlib import sha256
import io
import json
from pathlib import Path
import stat
import tarfile

from spikes.sf09a.run import check
from . import distribution, manifest


def sha(blob):
    return sha256(blob).hexdigest()


def check_stamp(text, revision, target):
    lines = text.splitlines()
    check(lines and lines[0].endswith(": go1.26.12"), "unexpected Go version")
    settings = {}
    paths = []
    for line in lines[1:]:
        parts = line.split(maxsplit=1)
        if len(parts) == 2 and parts[0] == "path":
            paths.append(parts[1])
        if len(parts) == 2 and parts[0] == "build":
            name, _, value = parts[1].partition("=")
            check(name not in settings, "duplicate build setting")
            settings[name] = value
    system, arch = target.split("/")
    expected = {"-trimpath": "true", "GOOS": system, "GOARCH": arch,
                "CGO_ENABLED": "0" if target == "linux/amd64" else "1",
                "vcs": "git", "vcs.revision": revision, "vcs.modified": "false"}
    check(paths == ["github.com/Thingstead/bindrune/cmd/bindrune"]
          and expected.items() <= settings.items(), "wrong command, revision, target or build flags")


def _archive_pin(root, tree):
    # Reconstruct framing from expected files, without reading a producer archive.
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode="wb", filename="", mtime=0, compresslevel=9) as stream:
        for path, (mode, content) in sorted(tree.items()):
            info = tarfile.TarInfo(root + "/" + path)
            info.size = len(content)
            info.mode = mode
            stream.write(info.tobuf(format=tarfile.PAX_FORMAT))
            stream.write(content)
            stream.write(bytes(-len(content) % 512))
        stream.write(bytes(1024))
        stream.write(bytes(-stream.tell() % 10240))
    raw = buffer.getvalue()
    return len(raw), sha(raw)


@dataclass(frozen=True)
class Reference:
    profile: distribution.Profile
    pins: dict
    members: dict


def reference(profile, *, binaries, guides, source, vendor, notices):
    """Derive expected names, modes, digests and metadata before receiving managed files."""
    check(profile.policy is manifest.Policy.BINDRUNE and len(profile.targets) == 1,
          "one native Bindrune target required")
    target, = profile.targets
    check(target in ("darwin/arm64", "linux/amd64") and binaries.keys() == guides.keys() == {target}
          and not source.keys() & vendor.keys(), "reference inventory")
    binary = binaries[target]
    check(sha(binary) == profile.executables[target], "reference executable")
    native = {"bindrune": (0o755, binary), "README.md": (0o644, guides[target]),
              "LICENSE": (0o644, source["LICENSE"][1]), "THIRD_PARTY_NOTICES.md": (0o644, notices)}
    members, pins, rows = {}, {}, []
    for key, root, tree in ((target, "bindrune", native), ("source", "bindrune-source", source),
                            ("source-offline", "bindrune-offline-source", {**source, **vendor})):
        name = f"bindrune_{profile.version}_{key.replace('/', '_')}.tar.gz"
        members[key] = {k: (mode, len(data), sha(data)) for k, (mode, data) in tree.items()}
        size, digest = pins[name] = _archive_pin(root, tree)
        row = dict(kind=key, filename=name, bytes=size, sha256=digest)
        if key == target:
            system, arch = target.split("/")
            row.update(kind="binary", os=system, architecture=arch,
                       qualificationSha256=profile.qualifications[target], executableSha256=sha(binary))
        rows.append(row)
    doc = dict(schemaVersion="v1alpha2", product="bindrune", channel="alpha", version=profile.version,
               source=dict(repository="Thingstead/bindrune", revision=profile.revision),
               recipeSha256=profile.recipe, toolchain={"go": "1.26.12"}, artifacts=rows)
    raw = (json.dumps(doc, sort_keys=True, separators=(",", ":")) + "\n").encode()
    pins["release-manifest.json"] = len(raw), sha(raw)
    sums = "".join(f"{pins[k][1]}  {k}\n" for k in sorted(pins)).encode("ascii")
    pins["SHA256SUMS"] = len(sums), sha(sums)
    return Reference(profile, pins, members)


def check_tree(root, expected):
    """Walk only expected directories and inspect links without following them."""
    directories = {prefix for name in expected for prefix in Path(name).parents}
    pending = [root]
    found = set()
    while pending:
        path = pending.pop()
        relative = path.relative_to(root)
        info = path.lstat()
        mode = stat.S_IMODE(info.st_mode)
        if stat.S_ISDIR(info.st_mode):
            check(relative in directories and mode == 0o755, "independent directory mismatch")
            pending.extend(path.iterdir())
            continue
        name = relative.as_posix()
        check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and name in expected
              and (mode, info.st_size) == expected[name][:2], "independent file mismatch")
        with path.open("rb") as stream:
            data = stream.read(info.st_size + 1)
        check(len(data) == info.st_size and sha(data) == expected[name][2], "independent member bytes")
        found.add(name)
    check(found == expected.keys(), "independent staged inventory")


def verify(files, expected, limits, parent):
    """Check all raw pins first. No execution or writes to the supplied artifacts."""
    check(type(files) is dict and files.keys() == expected.pins.keys(), "unexpected managed file set")
    check(all(type(blob) is bytes for blob in files.values())
          and sum(map(len, files.values())) <= limits.stored, "stored byte limit")
    for name, data in files.items():
        check(expected.pins[name] == (len(data), sha(data)), f"independent pin mismatch: {name}")
    for selection in (*expected.profile.targets, "source", "source-offline"):
        with distribution.extract(files, parent, select=selection, profile=expected.profile,
                                  pins=expected.pins, members=expected.members, limits=limits) as root:
            check_tree(root, expected.members[selection])
