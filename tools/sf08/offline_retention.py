"""Synthetic Linux retention v1. In-memory comparison only, never an Actions reader."""
from dataclasses import dataclass
import re

from spikes.sf09a.run import check
from . import distribution, handoff
from .artifact_check import sha
from .candidate import encode

NAME = "bindrune-rehearsal-v1.zip"
WORKFLOW = ".github/workflows/retain-bindrune-linux-rehearsal.yml"
MAX_TRANSPORT = 128 << 20
MAX_SIDECAR = 1 << 20
LIMITS = distribution.Limits(128 << 20, 256 << 20, 8192, 64 << 20)


@dataclass(frozen=True)
class Pins:
    """Independently supplied fixture identity. Times are integer UTC seconds."""
    run: int
    artifact: int
    created: int
    expires: int
    outer: str
    inner: str


@dataclass(frozen=True)
class Comparison:
    outer: str
    inner: str
    inventory: tuple
    simulated: bool = True
    eligible: bool = False


def snapshot(plan, pins, size):
    """Expected normalized facts, including the job result and the full artifact count."""
    return dict(simulated=True, owner=22893356, repository="Thingstead/bindrune",
                repository_id=1503681681, head_owner=22893356, head_repository="Thingstead/bindrune",
                head_repository_id=1503681681, artifact_repository_id=1503681681,
                artifact_head_repository_id=1503681681, branch="main", artifact_branch="main",
                protected=True, tip=plan.revision, checkout=plan.revision,
                revision=plan.revision, head_sha=plan.revision, artifact_sha=plan.revision,
                workflow=WORKFLOW, event="workflow_dispatch", run=pins.run, artifact_run=pins.run,
                attempt=1, conclusion="success", compare_job="success", count=1, artifact=pins.artifact,
                name=f"bindrune-unqualified-linux-amd64-{plan.revision}-{pins.run}-1",
                created=pins.created, expires=pins.expires, expired=False, size=size,
                digest="sha256:" + pins.outer)


def _sidecars(plan, run, reference):
    check(type(plan.revision) is str and re.fullmatch("[0-9a-f]{40}", plan.revision), "revision")
    check(type(run) is int and 0 < run < 2**63, "run ID")
    records = handoff._records(plan, final=False)
    check(reference.profile == handoff._profile(plan, records), "untrusted profile")
    extra = {"candidate/" + name: data for name, data in records.items()}
    extra["observation.json"] = encode(dict(
        transport="synthetic-retention-v1", simulated=True, eligible=False, frozen=False,
        publication=False, run=run, attempt=1, revision=plan.revision, target=handoff.TARGET,
        buildSha256=sha(records["build.json"])))
    check(all(len(data) <= MAX_SIDECAR for data in extra.values()), "sidecar limit")
    return extra


def _verify(files, reference):
    # Includes full archive/member inspection. No staged files or executable launch.
    distribution._verify(files, reference.profile, LIMITS, reference.pins, reference.members)


def produce(plan, run, first, second, reference):
    """Seal only the bytes that agreed across both generations and the external reference."""
    extra = _sidecars(plan, run, reference)
    files = distribution.build(reference.profile, LIMITS, **first)
    check(files == distribution.build(reference.profile, LIMITS, **second), "generation drift")
    _verify(files, reference)
    inner = handoff.pack(extra | {handoff.ASSETS + k: v for k, v in files.items()})
    outer = handoff.pack({NAME: inner})
    check(len(outer) <= MAX_TRANSPORT, "transport limit")
    return outer


def _origin(raw, meta, pins, plan, now):
    check(type(raw) is bytes and 0 < len(raw) <= MAX_TRANSPORT, "wire limit")
    check(all(type(i) is int and 0 < i < 2**63 for i in (pins.artifact, pins.run)), "identity")
    check(all(type(t) is int for t in (pins.created, pins.expires, now))
          and 0 <= pins.created <= now < pins.expires <= pins.created + 7*86400, "expiry")
    check(all(type(d) is str and re.fullmatch("[0-9a-f]{64}", d) for d in (pins.outer, pins.inner))
          and sha(raw) == pins.outer, "transport digest")
    expected = snapshot(plan, pins, len(raw))
    check(type(meta) is dict and meta.keys() == expected.keys()
          and all(type(meta[k]) is type(v) and meta[k] == v for k, v in expected.items()),
          "service facts")


def _read(raw, descriptors):
    # Trust only independently specified lengths and ASCII names. Rebuilding the complete
    # stored ZIP binds local and central headers, CRCs, offsets, modes and the end record.
    entries = {}
    offset = 0
    for name, (size, digest) in sorted(descriptors.items()):
        offset += 30 + len(name.encode("ascii"))
        check(type(size) is int and 0 < size <= len(raw) - offset, "entry bounds")
        data = raw[offset:offset + size]
        check(sha(data) == digest, "entry digest")
        entries[name] = data
        offset += size
    check(handoff.pack(entries) == raw, "noncanonical envelope")
    return entries


def compare(raw, meta, pins, plan, reference, now):
    """Return a simulated inventory only. No filesystem, clock, API or release authority."""
    _origin(raw, meta, pins, plan, now)
    extra = _sidecars(plan, pins.run, reference)
    descriptors = {name: (len(data), sha(data)) for name, data in extra.items()}
    descriptors.update({handoff.ASSETS + name: pin for name, pin in reference.pins.items()})
    check(len(descriptors) == 9, "inventory")
    # Stored ZIP32 uses 22 end bytes plus 30 local and 46 central bytes per entry.
    size = 22 + sum(76 + 2*len(k.encode("ascii")) + n for k, (n, _) in descriptors.items())
    check(size + 22 + 76 + 2*len(NAME) == len(raw), "envelope length")
    inner = _read(raw, {NAME: (size, pins.inner)})[NAME]
    entries = _read(inner, descriptors)
    _verify({k: entries[handoff.ASSETS + k] for k in reference.pins}, reference)
    return Comparison(pins.outer, pins.inner, tuple(sorted(descriptors.items())))
