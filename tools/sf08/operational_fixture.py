"""Offline SF-08B test prototype only. No real evidence, key discovery or launch path."""
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess
from tempfile import TemporaryDirectory

from jsonschema import Draft202012Validator

from tools.sf08 import test_linux_evidence as model
from tools.sf08.test_linux_evidence import digest, encode, require

SCHEMA = json.loads(Path(__file__).with_name("operational-checkpoint.schema.json").read_bytes())
VALIDATOR = Draft202012Validator(SCHEMA)
DOMAIN = b"SF08B/disposable-checkpoint/draft-1\0"
OPENSSL = shutil.which("openssl")
MAX_DOCUMENT = 8192
MAX_TOTAL = 2 << 30
LIMITS = dict(cpus=4, memory=8 << 30, scratch=4 << 30, tasks=512, drainMs=60000,
              stdout=16 << 20, stderr=16 << 20, observation=512 << 20)
DEADLINES = (120000, 600000, 900000)


def openssl(*args, data=b""):
    require(OPENSSL is not None, "OpenSSL required for disposable signatures")
    return subprocess.run([OPENSSL, *args], input=data, capture_output=True, timeout=10,
                          env={"OPENSSL_CONF": "/dev/null"})


def reject_float(token):
    raise ValueError("integer encoding required")


def authenticate(raw, signature, public):
    require(type(raw) is bytes and len(raw) <= MAX_DOCUMENT and type(signature) is bytes
            and len(signature) == 64, "envelope size")
    with TemporaryDirectory() as folder:
        message = Path(folder) / "message"
        proof = Path(folder) / "proof"
        message.write_bytes(DOMAIN + raw)
        proof.write_bytes(signature)
        verified = openssl("pkeyutl", "-verify", "-rawin", "-pubin", "-inkey", "/dev/stdin",
                           "-in", message, "-sigfile", proof, data=public)
        require(verified.returncode == 0, "signature")
    doc = json.loads(raw.decode("ascii"), parse_float=reject_float, parse_constant=reject_float)
    require(raw == encode(doc), "canonical encoding")
    VALIDATOR.validate(doc)
    require(doc["key"] == digest(public) and doc["context"] == model.CONTEXT, "identity")
    return doc


def budget(doc, stored):
    require(type(doc["otherBytes"]) is int, "integer")
    total = stored + doc["otherBytes"]
    require([u["phase"] for u in doc["usage"]] == list(model.PHASES), "phase inventory")
    for usage, deadline in zip(doc["usage"], DEADLINES):
        require(not usage["overflow"], "overflow")
        for name, maximum in dict(LIMITS, elapsedMs=deadline).items():
            require(type(usage[name]) is int and usage[name] <= maximum, "phase budget")
        total += usage["stdout"] + usage["stderr"] + usage["observation"]
    require(total <= MAX_TOTAL, "attempt budget")


def inspect(packet, public, expected, previous):
    raw, signature, stream = packet
    doc = authenticate(raw, signature, public)
    require(doc["attempt"] == expected and doc["previous"] == previous, "attempt chain")
    require(type(stream) is tuple and len(stream) == len(doc["records"]), "inventory")
    challenges = []
    for data, head in zip(stream, doc["records"]):
        row = model.read_record(data)
        require(digest(data) == head and row["attempt"] == expected
                and row["context"] == model.CONTEXT, "original")
        if row["body"]["kind"] == "preflight":
            challenges.append(row["body"]["challenge"])
    return doc, challenges


def verify(packet, public, expected, previous):
    """Read-only evidence checks. Admission and replay state belong to the journal."""
    doc, _ = inspect(packet, public, expected, previous)
    raw, signature, stream = packet
    require(doc["status"] == "complete", "aborted")
    budget(doc, len(raw) + len(signature) + sum(map(len, stream)))
    checkpoint = model.Checkpoint(expected, tuple(doc["records"]))
    return model.verify(stream, checkpoint, expected)


def initialize(path):
    # Only the disposable fixture owner creates an empty journal.
    path.touch(exist_ok=False, mode=0o600)
    with closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE log (seq INTEGER PRIMARY KEY, attempt TEXT UNIQUE, head TEXT UNIQUE,
                              document BLOB, signature BLOB, replay INTEGER);
            CREATE TABLE originals (seq INTEGER NOT NULL, position INTEGER NOT NULL,
                                    data BLOB NOT NULL, PRIMARY KEY(seq, position)) WITHOUT ROWID;
            CREATE TABLE spent (challenge TEXT PRIMARY KEY) WITHOUT ROWID;
        """)
        # REPLACE may bypass delete triggers on a fresh connection.
        conflicts = {
            "log": "seq=NEW.seq OR attempt=NEW.attempt OR head=NEW.head",
            "originals": "seq=NEW.seq AND position=NEW.position",
            "spent": "challenge=NEW.challenge",
        }
        for table, conflict in conflicts.items():
            db.execute(f"""CREATE TRIGGER block_{table}_INSERT BEFORE INSERT ON {table}
                           WHEN EXISTS (SELECT 1 FROM {table} WHERE {conflict})
                           BEGIN SELECT RAISE(ABORT, 'append only'); END""")
            for action in ("UPDATE", "DELETE"):
                db.execute(f"""CREATE TRIGGER block_{table}_{action} BEFORE {action} ON {table}
                               BEGIN SELECT RAISE(ABORT, 'append only'); END""")


def append(path, packet, public, expected, previous):
    """Consume authenticated attempts before grading, including interrupted prefixes."""
    _, challenges = inspect(packet, public, expected, previous)
    raw, signature, stream = packet
    with closing(sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        require(not db.execute("SELECT 1 FROM log WHERE attempt=?", (expected,)).fetchone(), "spent attempt")
        tail = db.execute("SELECT head FROM log ORDER BY seq DESC LIMIT 1").fetchone()
        require((tail[0] if tail else None) == previous, "stale head")
        replay = False
        for challenge in challenges:
            if db.execute("SELECT 1 FROM spent WHERE challenge=?", (challenge,)).fetchone():
                replay = True
            else:
                db.execute("INSERT INTO spent VALUES (?)", (challenge,))
        seq = db.execute("INSERT INTO log(attempt,head,document,signature,replay) VALUES (?,?,?,?,?)",
                         (expected, digest(raw), raw, signature, replay)).lastrowid
        db.executemany("INSERT INTO originals VALUES (?,?,?)",
                       [(seq, i, data) for i, data in enumerate(stream)])
    return digest(raw)


def read_latest(path, public, expected, previous, trusted_head):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        prior, seen, attempts = None, set(), set()
        latest = None
        for index, (seq, attempt, head, raw, signature, replay) in enumerate(
                db.execute("SELECT seq,attempt,head,document,signature,replay FROM log ORDER BY seq"), 1):
            require(index == seq and head == digest(raw) and attempt not in attempts, "history")
            attempts.add(attempt)
            stream = tuple(data for data, in db.execute(
                "SELECT data FROM originals WHERE seq=? ORDER BY position", (seq,)))
            latest = (raw, signature, stream)
            _, challenges = inspect(latest, public, attempt, prior)
            reused = len(set(challenges)) != len(challenges) or bool(seen.intersection(challenges))
            require(replay == int(reused), "replay index")
            seen.update(challenges)
            prior = head
        require(latest is not None and prior == trusted_head, "checkpoint rollback")
        require(seen == {row[0] for row in db.execute("SELECT challenge FROM spent")}, "spent index")
        require(not reused, "spent challenge")
    return verify(latest, public, expected, previous)
