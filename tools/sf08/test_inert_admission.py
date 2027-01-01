"""Disposable single-use simulation. No remote receipt, credentials or real approvals."""
from dataclasses import replace
from pathlib import Path
import json
import sqlite3
from unittest.mock import patch
from tempfile import TemporaryDirectory
import unittest

from . import inert_admission as model
from .test_inert_transfer import attempt, wrap


class Admission(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.file = Path(directory.name) / "trial.db"
        self.db = self.connect()
        self.transfer = attempt(wrap())
        self.approval = model.Approval(1, "a"*40, 2, "b"*64, 10, 11, 12, 1, 3)
        self.seen = model.Observation("a"*40, "a"*40, 2, "b"*64, 10, 3, 4, 1,
                                      True, True, True, True)
        self.receipt = model.Receipt(1, 12, 3, 1, 4, 5, self.transfer["pin"].digest,
                                     "transfer", True)
        model.prepare(self.db, self.approval)

    def connect(self):
        db = sqlite3.connect(self.file)
        self.addCleanup(db.close)
        return db

    def state(self):
        return self.connect().execute("SELECT state FROM trial").fetchone()[0]

    def pending(self):
        model.reserve(self.db, self.approval, self.seen)
        model.recheck(self.db, self.approval, replace(self.seen, now=2))

    def test_reopen_and_replay(self):
        self.pending()
        self.db.close()
        other = self.connect()
        result = model.assess(other, self.approval, self.receipt, self.transfer)
        self.assertTrue(result["simulated"])
        self.assertFalse(result["eligible"])
        self.assertEqual(self.state(), "closed")
        with self.assertRaises(ValueError):
            model.reserve(other, self.approval, self.seen)
        with self.assertRaises(ValueError):
            model.assess(other, self.approval, self.receipt, self.transfer)
        with self.assertRaises(sqlite3.OperationalError):
            model.prepare(other, self.approval)

    def test_separation_and_identity(self):
        for change in (dict(approver=10), dict(verifier=11), dict(operator=12),
                       dict(serial=True), dict(cutoff=1), dict(workflow_digest="B"*64)):
            with self.assertRaises(ValueError):
                model.prepare(self.db, replace(self.approval, **change))
        with self.assertRaises(ValueError):
            model.reserve(self.db, replace(self.approval, serial=2), self.seen)
        model.reserve(self.db, self.approval, self.seen)
        with self.assertRaises(ValueError):
            model.reserve(self.connect(), self.approval, self.seen)
        self.assertEqual(self.state(), "reserved")

    def scenario(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        model.prepare(db, self.approval)
        return db

    def test_drift_and_failed_attempt_burn_slot(self):
        for change in (dict(tip="f"*40), dict(sha="f"*40), dict(workflow=9),
                       dict(workflow_digest="c"*64), dict(repository=2), dict(owner=7),
                       dict(branch="other"), dict(event="push"), dict(public=False),
                       dict(operator=11), dict(attempt=True), dict(attempt=2),
                       dict(empty_listing=False), dict(no_bypass=False),
                       dict(protected=False), dict(exclusive=None), dict(now=3), dict(now=0)):
            for stage in (model.reserve, model.recheck):
                db = self.scenario()
                if stage == model.recheck:
                    model.reserve(db, self.approval, self.seen)
                with self.assertRaises(ValueError):
                    stage(db, self.approval, replace(self.seen, **change))
                with self.assertRaises(ValueError):
                    model.reserve(db, self.approval, self.seen)
                self.assertEqual(db.execute("SELECT state FROM trial").fetchone()[0], "quarantined")

    def test_rebind_or_clock_rollback(self):
        for change in (dict(job=6), dict(run=5), dict(now=1)):
            db = self.scenario()
            seen = replace(self.seen, now=2)
            model.reserve(db, self.approval, seen)
            with self.assertRaises(ValueError):
                model.recheck(db, self.approval, replace(seen, **change))

    def test_cancel_at_each_boundary(self):
        for count in range(3):
            db = self.scenario()
            for step in (model.reserve, model.recheck)[:count]:
                step(db, self.approval, self.seen)
            model.cancel(db, self.approval)
            for step in (model.reserve, model.recheck):
                with self.assertRaises(ValueError):
                    step(db, self.approval, self.seen)
            with self.assertRaises(ValueError):
                model.assess(db, self.approval, self.receipt, self.transfer)

    def test_separate_receipt_required(self):
        for change in (dict(verifier=10), dict(serial=9), dict(run=1), dict(attempt=True),
                       dict(job=7), dict(artifact=9), dict(digest="0"*64),
                       dict(step="other"), dict(independently_bound=False)):
            db = self.scenario()
            model.reserve(db, self.approval, self.seen)
            model.recheck(db, self.approval, self.seen)
            with self.assertRaises(ValueError):
                model.assess(db, self.approval, replace(self.receipt, **change), self.transfer)
            with self.assertRaises(ValueError):
                model.assess(db, self.approval, self.receipt, self.transfer)

    def test_cleanup_expiry_and_unresolved_disposal(self):
        late = replace(self.transfer["after"], now=self.transfer["pin"].expires)
        for change in (dict(scratch_clean=False), dict(disposal="404"), dict(after=late)):
            db = self.scenario()
            model.reserve(db, self.approval, self.seen)
            model.recheck(db, self.approval, self.seen)
            with self.assertRaises(ValueError):
                model.assess(db, self.approval, self.receipt, self.transfer | change)
            self.assertEqual(db.execute("SELECT state FROM trial").fetchone()[0], "quarantined")

    def test_consistent_but_unapproved_service_record(self):
        for change in (dict(sha="f"*40), dict(workflow=7), dict(workflow_digest="d"*64),
                       dict(run=9), dict(job=7), dict(created=3, end=3),
                       dict(created=1, start=1)):
            db = self.scenario()
            model.reserve(db, self.approval, self.seen)
            model.recheck(db, self.approval, replace(self.seen, now=2))
            pin = replace(self.transfer["pin"], **change)
            receipt = replace(self.receipt, job=pin.job, run=pin.run)
            transfer = self.transfer | dict(pin=pin, receipt=(pin.run, 1, pin.job, 5, pin.digest))
            for key in ("before", "after"):
                transfer[key] = replace(transfer[key], pin=pin, tip=pin.sha,
                                        name=f"bindrune-inert-v1-{pin.sha}-{pin.run}-1")
            with self.assertRaises(ValueError):
                model.assess(db, self.approval, receipt, transfer)

    def test_interrupted_reservation_retains_identifiers(self):
        with patch.object(model, "advance", side_effect=InterruptedError):
            with self.assertRaises(InterruptedError):
                model.reserve(self.db, self.approval, self.seen)
        self.db.close()
        other = self.connect()
        self.assertEqual(self.state(), "quarantined")
        hints = other.execute("SELECT hints FROM unverified WHERE phase='unused'").fetchone()[0]
        self.assertEqual(json.loads(hints), {"reservation": {"run": 3, "attempt": 1, "job": 4}})
        with self.assertRaises(ValueError):
            model.reserve(other, self.approval, self.seen)

    def test_failed_receipt_keeps_conflicting_hints_after_reopen(self):
        self.pending()
        bad = replace(self.receipt, artifact=42, digest="c"*64)
        with self.assertRaises(ValueError):
            model.assess(self.db, self.approval, bad, self.transfer)
        self.db.close()
        other = self.connect()
        self.assertEqual(self.state(), "quarantined")
        raw = other.execute("SELECT hints FROM unverified WHERE phase='pending'").fetchone()[0]
        hints = json.loads(raw)
        self.assertEqual(hints["receipt"]["artifact"], 42)
        self.assertEqual(hints["receipt"]["digest"], bad.digest)
        self.assertEqual(hints["service"]["artifact"], 5)
        self.assertEqual(hints["service"]["digest"], self.receipt.digest)
        with self.assertRaises(ValueError):
            model.assess(other, self.approval, self.receipt, self.transfer)
