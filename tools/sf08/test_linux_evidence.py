"""Synthetic SF-08B reader tests. No controller, subprocesses, keys or real evidence."""
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import unittest

from jsonschema import Draft202012Validator, ValidationError

SCHEMA = json.loads(Path(__file__).with_name("linux-evidence.schema.json").read_bytes())
VALIDATOR = Draft202012Validator(SCHEMA)
PHASES = ("missing", "build", "test")
LIMIT = 4096


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("ascii")


def digest(raw):
    return sha256(raw).hexdigest()


def pin(value):
    return digest(encode(value))


# Fixed stand-ins for independently reviewed originals. No paths or executable inputs.
CONTEXT = pin(["linux/amd64", "go1.26.12", "CGO_ENABLED=0", "synthetic-revision",
               "source-A", "offline-A", "recipe-A", "packages-A", "toolchain-A",
               "policy-A", "observer-A", "limits-A"])
JOBS = {phase: pin([CONTEXT, phase, "argv", "env", "tree", "scratch"]) for phase in PHASES}
RESULTS = {
    "missing": pin(["missing SDK in vendor mode", "no-output"]),
    "build": pin(["binary-A", "metadata-A", "empty-streams"]),
    "test": pin(["uncached-packages-A", "empty-stderr"]),
}


@dataclass(frozen=True)
class Checkpoint:
    """Supplied separately by the test. Models an authenticated, immutable operator view."""
    attempt: str
    heads: tuple
    writer: str = "operator"
    authenticated: bool = True


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def read_record(raw):
    require(type(raw) is bytes and len(raw) <= LIMIT, "record limit")
    record = json.loads(raw.decode("ascii"))
    require(encode(record) == raw, "noncanonical")
    VALIDATOR.validate(record)
    for key in ("sequence", "exit", "produced", "lost", "attempts", "downloads", "cacheWrites", "survivors"):
        source = record if key == "sequence" else record["body"]
        require(key not in source or type(source[key]) is int, "integer")
    return record


def verify_control(control, challenge, side):
    request = pin([challenge, side, "synthetic/module/@v/list"])
    lifetime = pin([challenge, side, "registry-client"])
    events = control["events"]
    require(control["token"] == request and len(events) == 7
            and events[:4] == ["quiet", "socket-denied", "connect-denied", "child-denied"], "calibration")
    for row, event in zip(events[4:], ("registry-dispatch", "registry-denied", "no-delivery")):
        require(row == dict(event=event, request=request, lifetime=lifetime), "calibration")


def verify(stream, checkpoint, expected_attempt):
    """Read-only simulated reconciliation. Only complete fixture traces can return."""
    require(checkpoint.authenticated is True and checkpoint.writer == "operator"
            and checkpoint.attempt == expected_attempt, "custody")
    require(len(stream) == len(checkpoint.heads) == 7, "incomplete")
    previous = None
    bodies = []
    for index, raw in enumerate(stream):
        record = read_record(raw)
        require(digest(raw) == checkpoint.heads[index], "checkpoint")
        require(record["attempt"] == expected_attempt and record["context"] == CONTEXT
                and record["sequence"] == index and record["previous"] == previous, "chain")
        bodies.append(record["body"])
        previous = checkpoint.heads[index]

    challenges = set()
    for index, phase in enumerate(PHASES):
        pre, seal = bodies[2*index:2*index+2]
        require(pre["kind"] == "preflight" and seal["kind"] == "seal"
                and pre["phase"] == seal["phase"] == phase, "order")
        challenge = pre["challenge"]
        require(challenge not in challenges and challenge == seal["challenge"]
                and seal["receipt"] == checkpoint.heads[2*index], "receipt")
        challenges.add(challenge)
        require(pre["job"] == JOBS[phase] and pre["isolated"] and pre["inherited"], "boundary")
        verify_control(pre["before"], challenge, "before")
        verify_control(seal["after"], challenge, "after")
        events = seal["events"]
        require(seal["attempts"] == seal["downloads"] == seal["cacheWrites"] == 0
                and not {"denied", "delegated", "download", "cache-write"}.intersection(events), "activity")
        expected = ["launch", "child", "child-exit", "exit"]
        if phase == "build":
            expected.append("metadata")
        require(seal["continuous"] and seal["produced"] == len(events)
                and seal["lost"] == seal["survivors"] == 0 and events == expected + ["drain"], "coverage")
        require(seal["exit"] == (1 if phase == "missing" else 0)
                and seal["result"] == RESULTS[phase], "result")
    closure = bodies[-1]
    seals = list(checkpoint.heads[1:6:2])
    require(closure["kind"] == "closure" and closure["seals"] == seals
            and closure["summary"] == pin([expected_attempt, CONTEXT, seals, RESULTS])
            and closure["disposed"] and closure["status"] == "complete", "closure")
    return {"simulated": True, "eligible": False}


