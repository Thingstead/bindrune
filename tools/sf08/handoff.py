"""Local synthetic D23 Linux handoff. No workflow, executable launch or release path."""
from dataclasses import dataclass
import io
from zipfile import ZipFile, ZipInfo

from spikes.sf09a.run import check
from . import acceptance, artifact_check as artifacts, candidate, distribution, manifest
from .artifact_check import sha
from .candidate import encode

TARGET = "linux/amd64"
MAX_TRANSPORT = 128 << 20
ASSETS = "candidate/assets/"


@dataclass(frozen=True)
class Plan:
    revision: str
    version: str
    executable: str


@dataclass(frozen=True)
class Transport:
    artifact: int
    run: int
    attempt: int
    digest: str


@dataclass(frozen=True)
class Expectations:
    plan: Plan
    original: artifacts.Reference
    final: artifacts.Reference
    final_pins: dict


@dataclass(frozen=True)
class Result:
    assets: dict
    pins: dict
    simulated: bool = True
    eligible: bool = False


def _records(plan, *, final):
    """Fixed inert evidence, distinct from historical and operational records."""
    common = dict(revision=plan.revision, version=plan.version, target=TARGET,
                  simulated=True, eligible=False)
    recipe = encode(dict(common, go="1.26.12", cgo="0", command="./cmd/bindrune"))
    qualification = encode(dict(common, status="pending", reviewed=False, executable=plan.executable,
                                stage="reader" if final else "producer"))
    build = encode(dict(common, recipeSha256=sha(recipe), executable=plan.executable, generations=2))
    return {"recipe.json": recipe, "build.json": build, "qualification.json": qualification}


def _profile(plan, records):
    return distribution.Profile(manifest.Policy.BINDRUNE, (TARGET,), plan.version, plan.revision,
                                sha(records["recipe.json"]), {TARGET: sha(records["qualification.json"])},
                                {TARGET: plan.executable})


def _sidecars(plan, records):
    observation = encode(dict(revision=plan.revision, target=TARGET, simulated=True, eligible=False,
                              frozen=False, publication=False, buildSha256=sha(records["build.json"])))
    return {"observation.json": observation, **{"candidate/" + k: v for k, v in records.items()}}


def _inventory(records, hashes):
    return {"assets/" + name: value for name, value in hashes.items()} | {
        ("linux_amd64-" if name != "recipe.json" else "") + name: sha(data)
        for name, data in records.items()}


def expect(plan, inputs):
    """Reviewer side. Use a separately trusted source snapshot before transport intake."""
    before = _records(plan, final=False)
    after = _records(plan, final=True)
    original = artifacts.reference(_profile(plan, before), **inputs)
    final = artifacts.reference(_profile(plan, after), **inputs)
    pins = {"assets/" + name: digest for name, (_, digest) in final.pins.items()}
    pins.update({"recipe.json": sha(after["recipe.json"]),
                 "linux_amd64-build.json": sha(after["build.json"]),
                 "linux_amd64-qualification.json": sha(after["qualification.json"])})
    return Expectations(plan, original, final, pins)


def pack(entries):
    """Local wire fixture only. Sorted ASCII names, no extras, compression or ZIP64."""
    # ZIP32, no comment, extra fields or data descriptors. Bound the buffer before writing.
    total = 22 + sum(30 + 46 + 2*len(name.encode("ascii")) + len(data)
                     for name, data in entries.items())
    check(total <= MAX_TRANSPORT, "transport limit")
    buffer = io.BytesIO()
    with ZipFile(buffer, "w", allowZip64=False) as archive:
        for name, data in sorted(entries.items()):
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100600 << 16
            archive.writestr(info, data)
    check(buffer.tell() == total, "unexpected ZIP framing")
    return buffer.getvalue()


def produce(plan, limits, first, second):
    """Pack only identical v1alpha2 generations from two supplied in-memory snapshots."""
    records = _records(plan, final=False)
    profile = _profile(plan, records)
    files = distribution.build(profile, limits, **first)
    check(distribution.build(profile, limits, **second) == files, "distribution generation drift")
    return pack(_sidecars(plan, records) | {ASSETS + name: data for name, data in files.items()})


def _origin(raw, meta, run, transport, revision):
    check(type(raw) is bytes and len(raw) <= MAX_TRANSPORT and sha(raw) == transport.digest,
          "transport digest or size")
    try:
        ids = (transport.artifact, transport.run, transport.attempt, meta["id"], run["id"],
               run["run_attempt"], meta["workflow_run"]["id"])
        check(all(type(i) is int and i > 0 for i in ids)
              and (meta["id"], run["id"], run["run_attempt"]) == ids[:3]
              and type(meta["size_in_bytes"]) is int and meta["size_in_bytes"] == len(raw),
              "unreviewed transport identity")
        acceptance.origin(meta, run, revision, str(transport.artifact), transport.digest)
    except (KeyError, TypeError, AttributeError) as error:
        raise RuntimeError("incomplete transport origin") from error


def _read(raw, expected, records):
    """Read only reviewer-sized payloads. Never follow a ZIP offset, name or size from input."""
    descriptors = {ASSETS + name: pin for name, pin in expected.original.pins.items()}
    descriptors.update({name: (len(data), sha(data))
                        for name, data in _sidecars(expected.plan, records).items()})
    check(len(descriptors) == 9, "transport inventory")
    offset = 0
    entries = {}
    for name, (size, digest) in sorted(descriptors.items()):
        # Fixed 30-byte local header followed by the expected ASCII name and stored bytes.
        offset += 30 + len(name.encode("ascii"))
        check(type(size) is int and 0 <= size <= len(raw)-offset, "transport length")
        data = raw[offset:offset+size]
        check(sha(data) == digest, "transport member mismatch")
        entries[name] = data
        offset += size
    # Bind every header, mode, CRC, directory, entry count and end marker before staging.
    check(pack(entries) == raw, "noncanonical transport")
    return {name: entries[ASSETS + name] for name in expected.original.pins}


def receive(raw, meta, run, transport, expected, limits, parent):
    """Verify synthetic origin and independently check a new inventory without modifying input."""
    plan = expected.plan
    _origin(raw, meta, run, transport, plan.revision)
    before, after = _records(plan, final=False), _records(plan, final=True)
    check(expected.original.profile == _profile(plan, before)
          and expected.final.profile == _profile(plan, after)
          and expected.original.members == expected.final.members, "trusted profile mismatch")
    files = _read(raw, expected, before)
    # Validate the whole original snapshot in memory before replacing placeholder metadata.
    distribution._verify(files, expected.original.profile, limits,
                         expected.original.pins, expected.original.members)
    doc = candidate.parse(files[candidate.MANIFEST])
    doc["artifacts"][0]["qualificationSha256"] = sha(after["qualification.json"])
    final = {k: v for k, v in files.items() if k != "SHA256SUMS"}
    final[candidate.MANIFEST] = encode(doc)
    final["SHA256SUMS"] = candidate.checksums(final)
    pins = _inventory(after, {name: sha(data) for name, data in final.items()})
    check(len(pins) == 8 and pins == expected.final_pins, "final reviewer pins")
    artifacts.verify(final, expected.final, limits, parent)
    return Result(final, pins)
