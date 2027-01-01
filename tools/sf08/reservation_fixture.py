"""SF-08B disposable reservation journal. No commands, credentials or execution adapter."""
from contextlib import closing
from dataclasses import dataclass, field
from datetime import date, timedelta
import json
import re
from secrets import token_bytes
import sqlite3
from tempfile import TemporaryDirectory
from pathlib import Path

from jsonschema import ValidationError

from tools.sf08 import operational_fixture as op, test_linux_evidence as model
from tools.sf08.test_linux_evidence import digest, encode, require
from tools.sf08.test_operational_fixture import sign

DOMAIN = b"reservation/synthetic-v1\0"
STEPS = ("preflight", "authorized", "sealed") * 3 + ("closed",)
MAX_EVENT = 32768
# Reservation, nine phase transitions, closure or abort. Include signatures.
RESERVE = 11 * (MAX_EVENT + 64)


def review_date(kind, recorded, *, hold=False, release_end=None):
    """Earliest policy review only. No expiry or deletion action."""
    require(type(recorded) is date and type(hold) is bool, "retention input")
    require(kind in ("success", "failure", "summary", "release"), "category")
    if hold or (kind == "release" and release_end is None):
        return None
    if kind in ("success", "failure"):
        return recorded + timedelta(days=90 if kind == "success" else 180)
    base = release_end if kind == "release" else recorded
    require(type(base) is date and base >= recorded, "release end")
    # Defer February 29 reviews to March 1 in a non-leap year.
    return date(base.year + 2, base.month, 1) + timedelta(days=base.day - 1)


def capacity(total, held, attempts):
    require(all(type(n) is int and n >= 0 for n in (total, held, attempts)), "storage input")
    require(held + attempts * op.MAX_TOTAL <= total, "insufficient capacity")


@dataclass(frozen=True)
class Trust:
    # Independent fixture inputs. Start sequence is inclusive, cutoff exclusive.
    rotations: tuple
    revoked: dict = field(default_factory=dict)

    def active(self, seq):
        starts = [start for start, _ in self.rotations]
        require(starts and starts[0] == 1 and all(type(n) is int for n in starts)
                and starts == sorted(set(starts)), "key history")
        key = next(key for start, key in reversed(self.rotations) if seq >= start)
        cutoff = self.revoked.get(digest(key), None)
        require(cutoff is None or (type(cutoff) is int and seq < cutoff), "revoked")
        return key


