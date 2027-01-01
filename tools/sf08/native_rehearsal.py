"""Local-only M1a rehearsal from two clean clones. No candidate or eligibility output."""
import argparse
from hashlib import sha1
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory

from spikes.sf09a.run import ROOT, check, command
from spikes.sf09e import package as qualification
from . import artifact_check, candidate, distribution, manifest, packaging

VERSION = "0.1.0-alpha.1"  # Illustrative only. No tag lookup or reservation.
LIMITS = distribution.Limits(128 << 20, 256 << 20, 8192, 64 << 20)
FLAGS = ("-trimpath", "-mod=readonly", "-buildvcs=true")


def _clean(source, revision, env):
    check(command("git", "rev-parse", "HEAD", cwd=source, env=env) == revision
          and not command("git", "status", "--porcelain", "--ignored", cwd=source, env=env),
          "wrong or dirty native checkout")


def _reference_source(source):
    # Read the independent checkout, checking each regular file against the Git object.
    tree = {}
    for line in command("git", "ls-tree", "-r", "HEAD", cwd=source).splitlines():
        fields, name = line.split("\t", 1)
        mode, kind, oid = fields.split()
        path = source / name
        check(kind == "blob" and mode in ("100644", "100755") and not path.is_symlink()
              and path.is_file(), "unsupported reference entry")
        content = path.read_bytes()
        check(sha1(f"blob {len(content)}\0".encode() + content).hexdigest() == oid,
              "reference checkout differs from committed source")
        tree[name] = int(mode[-3:], 8), content
    return tree


def seed_cache(shared, private, sums):
    """Copy only cached inputs for the pinned lowercase dependency set. Never fetch."""
    entries = set()
    for line in sums.decode("ascii").splitlines():
        module, version, _ = line.split()
        version = version.removesuffix("/go.mod")
        check(re.fullmatch(r"[a-z0-9./_-]+", module)
              and not {"", ".", ".."}.intersection(module.split("/"))
              and re.fullmatch(r"v[0-9][a-z0-9.+-]*", version), "unsupported cache key")
        entries.add((module, version))
    for module, version in sorted(entries):
        directory = Path("cache/download") / module / "@v"
        (private / directory).mkdir(parents=True, exist_ok=True)
        for suffix in ("info", "mod", "zip", "ziphash"):
            path = directory / f"{version}.{suffix}"
            original = shared / path
            check(original.is_file() and not original.is_symlink(), "incomplete prepared cache")
            shutil.copyfile(original, private / path)


def _vendor(source, destination, env):
    command("go", "mod", "vendor", "-o", destination, cwd=source, env=env)
    command("go", "mod", "verify", cwd=source, env=env)
    files = {}
    for path in destination.rglob("*"):
        check(not path.is_symlink(), "vendor link")
        if not path.is_dir():
            check(path.is_file(), "vendor entry")
            files["vendor/" + path.relative_to(destination).as_posix()] = (0o644, path.read_bytes())
    return files


def generate(work, revision, target, *, reference):
    source, binary = work / "src", work / "bindrune"
    env = dict(PATH=os.environ["PATH"], HOME=str(work), GOCACHE=str(work / "cache"),
               GOMODCACHE=str(work / "modules"), GOTOOLCHAIN="local",
               GOENV="off", GOWORK="off", GOPROXY="off", GONOPROXY="none", GOVCS="*:off",
               CGO_ENABLED="0" if target == "linux/amd64" else "1",
               GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull,
               GIT_ALLOW_PROTOCOL="file", GIT_TERMINAL_PROMPT="0")
    if target == "darwin/arm64":
        env["CC"] = command("go", "env", "CC")
    command("git", "clone", "--quiet", "--local", "--no-hardlinks", "--no-checkout",
            ROOT, source, cwd=work, env=env)
    command("git", "checkout", "--quiet", "--detach", revision, cwd=source, env=env)
    _clean(source, revision, env)
    tree = _reference_source(source) if reference else packaging.export(source)
    seed_cache(Path(command("go", "env", "GOMODCACHE")), work / "modules", tree["go.sum"][1])
    vendor = _vendor(source, work / "vendor", env)
    notices = packaging.notices(tree, vendor)
    command("go", "build", *FLAGS, "-o", binary, "./cmd/bindrune",
            cwd=source, env=env, timeout=600)
    metadata = command("go", "version", "-m", binary, cwd=source, env=env)
    artifact_check.check_stamp(metadata, revision, target)
    _clean(source, revision, env)

    # Retain the single-member digest separately. Never feed this tar to the distributor.
    archive = work / "cli.tar.gz"
    qualification.create(binary, archive)
    data = binary.read_bytes()
    record = dict(revision=revision, target=target, status="pending", reviewed=False,
                  evidence="local-rehearsal", cliSHA256=artifact_check.sha(data),
                  archiveSHA256=artifact_check.sha(archive.read_bytes()))
    guide = (f"# Bindrune {VERSION} · offline rehearsal for {target}\n\n"
             "Unqualified local test build. Verify the independent inventory before extraction.\n"
             "Use ./bindrune --help only after checking the executable. Remove only staged files.\n")
    inputs = dict(source=tree, vendor=vendor, notices=notices,
                  binaries={target: data}, guides={target: guide.encode()})
    return record, inputs


