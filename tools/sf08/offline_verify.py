"""Internal SF-08 rehearsal. Caller owns both directories and supplies independent pins."""
from dataclasses import dataclass
import os
from pathlib import Path
import re
import stat

from spikes.sf09a.run import check
from . import artifact_check, distribution, manifest
from .native_rehearsal import LIMITS


@dataclass(frozen=True)
class Comparison:
    target: str
    revision: str
    manifest_sha256: str
    executable_sha256: str
    simulated: bool = True
    eligible: bool = False


def _stamp(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_nlink, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns)


def _inventory(directory, pins):
    found = {}
    with os.scandir(directory) as scan:
        for entry in scan:
            name = entry.name
            check(name in pins and name not in found, "unexpected managed entry")
            info = os.stat(name, dir_fd=directory, follow_symlinks=False)
            check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1
                  and info.st_size == pins[name][0], "managed file type or length")
            found[name] = _stamp(info)
    check(found.keys() == pins.keys(), "incomplete managed inventory")
    return found


def _read(directory, name, stamp, pin):
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    try:
        check(_stamp(os.fstat(fd)) == stamp, "managed file replaced")
        size, digest = pin
        with os.fdopen(fd, "rb", closefd=False) as stream:
            data = stream.read(size + 1)
        check(len(data) == size and artifact_check.sha(data) == digest
              and _stamp(os.fstat(fd)) == stamp, "managed bytes changed")
        return data
    finally:
        os.close(fd)


def compare(folder, scratch, *, expected, target, limits=LIMITS):
    """Read a fixed synthetic Linux set once. No launch, promotion or persistent install."""
    check(type(expected) is artifact_check.Reference and type(limits) is distribution.Limits,
          "independent reference and limits required")
    profile, pins = expected.profile, expected.pins
    check(profile.policy is manifest.Policy.BINDRUNE and target == "linux/amd64"
          and profile.targets == (target,), "expected Linux-only Bindrune v1alpha2 policy")
    check(all(0 < value <= getattr(LIMITS, key) for key, value in vars(limits).items()),
          "rehearsal ceiling")
    check(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+-alpha\.[1-9][0-9]*", profile.version),
          "alpha version required")
    names = {f"bindrune_{profile.version}_{suffix}.tar.gz"
             for suffix in ("linux_amd64", "source", "source-offline")}
    check(type(pins) is dict and pins.keys() == names | {"release-manifest.json", "SHA256SUMS"},
          "expected five managed basenames")
    check(all(type(size) is int and size > 0 and re.fullmatch("[0-9a-f]{64}", digest)
              for size, digest in pins.values())
          and sum(size for size, _ in pins.values()) <= limits.stored, "invalid asset budget")

    folder, scratch = Path(folder), Path(scratch)
    for root in (folder, scratch):
        info = root.lstat()
        check(root == root.resolve(strict=True) and stat.S_ISDIR(info.st_mode)
              and info.st_uid == os.geteuid() and stat.S_IMODE(info.st_mode) == 0o700,
              "expected resolved private directories")
    check(not folder.is_relative_to(scratch) and not scratch.is_relative_to(folder)
          and not folder.samefile(scratch), "overlapping roots")
    original = _stamp(folder.lstat())
    directory = os.open(folder, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        check(_stamp(os.fstat(directory)) == original, "input directory changed")
        inventory = _inventory(directory, pins)
        files = {name: _read(directory, name, stamp, pins[name])
                 for name, stamp in inventory.items()}
        check(inventory == _inventory(directory, pins) and _stamp(folder.lstat()) == original,
              "inventory changed during read")
    finally:
        os.close(directory)

    # Reuse the exact snapshot. The existing verifier checks all three trees before
    # extracting, independently rechecks each staged tree and cleans up on exit.
    artifact_check.verify(files, expected, limits, scratch)
    return Comparison(target, profile.revision, pins["release-manifest.json"][1],
                      profile.executables[target])