def control(nonce, side):
    token = pin([nonce, side, "synthetic/module/@v/list"])
    events = ["quiet", "socket-denied", "connect-denied", "child-denied"]
    for name in ("registry-dispatch", "registry-denied", "no-delivery"):
        events.append(dict(event=name, lifetime=pin([nonce, side, "registry-client"]), request=token))
    return dict(token=token, events=events)


def fixture(attempt, alter=lambda i, row: None, abort_after=None, interrupt=None, replay=False):
    """Append a synthetic log. Inject faults before hashing so all later links remain valid."""
    stream, heads = (), ()

    def append(body):
        record = dict(version="sf08b-linux-simulation/v1", simulated=True, eligible=False,
                      attempt=attempt, context=CONTEXT, sequence=len(stream),
                      previous=heads[-1] if heads else None, body=body)
        alter(len(stream), record)
        raw = encode(record)
        return stream + (raw,), heads + (digest(raw),)

    for phase in PHASES:
        nonce = pin([attempt, "missing" if replay else phase])[:48]
        stream, heads = append(dict(kind="preflight", phase=phase, challenge=nonce, job=JOBS[phase],
                                    target="linux/amd64", go="go1.26.12", cgo="0", isolated=True,
                                    inherited=True, before=control(nonce, "before")))
        if interrupt == phase:
            return stream, Checkpoint(attempt, heads)
        events = ["launch", "child", "child-exit", "exit", "drain"]
        if phase == "build":
            events.insert(-1, "metadata")
        stream, heads = append(dict(kind="seal", phase=phase, challenge=nonce, receipt=heads[-1],
                                    after=control(nonce, "after"), events=events, produced=len(events),
                                    attempts=0, downloads=0, cacheWrites=0, lost=0, survivors=0, continuous=True,
                                    exit=int(phase == "missing"), result=RESULTS[phase]))
        if phase == abort_after:
            break
    seals = list(heads[1::2])
    stream, heads = append(dict(kind="closure", seals=seals, disposed=True,
                                status="aborted" if abort_after else "complete",
                                summary=pin([attempt, CONTEXT, seals, RESULTS])))
    return stream, Checkpoint(attempt, heads)


