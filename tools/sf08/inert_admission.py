"""One synthetic inert-v1 trial per disposable journal. No service adapter or authority."""
from dataclasses import asdict, dataclass
import json
import re

from . import inert_reader as reader
from .inert_reader import positive, require


@dataclass(frozen=True)
class Approval:
    serial: int
    sha: str
    workflow: int
    workflow_digest: str
    operator: int
    approver: int
    verifier: int
    opens: int
    cutoff: int


@dataclass(frozen=True)
class Observation:
    sha: str
    tip: str
    workflow: int
    workflow_digest: str
    operator: int
    run: int
    job: int
    now: int
    protected: bool
    no_bypass: bool
    empty_listing: bool
    exclusive: bool
    repository: int = 1503681681
    owner: int = 22893356
    branch: str = "refs/heads/main"
    event: str = "workflow_dispatch"
    attempt: int = 1
    public: bool = True


@dataclass(frozen=True)
class Receipt:
    serial: int
    verifier: int
    run: int
    attempt: int
    job: int
    artifact: int
    digest: str
    step: str
    independently_bound: bool


def canonical(record):
    return json.dumps(asdict(record), sort_keys=True, allow_nan=False)


def prepare(db, approval):
    """Independent fixture setup only. A journal cannot be reset by another setup."""
    a = approval
    require(type(a) is Approval and all(positive(v) for v in
            (a.serial, a.workflow, a.operator, a.approver, a.verifier, a.cutoff)))
    require(len({a.operator, a.approver, a.verifier}) == 3)
    require(type(a.opens) is int and 0 <= a.opens < a.cutoff)
    for value, width in ((a.sha, 40), (a.workflow_digest, 64)):
        require(type(value) is str and re.fullmatch(f"[a-f0-9]{{{width}}}", value))
    with db:
        db.execute("CREATE TABLE trial (id INTEGER PRIMARY KEY CHECK(id=1), "
                   "approval TEXT, state TEXT, observation TEXT)")
        db.execute("CREATE TABLE unverified (phase TEXT PRIMARY KEY, hints TEXT)")
        db.execute("INSERT INTO trial VALUES(1, ?, 'unused', NULL)", (canonical(a),))


def identifiers(source):
    # Untrusted reconciliation hints only. Never persist payloads, URLs or headers.
    if type(source) not in (Observation, Receipt, reader.Pin):
        return {}
    result = {}
    for field in ("run", "attempt", "job", "artifact"):
        value = getattr(source, field, None)
        if positive(value):
            result[field] = value
    digest = getattr(source, "digest", None)
    if type(digest) is str and re.fullmatch("[a-f0-9]{64}", digest):
        result["digest"] = digest
    return result


def claim(db, approval, state, **sources):
    # Persist refusal first. Crash, cancellation and malformed facts burn this slot.
    require(db.isolation_level is not None and not db.in_transaction)
    with db:
        db.execute("BEGIN IMMEDIATE")
        changed = db.execute("UPDATE trial SET state='quarantined' "
                             "WHERE id=1 AND approval=? AND state=?",
                             (canonical(approval), state))
        require(changed.rowcount == 1)
        hints = {name: identifiers(record) for name, record in sources.items()}
        db.execute("INSERT INTO unverified VALUES(?, ?)", (state, json.dumps(hints)))
        return db.execute("SELECT observation FROM trial WHERE id=1").fetchone()[0]


def advance(db, state, observation):
    with db:
        result = db.execute("UPDATE trial SET state=?, observation=? "
                            "WHERE id=1 AND state='quarantined'", (state, canonical(observation)))
        require(result.rowcount == 1)


def check(a, o):
    require(type(a) is Approval and type(o) is Observation)
    require(positive(o.run) and positive(o.job) and type(o.now) is int
            and a.opens <= o.now < a.cutoff)
    expected = Observation(a.sha, a.sha, a.workflow, a.workflow_digest, a.operator,
                           o.run, o.job, o.now, True, True, True, True)
    require(canonical(o) == canonical(expected))


def reserve(db, approval, observation):
    claim(db, approval, "unused", reservation=observation)
    check(approval, observation)
    advance(db, "reserved", observation)


def recheck(db, approval, observation):
    previous = json.loads(claim(db, approval, "reserved", recheck=observation))
    check(approval, observation)
    require(previous["now"] <= observation.now)
    previous["now"] = observation.now
    require(previous == asdict(observation))
    advance(db, "pending", observation)


def cancel(db, approval):
    """Unknown upload result or incomplete cleanup requires separate reconciliation."""
    with db:
        changed = db.execute("UPDATE trial SET state='quarantined' WHERE id=1 "
                             "AND approval=? AND state IN ('unused','reserved','pending')",
                             (canonical(approval),))
        require(changed.rowcount == 1)


def assess(db, approval, receipt, transfer):
    """Join separately supplied step evidence to the verifier's synthetic snapshots."""
    pin = transfer.get("pin") if type(transfer) is dict else None
    previous = claim(db, approval, "pending", receipt=receipt, service=pin)
    return _assess_claim(db, approval, receipt, transfer, previous)


def _assess_claim(db, approval, receipt, transfer, previous):
    """Internal continuation after the one-use slot is durably quarantined."""
    pin = transfer.get("pin") if type(transfer) is dict else None
    observed = Observation(**json.loads(previous))
    check(approval, observed)
    require(type(pin) is reader.Pin and type(receipt) is Receipt)
    require((pin.sha, pin.workflow, pin.workflow_digest, pin.run, pin.job) ==
            (approval.sha, approval.workflow, approval.workflow_digest, observed.run, observed.job))
    require(pin.start <= observed.now <= pin.created < approval.cutoff)
    expected = Receipt(approval.serial, approval.verifier, observed.run, 1, observed.job,
                       pin.artifact, pin.digest, "transfer", True)
    require(canonical(receipt) == canonical(expected))
    result = reader.verify(**transfer)
    advance(db, "closed", observed)
    return result