def _help(files, expected, parent):
    target, = expected.profile.targets
    with distribution.extract(files, parent, select=target, profile=expected.profile, limits=LIMITS,
                              pins=expected.pins, members=expected.members) as root:
        path = root / "bindrune"
        stamp = command("go", "version", "-m", path)
        artifact_check.check_stamp(stamp, expected.profile.revision, target)
        artifact_check.check_tree(root, expected.members[target])
        check(artifact_check.sha(path.read_bytes()) == expected.profile.executables[target],
              "changed staged command")
        result = subprocess.run(["./bindrune", "--help"], cwd=root, env={"PATH": ""},
                                stdin=subprocess.DEVNULL, capture_output=True, timeout=20)
        lines = result.stdout.splitlines()
        check(result.returncode == 0 and not result.stderr and len(lines) == 7
              and lines[:2] == [b"Bindrune by Thingstead", b""]
              and all(line.startswith(b"Usage: bindrune ") for line in lines[2:]), "Bindrune help")
        return artifact_check.sha(result.stdout)


def run(revision, target, *, package_only=False):
    check(re.fullmatch("[0-9a-f]{40}", revision) and command("git", "rev-parse", "HEAD") == revision,
          "expected full local HEAD")
    check(target in ("linux/amd64", "darwin/arm64"), "unsupported native target")
    recipe = packaging.recipe()
    check(recipe["target"] == target, "cross-build refused")
    helpers = ("native_rehearsal.py", "distribution.py", "manifest.py", "packaging.py",
               "candidate.py", "artifact_check.py")
    paths = [Path(__file__).with_name(name) for name in helpers]
    paths += [manifest.SPEC / manifest.Policy.BINDRUNE.value, ROOT / "spikes/sf09e/package.py",
              ROOT / "spikes/sf09a/run.py"]
    recipe.update(build="go build " + " ".join(FLAGS) + " ./cmd/bindrune", profile="local-v1alpha2",
                  dependencies="private cache, go mod vendor, go mod verify, GOPROXY=off",
                  implementation={p.relative_to(ROOT).as_posix(): artifact_check.sha(p.read_bytes())
                                  for p in paths})
    with TemporaryDirectory() as tmp:
        parent = Path(tmp).resolve()
        first, second = parent / "reference", parent / "producer"
        first.mkdir()
        second.mkdir()
        row, inputs = generate(first, revision, target, reference=True)
        profile = distribution.Profile(manifest.Policy.BINDRUNE, (target,), VERSION, revision,
                                       artifact_check.sha(candidate.encode(recipe)),
                                       {target: artifact_check.sha(candidate.encode(row))},
                                       {target: row["cliSHA256"]})
        expected = artifact_check.reference(profile, **inputs)
        del inputs
        repeat, inputs = generate(second, revision, target, reference=False)
        check(repeat == row, "native generations disagree")
        files = distribution.build(profile, LIMITS, **inputs)
        artifact_check.verify(files, expected, LIMITS, parent)
        if package_only:
            return dict(scope="v1alpha2 package comparison only", eligible=False,
                        revision=revision, target=target, recipeSha256=profile.recipe,
                        managed=expected.pins, executableSha256=profile.executables[target])
        help_sha = _help(files, expected, parent)
        return dict(scope="offline rehearsal", eligible=False, recipe=recipe, recipeSha256=profile.recipe,
                    qualificationPlaceholder=profile.qualifications[target], observation=row,
                    managed=expected.pins, helpSha256=help_sha)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision")
    parser.add_argument("target", choices=("linux/amd64", "darwin/arm64"))
    parser.add_argument("--package-only", action="store_true",
                        help="compare managed bytes without launching the executable")
    args = parser.parse_args()
    print(json.dumps(run(args.revision, args.target, package_only=args.package_only), sort_keys=True, indent=2))