class LinuxEvidence(unittest.TestCase):
    attempt = pin("fixture-A")

    def reject(self, index, change, reason=None):
        def alter(i, row):
            if i == index:
                change(row)

        stream, checkpoint = fixture(self.attempt, alter)
        with self.subTest(index=index, reason=reason):
            if reason is None:
                with self.assertRaises(ValidationError):
                    verify(stream, checkpoint, self.attempt)
            else:
                with self.assertRaisesRegex(ValueError, reason):
                    verify(stream, checkpoint, self.attempt)

    def test_schema_and_simulation_only(self):
        Draft202012Validator.check_schema(SCHEMA)
        stream, checkpoint = fixture(self.attempt)
        self.assertEqual(verify(stream, checkpoint, self.attempt), dict(simulated=True, eligible=False))
        for bad in (dict(version="other"), dict(simulated=False), dict(eligible=True), dict(extra=True)):
            self.reject(0, lambda r: r.update(bad))
        for bad in (dict(target="darwin/arm64"), dict(go="go1.26.4"), dict(cgo="1"), dict(extra=1)):
            self.reject(0, lambda r: r["body"].update(bad))
        self.reject(1, lambda r: r["body"].update(exit=True))
        self.reject(1, lambda r: r["body"].update(lost=0.0), "integer")
        self.reject(3, lambda r: r["body"].pop("result"))
        self.reject(6, lambda r: r["body"].update(extra=True))

    def test_bound_and_unique_encoding(self):
        raw = fixture(self.attempt)[0][0]
        for bad in (b" " + raw, b'{"eligible":false,' + raw[1:], b"x"*(LIMIT+1)):
            with self.assertRaisesRegex(ValueError, "noncanonical|limit"):
                read_record(bad)

    def test_custody_and_replay(self):
        stream, checkpoint = fixture(self.attempt)
        other, stale = fixture(pin("fixture-B"))
        for anchor in (stale, Checkpoint(self.attempt, checkpoint.heads, authenticated=False),
                       Checkpoint(self.attempt, checkpoint.heads, writer="reader")):
            with self.assertRaisesRegex(ValueError, "custody"):
                verify(stream, anchor, self.attempt)
        for altered in (stream[:-1], stream + stream[-1:], stream[::-1], stream[:1]*7,
                        stream[:2] + other[2:]):
            with self.assertRaisesRegex(ValueError, "incomplete|checkpoint"):
                verify(altered, checkpoint, self.attempt)

    def test_chain_and_job_binding(self):
        for bad in (dict(context=pin("wrong")), dict(previous=None), dict(sequence=0),
                    dict(attempt=pin("replay"))):
            self.reject(2, lambda r: r.update(bad), "chain")
        for bad in (dict(isolated=False), dict(inherited=False), dict(job=JOBS["test"])):
            self.reject(2, lambda r: r["body"].update(bad), "boundary")
        self.reject(4, lambda r: r["body"].update(phase="missing"), "order")
        self.reject(3, lambda r: r["body"].update(receipt=pin("wrong")), "receipt")
        self.reject(5, lambda r: r["body"].update(challenge="a"*48), "receipt")

    def test_each_control_on_both_sides(self):
        for i in range(6):
            key = "after" if i % 2 else "before"
            self.reject(i, lambda r: r["body"].pop(key))
            self.reject(i, lambda r: r["body"][key].update(token=pin("stale")), "calibration")
            for offset in range(7):
                self.reject(i, lambda r: r["body"][key]["events"].pop(offset), "calibration")
            self.reject(i, lambda r: r["body"][key]["events"].reverse(), "calibration")
            self.reject(i, lambda r: r["body"][key]["events"][-1].update(event="delivered"), "calibration")

    def test_registry_attribution(self):
        for i in range(6):
            key, opposite = ("after", "before") if i % 2 else ("before", "after")
            for position in (4, 5, 6):
                for field in ("request", "lifetime"):
                    def substitute(row):
                        body = row["body"]
                        other = control(body["challenge"], opposite)
                        body[key]["events"][position][field] = other["events"][position][field]

                    self.reject(i, substitute, "calibration")

    def test_consistently_replayed_challenge(self):
        stream, checkpoint = fixture(self.attempt, replay=True)
        with self.assertRaisesRegex(ValueError, "receipt"):
            verify(stream, checkpoint, self.attempt)

    def test_even_denied_or_late_activity_fails(self):
        for i in (1, 3, 5):
            for event in ("denied", "delegated", "download", "cache-write"):
                self.reject(i, lambda r: r["body"]["events"].insert(-1, event), "activity")
            for key in ("attempts", "downloads", "cacheWrites"):
                self.reject(i, lambda r: r["body"].update({key: 1}), "activity")

    def test_loss_and_teardown(self):
        for i in (1, 3, 5):
            for bad in (dict(lost=1), dict(produced=0), dict(survivors=1), dict(continuous=False)):
                self.reject(i, lambda r: r["body"].update(bad), "coverage")
            for event in ("timeout", "restart", "survivor"):
                self.reject(i, lambda r: r["body"]["events"].append(event), "coverage")
            self.reject(i, lambda r: r["body"]["events"].pop(), "coverage")
        self.reject(3, lambda r: r["body"]["events"].remove("metadata"), "coverage")

    def test_bad_order_and_missing_events_with_matching_counts(self):
        for i in (1, 3, 5):
            for fault in ("reorder", "drain", "child-exit", "metadata"):
                if fault == "metadata" and i != 3:
                    continue

                def mutate(row):
                    events = row["body"]["events"]
                    if fault == "reorder":
                        events[1:3] = events[1:3][::-1]
                    else:
                        events.remove(fault)
                    row["body"]["produced"] = len(events)

                self.reject(i, mutate, "coverage")

    def test_preflight_failure_or_interruption(self):
        for index, phase in enumerate(PHASES):
            for isolated in (True, False):
                def stop(i, row):
                    if i == index*2:
                        row["body"]["isolated"] = isolated

                stream, checkpoint = fixture(self.attempt, stop, interrupt=phase)
                self.assertEqual(len(stream), index*2 + 1)
                last = read_record(stream[-1])["body"]
                self.assertEqual((last["kind"], last["phase"], last["isolated"]),
                                 ("preflight", phase, isolated))
                with self.assertRaisesRegex(ValueError, "incomplete"):
                    verify(stream, checkpoint, self.attempt)

    def test_transient_cache_write_with_loss(self):
        def transient(i, row):
            if i == 1:
                body = row["body"]
                body["events"].insert(-1, "cache-write")
                body.update(cacheWrites=1, lost=1, produced=len(body["events"]) + 1)

        stream, checkpoint = fixture(self.attempt, transient, abort_after="missing")
        self.assertEqual(len(stream), 3)
        seal = read_record(stream[1])["body"]
        self.assertIn("cache-write", seal["events"])
        self.assertEqual((seal["cacheWrites"], seal["lost"], seal["downloads"]), (1, 1, 0))
        with self.assertRaisesRegex(ValueError, "incomplete"):
            verify(stream, checkpoint, self.attempt)
        self.reject(1, lambda r: transient(1, r), "activity")

    def test_aborted_prefix_retains_failure_without_later_jobs(self):
        for index, phase in enumerate(PHASES):
            def fail(i, row):
                if i == index*2 + 1:
                    row["body"].update(survivors=1, continuous=False)

            stream, checkpoint = fixture(self.attempt, fail, abort_after=phase)
            records = [read_record(raw) for raw in stream]
            self.assertEqual(len(records), index*2 + 3)
            self.assertEqual(records[-2]["body"]["survivors"], 1)
            self.assertEqual(records[-1]["body"]["status"], "aborted")
            self.assertEqual(records[-1]["body"]["seals"], list(checkpoint.heads[1:-1:2]))
            with self.assertRaisesRegex(ValueError, "incomplete|coverage"):
                verify(stream, checkpoint, self.attempt)

    def test_result_and_closure(self):
        for i in (1, 3, 5):
            self.reject(i, lambda r: r["body"].update(exit=2), "result")
            self.reject(i, lambda r: r["body"].update(result=pin("other")), "result")
        for bad in (dict(summary=pin("other")), dict(disposed=False), dict(status="aborted")):
            self.reject(6, lambda r: r["body"].update(bad), "closure")
        self.reject(6, lambda r: r["body"]["seals"].reverse(), "closure")
