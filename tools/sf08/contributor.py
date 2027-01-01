"""SF-08B local contributor rehearsal. Execution belongs to an external denial boundary."""
from base64 import b64decode, b64encode
from binascii import Error as Base64Error
from dataclasses import dataclass
import os
from pathlib import Path
import re
from secrets import token_hex
import shutil
import stat
from tempfile import TemporaryDirectory
from typing import Protocol

from spikes.sf09a.run import check
from . import artifact_check, distribution, manifest
from .artifact_check import sha
from .native_rehearsal import LIMITS

MODULE = "github.com/Thingstead/bindrune"
SDK = "github.com/modelcontextprotocol/go-sdk"
MISSING = f"vendor/{SDK}/mcp"
BASE = "ae3b7ac44f2fc9533f367f5fd8831a68da0c23cf"
BASE_SOURCES = {
    "source": (905946, "a161efb87af6505c9320399817e0e87134b78bfedc4593ba64624681d95a3bc2"),
    "source-offline": (2608850, "59cfb69a36446ca4a2b31d04c03dd9f54ce5bc748338bf58659bd6040541f73f"),
}


@dataclass(frozen=True)
class Plan:
    """Reviewed outside the archive, including the complete target-specific test set."""
    revision: str
    target: str
    recipe: str
    toolchain: str
    packages: tuple[str, ...]


@dataclass(frozen=True)
class Job:
    phase: str
    challenge: str
    root: Path
    scratch: Path
    argv: tuple[str, ...]
    environment: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Guard:
    challenge: str
    target: str
    go: str
    toolchain: str
    observer: str
    denied: bool
    calibrated: bool
    simulated: bool


@dataclass(frozen=True)
class Result:
    guard: Guard
    code: int
    stdout: bytes
    stderr: bytes
    attempts: int
    downloads: int
    complete: bool
    metadata: bytes = b""
    digest: str = ""


class Boundary(Protocol):
    """Trusted independent adapter, never supplied by the package or a report file."""

    def prepare(self, job: Job) -> Guard:
        """Establish native isolation, read-only mounts, external denial and controls."""

    def execute(self, job: Job, guard: Guard) -> Result:
        """Run exactly this job under that guard through child drain and final observation."""


def _sources(files, reference, plan):
    profile = reference.profile
    check(profile.policy is manifest.Policy.BINDRUNE and profile.targets == (plan.target,)
          and plan.target in ("darwin/arm64", "linux/amd64")
          and profile.revision == plan.revision and profile.recipe == plan.recipe
          and re.fullmatch("[0-9a-f]{64}", plan.toolchain), "unreviewed build inputs")
    check(plan.packages and len(set(plan.packages)) == len(plan.packages)
          and all(re.fullmatch(r"(internal|tools)/[a-zA-Z0-9_/-]+", p)
                  for p in plan.packages), "missing or duplicate test inventory")
    sources = {}
    for role in ("source", "source-offline"):
        name = f"bindrune_{profile.version}_{role}.tar.gz"
        check(name in files and type(files[name]) is bytes, "missing source")
        pin = len(files[name]), sha(files[name])
        check(pin == reference.pins.get(name), "independent source digest")
        sources[role] = pin
    if plan.revision == BASE:
        check(sources == BASE_SOURCES, "source drift from M1a rehearsal")
    return sources


def _dependencies(root):
    """Cross-check the reviewed D19 subset. Independent pins authenticate the bytes."""
    modules = distribution._modules((root / "vendor/modules.txt").read_bytes(),
                                    (root / "THIRD_PARTY_NOTICES.md").read_bytes())
    lines = (root / "go.mod").read_text(encoding="utf-8").splitlines()
    fields = [line.split("//", 1)[0].split() for line in lines]
    rows = [row for row in fields if row]
    check(rows[:2] == [["module", MODULE], ["go", "1.26.12"]], "dependency project")
    required = {}
    block = False
    for row in rows[2:]:
        if not block and row == ["require", "("]:
            block = True
        elif block and row == [")"]:
            block = False
        else:
            if not block:
                check(row[0] == "require", "unsupported dependency directive")
                row = row[1:]
            check(len(row) == 2 and row[0] not in required, "dependency entry")
            required[row[0]] = row[1]
    check(not block and SDK in modules and modules == required, "dependency inventory")
    sums = set()
    for line in (root / "go.sum").read_text(encoding="utf-8").splitlines():
        parts = line.split()
        check(len(parts) == 3 and parts[2].startswith("h1:")
              and tuple(parts[:2]) not in sums, "dependency checksum")
        payload = parts[2][3:]
        check(len(payload) == 44, "dependency checksum length")
        try:
            digest = b64decode(payload, validate=True)
        except (Base64Error, ValueError) as exc:
            raise RuntimeError("dependency checksum encoding") from exc
        check(len(digest) == 32 and b64encode(digest).decode("ascii") == payload,
              "noncanonical dependency checksum")
        sums.add(tuple(parts[:2]))
    check(sums == {(k, v + suffix) for k, v in modules.items() for suffix in ("", "/go.mod")},
          "dependency checksum inventory")
    return modules


