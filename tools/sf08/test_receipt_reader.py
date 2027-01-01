"""One synthetic finalized transaction. No service adapter or real identities."""
from dataclasses import asdict, replace
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from . import inert_admission as journal
from .inert_reader import GOLD, Pin, require
from .operational_fixture import openssl
from .test_inert_transfer import attempt, wrap
from .test_linux_evidence import digest, encode
from .test_operational_fixture import identity

DOMAIN = b"bindrune.inert-receipt/v1\0"
LIMIT = 16384
APPROVAL = journal.Approval(1, "a"*40, 2, "b"*64, 10, 11, 12, 1, 3)
OBSERVED = journal.Observation("a"*40, "a"*40, 2, "b"*64, 10, 3, 4, 1,
                               True, True, True, True)
# Frozen separately from the submitted envelope and readback snapshots.
PIN = Pin("a"*40, 2, "b"*64, 3, 4, 5,
          "46373cfbe9ee5eedb8498de0be6c68576db24f73e6c5a72fa4e0108e1640a907",
          302, 1, 2, 3, 86400000000002)
RECEIPT = journal.Receipt(1, 12, 3, 1, 4, 5, PIN.digest, "transfer", True)


def expected(public):
    return dict(version="bindrune.inert-receipt/v1", simulated=True, eligible=False,
                issuer="fixture-storage", key=digest(public), audience="fixture-reader",
                event="final-7", sequence=7, previous=digest(b"checkpoint-6"), issued=3,
                approval=asdict(APPROVAL), policy=digest(b"fixture-policy"), nonce="n-1",
                dispatch="workflow_dispatch", visibility="public", grant="exclusive-1",
                workflowPath="tools/sf08/inert-transfer.yml", revision=PIN.sha,
                action="cf430e030ddbb5b0abf93d22962f4752f3646cd9", image=digest(b"fixture-image"),
                step="transfer", ordinal=3, instance="step-3-A", transaction="storage-5",
                service="fixture", name=f"bindrune-inert-v1-{PIN.sha}-3-1", storage=asdict(PIN),
                completed=2, layer="outer-zip", content=digest(GOLD))


def read(db, envelope, trusted_public, transfer):
    pin = transfer.get("pin") if type(transfer) is dict else None
    previous = journal.claim(db, APPROVAL, "pending", service=pin)
    require(type(pin) is Pin and pin == PIN)
    require(type(envelope) is bytes and 64 < len(envelope) <= LIMIT)
    signature, raw = envelope[:64], envelope[64:]
    # One closed canonical vector. Never parse producer JSON or select its key.
    require(raw == encode(expected(trusted_public)))
    with TemporaryDirectory() as tmp:
        message, proof = Path(tmp) / "message", Path(tmp) / "proof"
        message.write_bytes(DOMAIN + raw)
        proof.write_bytes(signature)
        result = openssl("pkeyutl", "-verify", "-rawin", "-pubin", "-inkey", "/dev/stdin",
                         "-in", message, "-sigfile", proof, data=trusted_public)
        require(result.returncode == 0)
    return journal._assess_claim(db, APPROVAL, RECEIPT, transfer, previous)


class ReceiptReader(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "attempt.db"
        self.db = self.connect()
        self.key, self.public = identity()
        self.transfer = attempt(wrap())
        self.doc = expected(self.public)
        journal.prepare(self.db, APPROVAL)
        journal.reserve(self.db, APPROVAL, OBSERVED)
        journal.recheck(self.db, APPROVAL, replace(OBSERVED, now=2))

    def connect(self):
        db = sqlite3.connect(self.path)
        self.addCleanup(db.close)
        return db

    def sign(self, raw, domain=DOMAIN):
        with TemporaryDirectory() as tmp:
            message = Path(tmp) / "message"
            message.write_bytes(domain + raw)
            result = openssl("pkeyutl", "-sign", "-rawin", "-inkey", "/dev/stdin",
                             "-in", message, data=self.key)
            result.check_returncode()
            return result.stdout + raw

    def consumed(self, state):
        self.db.close()
        reopened = self.connect()
        self.assertEqual(reopened.execute("SELECT state FROM trial").fetchone(), (state,))
        with self.assertRaises(ValueError):
            read(reopened, self.sign(encode(self.doc)), self.public, attempt(wrap()))

    def test_finalization_once(self):
        result = read(self.db, self.sign(encode(self.doc)), self.public, self.transfer)
        self.assertTrue(result["simulated"])
        self.assertFalse(result["eligible"])
        self.consumed("closed")

    def test_interrupt_after_claim(self):
        with patch.object(journal, "_assess_claim", side_effect=InterruptedError):
            with self.assertRaises(InterruptedError):
                read(self.db, self.sign(encode(self.doc)), self.public, self.transfer)
        self.consumed("quarantined")

    def test_signed_substitution_and_framing(self):
        raw = encode(self.doc)
        mutations = [dict(step="stage"), dict(instance="sibling"), dict(grant="shared"),
                     dict(sequence=True), dict(previous="0"*64), dict(eligible=True),
                     dict(extra=1), dict(layer="inner-zip"), dict(issuer="producer")]
        for field, value in dict(attempt=2, job=6, artifact=9, digest=digest(GOLD),
                                 size=154, expires=PIN.expires+1).items():
            mutations.append(dict(storage=dict(self.doc["storage"], **{field: value})))
        frames = [self.sign(encode(self.doc | change)) for change in mutations]
        frames.extend([None, b"", b"x"*(LIMIT+1), self.sign(raw, b"wrong"),
                       self.sign(raw[:-1]+b',"sequence":7}'), bytes(64)+raw])
        for index, frame in enumerate(frames):
            with self.subTest(index=index), TemporaryDirectory() as tmp:
                # A distinct fictitious authority for each negative control.
                database = Path(tmp) / "control"
                db = sqlite3.connect(database)
                try:
                    self.db.backup(db)
                    with self.assertRaises(ValueError):
                        read(db, frame, self.public, self.transfer)
                    self.assertEqual(db.execute("SELECT state FROM trial").fetchone(), ("quarantined",))
                finally:
                    db.close()

    def test_missing_transfer(self):
        with self.assertRaises(ValueError):
            read(self.db, self.sign(encode(self.doc)), self.public, None)
        self.consumed("quarantined")

    def test_non_mapping_transfer(self):
        with self.assertRaises(ValueError):
            read(self.db, self.sign(encode(self.doc)), self.public, [])
        self.consumed("quarantined")

    def test_substituted_service_pin(self):
        self.transfer["pin"] = replace(PIN, artifact=6)
        with self.assertRaises(ValueError):
            read(self.db, self.sign(encode(self.doc)), self.public, self.transfer)
        self.consumed("quarantined")

    def test_wrong_signer(self):
        self.key, _ = identity()
        with self.assertRaises(ValueError):
            read(self.db, self.sign(encode(self.doc)), self.public, self.transfer)
        self.consumed("quarantined")

    def test_expired_snapshot(self):
        self.transfer["after"] = replace(self.transfer["after"], now=PIN.expires)
        with self.assertRaises(ValueError):
            read(self.db, self.sign(encode(self.doc)), self.public, self.transfer)
        self.consumed("quarantined")

    def test_substituted_download(self):
        self.transfer["chunks"] = [wrap()[:-1]+b"!"]
        with self.assertRaises(ValueError):
            read(self.db, self.sign(encode(self.doc)), self.public, self.transfer)
        self.consumed("quarantined")