def initialize(path):
    path.touch(mode=0o600, exist_ok=False)
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE events(seq INTEGER PRIMARY KEY, raw BLOB NOT NULL, proof BLOB NOT NULL)
                WITHOUT ROWID;
            CREATE TRIGGER no_replace BEFORE INSERT ON events
                WHEN EXISTS(SELECT 1 FROM events WHERE seq=NEW.seq)
                BEGIN SELECT RAISE(ABORT, 'immutable'); END;
            CREATE TRIGGER no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT, 'immutable'); END;
            CREATE TRIGGER no_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT, 'immutable'); END;
        """)


def authenticate(raw, proof, public):
    require(type(raw) is bytes and len(raw) <= MAX_EVENT and type(proof) is bytes
            and len(proof) == 64, "transition size")
    with TemporaryDirectory() as folder:
        message, signature = Path(folder)/"message", Path(folder)/"proof"
        message.write_bytes(op.DOMAIN + DOMAIN + raw)
        signature.write_bytes(proof)
        result = op.openssl("pkeyutl", "-verify", "-rawin", "-pubin", "-inkey", "/dev/stdin",
                            "-in", message, "-sigfile", signature, data=public)
        require(result.returncode == 0, "transition signature")


@dataclass
class History:
    seq: int = 0
    head: str | None = None
    checkpoint: str | None = None
    current: str | None = None
    owner: str | None = None
    step: int = 0
    spent: set = field(default_factory=set)
    challenges: set = field(default_factory=set)
    records: list = field(default_factory=list)
    nonces: list = field(default_factory=list)

    def apply(self, action, attempt, owner, payload, public):
        if action == "reserved":
            require(self.current is None and attempt not in self.spent, "busy or spent")
            require(isinstance(payload, list) and len(payload) == len(set(payload)) == 3
                    and all(re.fullmatch("[a-f0-9]{48}", nonce) for nonce in payload)
                    and not self.challenges.intersection(payload), "spent or invalid challenge")
            self.spent.add(attempt)
            self.challenges.update(payload)
            self.current, self.owner, self.step = attempt, owner, 0
            self.records = []
            self.nonces = payload
            return
        require(self.current == attempt, "no matching reservation")
        if action == "aborted":
            require(isinstance(payload, dict) and set(payload) == {"reason", "evidence"}
                    and payload["reason"] in ("restart", "timeout", "failed", "revoked")
                    and type(payload["evidence"]) is str
                    and len(payload["evidence"]) <= model.LIMIT, "abort reason")
            self.current = None
            return
        require(owner == self.owner, "lost session")
        require(action == STEPS[self.step], "transition order")
        phase = self.step // 3
        if action in ("preflight", "sealed"):
            data = payload.encode("ascii")
            row = model.read_record(data)
            body = row["body"]
            # Only the exact deterministic synthetic trace is permitted in this fixture.
            require(body["challenge"] == self.nonces[phase]
                    and data == model.fixture(attempt)[0][len(self.records)], "phase evidence")
            self.records.append(data)
        elif action == "authorized":
            require(payload == digest(self.records[-1]), "preflight reference")
        else:
            document, proof, closure = payload
            stream = tuple(self.records) + (closure.encode("ascii"),)
            packet = (document.encode("ascii"), bytes.fromhex(proof), stream)
            op.verify(packet, public, attempt, self.checkpoint)
            # Reserve worst-case journal space, including a final failure transition.
            doc = json.loads(document)
            op.budget(doc, len(packet[0]) + 64 + sum(map(len, stream)) + RESERVE)
            self.checkpoint = digest(packet[0])
            self.current = None
        self.step += 1


def transition(state, trust, raw, proof):
    public = trust.active(state.seq + 1)
    authenticate(raw, proof, public)
    event = json.loads(raw.decode("ascii"), parse_float=op.reject_float, parse_constant=op.reject_float)
    action, attempt, owner, payload = (event[k] for k in ("action", "attempt", "owner", "payload"))
    require(all(re.fullmatch("[a-f0-9]{64}", value) for value in (attempt, owner)), "identity")
    require(raw == envelope(state, public, action, attempt, owner, payload), "transition chain")
    state.apply(action, attempt, owner, payload, public)
    state.seq += 1
    state.head = digest(raw)


def envelope(state, public, action, attempt, owner, payload):
    return encode(dict(version="reservation/synthetic-v1", simulated=True, eligible=False,
                       seq=state.seq+1, previous=state.head, context=model.CONTEXT,
                       key=digest(public), action=action, attempt=attempt, owner=owner, payload=payload))


def replay(db, trust, expected_head):
    state = History()
    for seq, raw, proof in db.execute("SELECT seq,raw,proof FROM events ORDER BY seq"):
        require(seq == state.seq + 1, "sequence gap")
        transition(state, trust, raw, proof)
    require(state.head == expected_head, "stale head")
    return state


def read(path, trust, expected_head):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        return replay(db, trust, expected_head)


class Aborted(ValueError):
    """A signed failure consumed the live reservation."""

    def __init__(self, head, reason):
        super().__init__(reason)
        self.head = head


class Session:
    def __init__(self, path, trust, secret):
        self.path, self.trust, self.secret = path, trust, secret
        self._session = token_bytes(32)

    def write(self, expected_head, action, attempt, payload, *, storage=(op.MAX_TOTAL, 0)):
        failure = None
        with closing(sqlite3.connect(self.path.as_uri() + "?mode=rw", uri=True)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            state = replay(db, self.trust, expected_head)
            public = self.trust.active(state.seq + 1)
            if action == "reserved":
                capacity(*storage, 1)
            owner = digest(self._session)
            raw = None
            try:
                raw = envelope(state, public, action, attempt, owner, payload)
                require(len(raw) <= MAX_EVENT, "transition size")
                proof = sign(self.secret, DOMAIN + raw)
                transition(state, self.trust, raw, proof)
            except (ValueError, TypeError, KeyError, AttributeError, RecursionError, OverflowError, ValidationError) as error:
                if state.current != attempt or state.owner != owner or action not in STEPS:
                    raise
                failure = str(error)
                if raw is None:
                    data = "unencodable"
                else:
                    data = payload if isinstance(payload, str) else encode(payload).decode()
                abort = dict(reason="failed", evidence=data)
                failed = envelope(state, public, "aborted", attempt, owner, abort)
                if len(data) > model.LIMIT or len(failed) > MAX_EVENT:
                    abort["evidence"] = "sha256:" + digest(raw)
                    failed = envelope(state, public, "aborted", attempt, owner, abort)
                raw = failed
                proof = sign(self.secret, DOMAIN + raw)
                transition(state, self.trust, raw, proof)
            event = (state.seq, raw, proof)
            inserted = db.execute("INSERT INTO events VALUES (?,?,?)", event)
            require(inserted.rowcount == 1 and db.execute(
                "SELECT seq,raw,proof FROM events ORDER BY seq DESC LIMIT 1").fetchone() == event,
                "event not persisted")
        if failure is not None:
            raise Aborted(digest(raw), failure)
        return digest(raw)