def _job(phase, root, scratch, target):
    for name in ("home", "tmp"):
        (scratch / name).mkdir(mode=0o700)
    env = dict(HOME=str(scratch / "home"), TMPDIR=str(scratch / "tmp"),
               GOPATH=str(scratch / "gopath"), GOCACHE=str(scratch / "build"),
               GOMODCACHE=str(scratch / "modules"), GOTOOLCHAIN="local", GOFLAGS="",
               GOENV="off", GOWORK="off", GOPROXY="off", GONOPROXY="none", GOVCS="*:off",
               CGO_ENABLED="1" if target == "darwin/arm64" else "0")
    argv = (("go", "test", "-mod=vendor", "-count=1", "./...") if phase == "test" else
            ("go", "build", "-mod=vendor", "-o", str(scratch / "bindrune"), "./cmd/bindrune"))
    return Job(phase, token_hex(24), root, scratch, argv, tuple(sorted(env.items())))


def _run_guarded(job, plan, boundary, tree, mode, observers):
    guard = boundary.prepare(job)
    check(isinstance(guard, Guard) and guard.challenge == job.challenge
          and guard.target == plan.target and guard.go == "go1.26.12"
          and guard.toolchain == plan.toolchain and re.fullmatch("[0-9a-f]{64}", guard.observer)
          and guard.denied is True and guard.calibrated is True
          and type(guard.simulated) is bool and (mode is None or mode is guard.simulated),
          "missing or mismatched external guard")
    check(guard.observer not in observers, "reused observer record")
    observers.add(guard.observer)
    check(set(job.scratch.iterdir()) == {job.scratch / "home", job.scratch / "tmp"}
          and all(p.is_dir() and not p.is_symlink() and not any(p.iterdir())
                  for p in job.scratch.iterdir()), "scratch not empty")
    artifact_check.check_tree(job.root, tree)
    result = boundary.execute(job, guard)
    check(isinstance(result, Result) and result.guard == guard and result.complete is True
          and type(result.attempts) is int and result.attempts == 0
          and type(result.downloads) is int and result.downloads == 0,
          "incomplete observation or network activity")
    modules = job.scratch / "modules"
    check(not os.path.lexists(modules) or
          (not modules.is_symlink() and modules.is_dir() and not any(modules.iterdir())),
          "unexpected module cache")
    return result


def _test_results(raw, packages):
    passed, empty = [], []
    for line in raw.decode("utf-8").splitlines():
        fields = line.split()
        check(len(fields) >= 3 and fields[1].startswith(MODULE + "/"), "invalid test row")
        name = fields[1][len(MODULE)+1:]
        if fields[0] == "?" and fields[2:] == ["[no", "test", "files]"]:
            empty.append(name)
        else:
            check(fields[0] == "ok" and len(fields) == 3 and re.fullmatch(r"[0-9]+\.[0-9]+s", fields[2]),
                  "failed or cached test")
            passed.append(name)
    check(sorted(passed) == sorted(packages) and sorted(empty) == ["cmd/bindrune", "cmd/thingstead-forge"],
          "test inventory mismatch")


def _metadata(raw, target, inventory):
    lines = raw.decode("utf-8").splitlines()
    check(lines and lines[0].endswith(": go1.26.12"), "contributor Go version")
    settings, deps, identity = {}, {}, []
    for line in lines[1:]:
        fields = line.split()
        if fields and fields[0] == "build":
            key, sep, value = line.strip().split(maxsplit=1)[-1].partition("=")
            check(sep and key not in settings and not key.startswith("vcs"), "unexpected build stamp")
            settings[key] = value
        elif fields and fields[0] == "dep":
            check(len(fields) in (3, 4) and fields[1] not in deps, "duplicate or malformed module")
            deps[fields[1]] = fields[2]
        else:
            identity.append(fields)
    check(identity == [["path", MODULE + "/cmd/bindrune"], ["mod", MODULE, "(devel)"]],
          "wrong contributor command")
    system, arch = target.split("/")
    check(settings.get("GOOS") == system and settings.get("GOARCH") == arch
          and settings.get("CGO_ENABLED") == ("1" if system == "darwin" else "0")
          and settings.get("-mod", "vendor") == "vendor", "wrong contributor target or mode")
    check(SDK in deps and deps.items() <= inventory.items(), "unverified dependency versions")
    return dict(settings=settings, modules=deps, stampSha256=sha(raw))


def _grade(job, result, plan, modules):
    output = job.scratch / "bindrune"
    check(type(result.code) is int and type(result.stdout) is bytes and type(result.stderr) is bytes,
          "invalid command result")
    evidence = dict(phase=job.phase, challenge=job.challenge, observer=result.guard.observer,
                    exit=result.code, stdoutSha256=sha(result.stdout), stderrSha256=sha(result.stderr),
                    attempts=result.attempts, downloads=result.downloads)
    if job.phase != "build":
        check(not os.path.lexists(output) and not result.digest and not result.metadata, "unexpected binary")
    if job.phase == "missing":
        reason = f"cannot find module providing package {SDK}/mcp: import lookup disabled by -mod=vendor"
        check(result.code == 1 and not result.stdout
              and re.fullmatch(r"internal/transport/mcp/[^/\s]+\.go:\d+:\d+: " + re.escape(reason) + r"\n?",
                               result.stderr.decode()), "wrong missing SDK failure")
    else:
        check(result.code == 0 and not result.stderr, "contributor command failed")
    if job.phase == "build":
        info = output.lstat()
        check(not result.stdout and stat.S_ISREG(info.st_mode) and info.st_nlink == 1
              and stat.S_IMODE(info.st_mode) in (0o755, 0o700)
              and 0 < info.st_size <= LIMITS.member_bytes, "invalid contributor executable")
        binary = output.read_bytes()
        check(sha(binary) == result.digest, "contributor output mismatch")
        distribution._native(plan.target, binary)
        evidence.update(_metadata(result.metadata, plan.target, modules), executableSha256=result.digest)
    if job.phase == "test":
        _test_results(result.stdout, plan.packages)
    return evidence


def rehearse(files, reference, plan, *, boundary: Boundary | None = None):
    """Consume independent in-memory SF-08A inputs. No unsupervised subprocess fallback."""
    check(boundary is not None, "external denial controller required")
    check(type(files) is dict and all(type(b) is bytes for b in files.values())
          and sum(map(len, files.values())) <= LIMITS.stored, "invalid or oversized assets")
    snapshot = files.copy()
    sources = _sources(snapshot, reference, plan)
    receipts = []
    observers = set()
    simulated = None
    with TemporaryDirectory() as work:
        parent = Path(work).resolve()
        check(all(not os.path.lexists(p / ".git") for p in (parent, *parent.parents)),
              "scratch inside Git checkout")
        artifact_check.verify(snapshot, reference, LIMITS, parent)
        for phase in ("missing", "build", "test"):
            with distribution.extract(snapshot, parent, select="source-offline", profile=reference.profile,
                                      limits=LIMITS, pins=reference.pins, members=reference.members) as root, \
                 TemporaryDirectory(dir=parent) as tmp:
                tree = reference.members["source-offline"]
                modules = _dependencies(root)
                if phase == "missing":
                    check(any(k.startswith(MISSING + "/") and k.endswith(".go") for k in tree),
                          "missing SDK before control")
                    shutil.rmtree(root / MISSING)
                    tree = {k: v for k, v in tree.items() if not k.startswith(MISSING + "/")}
                artifact_check.check_tree(root, tree)
                job = _job(phase, root, Path(tmp), plan.target)
                result = _run_guarded(job, plan, boundary, tree, simulated, observers)
                artifact_check.check_tree(root, tree)
                simulated = result.guard.simulated
                receipts.append(_grade(job, result, plan, modules))
    return dict(scope="local contributor rehearsal", simulated=simulated, eligible=False,
                revision=plan.revision, target=plan.target, recipeSha256=plan.recipe,
                toolchainSha256=plan.toolchain, sources=sources, packages=plan.packages,
                manifestSha256=sha(snapshot["release-manifest.json"]),
                buildFlags=["-mod=vendor"], testFlags=["-mod=vendor", "-count=1"],
                distributionSha256=reference.profile.executables[plan.target],
                contributorSha256=receipts[1]["executableSha256"], receipts=receipts)
