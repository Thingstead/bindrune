"""Disposable simulation. No real identities or contributor execution."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from tools.sf08 import reservation_fixture as r, test_operational_fixture as previous
from tools.sf08.test_linux_evidence import digest, pin

ABORT = dict(reason="restart", evidence="")


def challenges(attempt):
    return [pin([attempt, phase])[:48] for phase in r.model.PHASES]


class Reservations(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "transitions.sqlite"
        r.initialize(self.path)
        self.secret, self.public = previous.identity()
        self.trust = r.Trust(((1, self.public),))
        self.session = r.Session(self.path, self.trust, self.secret)
        self.a, self.b = pin("one"), pin("two")
        self.head = None

    def write(self, action, payload, attempt=None):
        self.head = self.session.write(self.head, action, attempt or self.a, payload)

    def history(self):
        return r.read(self.path, self.trust, self.head)

    def steps(self, attempt, previous_head=None, extra=0):
        # Reuse the existing signed-checkpoint generator with the disposable identity.
        doc, stream = previous.OperationalFixture.package(self, attempt, previous_head)
        doc["otherBytes"] = extra
        raw = r.encode(doc)
        proof = previous.sign(self.secret, raw)
        yield "reserved", challenges(attempt)
        for i in (0, 2, 4):
            yield "preflight", stream[i].decode()
            yield "authorized", digest(stream[i])
            yield "sealed", stream[i+1].decode()
        yield "closed", [raw.decode(), proof.hex(), stream[-1].decode()]

    def test_two_completed_attempts_and_checkpoint_binding(self):
        for attempt in (self.a, self.b):
            prior = self.history().checkpoint
            for action, data in self.steps(attempt, prior):
                self.write(action, data, attempt)
            state = self.history()
            self.assertIsNone(state.current)
            self.assertEqual(state.checkpoint, digest(data[0].encode()))
        self.assertEqual(len(state.challenges), 6)
        with self.assertRaisesRegex(ValueError, "busy or spent"):
            self.write("reserved", challenges(self.a))

    def test_crash_after_each_transition_before_closure(self):
        steps = list(self.steps(self.a))
        for index in range(10):
            with self.subTest(index=index):
                path = self.path.with_name(f"crash-{index}.sqlite")
                r.initialize(path)
                live = r.Session(path, self.trust, self.secret)
                head = None
                for action, data in steps[:index+1]:
                    head = live.write(head, action, self.a, data)
                recovered = r.Session(path, self.trust, self.secret)
                action, data = steps[index+1]
                with self.assertRaisesRegex(ValueError, "lost session"):
                    recovered.write(head, action, self.a, data)
                closed = recovered.write(head, "aborted", self.a, ABORT)
                state = r.read(path, self.trust, closed)
                self.assertIsNone(state.current)
                self.assertEqual(state.seq, index+2)
                self.assertEqual(state.challenges, set(challenges(self.a)))
                self.assertIsNone(state.checkpoint)
                with self.assertRaisesRegex(ValueError, "stale head"):
                    live.write(head, action, self.a, data)
                with self.assertRaisesRegex(ValueError, "busy or spent"):
                    recovered.write(closed, "reserved", self.a, challenges(self.a))
                with self.assertRaisesRegex(ValueError, "spent or invalid"):
                    recovered.write(closed, "reserved", self.b, challenges(self.a))

    def test_atomic_interruption_before_commit(self):
        # Abort the insert from within the transaction. No partial reservation exists.
        db = sqlite3.connect(self.path)
        self.addCleanup(db.close)
        db.execute("""CREATE TRIGGER crash AFTER INSERT ON events
                      BEGIN SELECT RAISE(ABORT, 'interrupted'); END""")
        with self.assertRaisesRegex(sqlite3.IntegrityError, "interrupted"):
            self.write("reserved", challenges(self.a))
        self.assertEqual(self.history().spent, set())
        db.execute("DROP TRIGGER crash")
        self.write("reserved", challenges(self.a))
        self.assertEqual(self.history().spent, {self.a})

    def test_concurrent_reservations_and_duplicate_authorization(self):
        def race(action, values):
            head = self.head

            def submit(attempt, data):
                try:
                    return self.session.write(head, action, attempt, data)
                except ValueError as error:
                    self.assertEqual(str(error), "stale head")
                    return None

            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(pool.map(lambda pair: submit(*pair), values))
            self.assertEqual(results.count(None), 1)
            self.head = next(x for x in results if x)

        race("reserved", [(a, challenges(a)) for a in (self.a, self.b)])
        winner = self.history().current
        self.assertEqual(self.history().spent, {winner})
        _, receipt = list(self.steps(winner))[1]
        self.write("preflight", receipt, winner)
        race("authorized", [(winner, digest(receipt.encode()))]*2)
        self.assertEqual(self.history().seq, 3)

    def test_failed_evidence_cannot_advance(self):
        steps = list(self.steps(self.a))
        self.write(*steps[0])
        bad = json.loads(steps[1][1])
        bad["body"]["isolated"] = False
        raw = r.encode(bad).decode()
        with self.assertRaisesRegex(r.Aborted, "phase evidence") as failure:
            self.write("preflight", raw)
        self.head = failure.exception.head
        with self.assertRaisesRegex(ValueError, "no matching"):
            self.write(*steps[1])
        self.assertIsNone(self.history().current)
        db = sqlite3.connect(self.path)
        self.addCleanup(db.close)
        saved = db.execute("SELECT raw FROM events WHERE seq=2").fetchone()[0]
        self.assertEqual(json.loads(saved)["payload"]["evidence"], raw)

    def test_reservation_receipt_and_seal_binding(self):
        steps = list(self.steps(self.a))
        with self.assertRaisesRegex(ValueError, "invalid challenge"):
            self.write("reserved", ["a"*48]*3)
        for count, bad, reason in ((1, steps[2], "order"), (2, ("authorized", pin("other")), "reference"),
                                   (3, steps[6], "phase evidence")):
            attempt = pin(str(count))
            for action, data in list(self.steps(attempt))[:count]:
                self.write(action, data, attempt)
            with self.assertRaisesRegex(r.Aborted, reason) as failure:
                self.write(*bad, attempt)
            self.head = failure.exception.head
            self.assertIsNone(self.history().current)

    def test_reservation_requires_capacity(self):
        with self.assertRaisesRegex(ValueError, "capacity"):
            self.session.write(None, "reserved", self.a, challenges(self.a), storage=(r.op.MAX_TOTAL, 1))
        self.assertFalse(self.history().spent)

    def test_rotation_revocation_and_historical_verification(self):
        self.write("reserved", challenges(self.a))
        key, public = previous.identity()
        self.trust = r.Trust(((1, self.public), (2, public)), {digest(self.public): 2})
        self.session = r.Session(self.path, self.trust, self.secret)
        with self.assertRaisesRegex(ValueError, "signature"):
            self.write("aborted", ABORT)
        self.session = r.Session(self.path, self.trust, key)
        self.write("aborted", dict(reason="revoked", evidence=""))
        self.write("reserved", challenges(self.b), self.b)
        self.assertEqual(self.history().current, self.b)
        with self.assertRaisesRegex(ValueError, "revoked"):
            r.read(self.path, r.Trust(self.trust.rotations, {digest(self.public): 1}), self.head)

    def test_revocation_without_successor_blocks(self):
        self.write("reserved", challenges(self.a))
        trust = r.Trust(self.trust.rotations, {digest(self.public): 2})
        with self.assertRaisesRegex(ValueError, "revoked"):
            r.Session(self.path, trust, self.secret).write(self.head, "aborted", self.a, ABORT)
        self.assertEqual(self.history().current, self.a)

    def test_rollback_and_immutability(self):
        self.write("reserved", challenges(self.a))
        db = sqlite3.connect(self.path)
        self.addCleanup(db.close)
        for statement in ("UPDATE events SET raw=X'00'", "DELETE FROM events",
                          "INSERT OR REPLACE INTO events SELECT * FROM events"):
            with self.assertRaisesRegex(sqlite3.IntegrityError, "immutable"):
                db.execute(statement)
            db.rollback()
        with self.assertRaisesRegex(ValueError, "stale head"):
            r.read(self.path, self.trust, None)
        db.execute("DROP TRIGGER no_update")
        db.execute("UPDATE events SET proof=zeroblob(64)")
        db.commit()
        with self.assertRaisesRegex(ValueError, "signature"):
            self.history()

    def test_journal_overhead_charged_before_closure(self):
        for action, data in self.steps(self.a, extra=416*(1 << 20)-100000):
            if action == "closed":
                with self.assertRaisesRegex(r.Aborted, "attempt budget") as failure:
                    self.write(action, data)
                self.head = failure.exception.head
            else:
                self.write(action, data)
        self.assertIsNone(self.history().checkpoint)
        self.assertIsNone(self.history().current)


    def test_suppressed_authorization_has_no_acknowledgement(self):
        steps = list(self.steps(self.a))
        for step in steps[:2]:
            self.write(*step)
        prior = self.head
        db = sqlite3.connect(self.path)
        self.addCleanup(db.close)
        db.execute("""CREATE TRIGGER suppress BEFORE INSERT ON events
                      BEGIN SELECT RAISE(IGNORE); END""")
        with self.assertRaisesRegex(ValueError, "event not persisted"):
            self.write(*steps[2])
        self.assertEqual(prior, self.head)
        self.assertEqual(self.history().seq, 2)

    def test_unencodable_and_bounded_abort_evidence(self):
        for i, (data, expected) in enumerate(((b"receipt", "unencodable"), ("x"*4096, "x"*4096),
                                               ("x"*4097, None), ("x"*r.MAX_EVENT, None))):
            attempt = pin(["fault", i])
            self.write("reserved", challenges(attempt), attempt)
            with self.assertRaises(r.Aborted) as failed:
                self.write("preflight", data, attempt)
            self.head = failed.exception.head
            state = self.history()
            self.assertIsNone(state.current)
            self.assertIn(attempt, state.spent)
            self.assertTrue(set(challenges(attempt)) <= state.challenges)
            with self.assertRaisesRegex(ValueError, "no matching"):
                self.write(*list(self.steps(attempt))[1], attempt)
            db = sqlite3.connect(self.path)
            self.addCleanup(db.close)
            raw = db.execute("SELECT raw FROM events ORDER BY seq DESC LIMIT 1").fetchone()[0]
            evidence = json.loads(raw)["payload"]["evidence"]
            if expected is None:
                self.assertRegex(evidence, "^sha256:[0-9a-f]{64}$")
            else:
                self.assertEqual(evidence, expected)

    def test_lost_acknowledgement_requires_reconciliation(self):
        steps = list(self.steps(self.a))
        for step in steps[:2]:
            self.write(*step)
        # Simulate an independent witness retaining the head while the caller loses it.
        witnessed = self.session.write(self.head, "authorized", self.a, steps[2][1])
        recovered = r.Session(self.path, self.trust, self.secret)
        with self.assertRaisesRegex(ValueError, "stale head"):
            recovered.write(self.head, "aborted", self.a, ABORT)
        self.assertEqual(r.read(self.path, self.trust, witnessed).seq, 3)
        self.head = recovered.write(witnessed, "aborted", self.a, ABORT)
        self.assertIsNone(self.history().current)

    def test_rotation_during_active_attempt(self):
        key, public = previous.identity()
        self.trust = r.Trust(((1, self.public), (4, public)), {digest(self.public): 4})
        self.session.trust = self.trust
        for step in list(self.steps(self.a))[:3]:
            self.write(*step)
        self.secret, self.public = key, public
        self.session.secret = key
        for step in list(self.steps(self.a))[3:]:
            self.write(*step)
        self.assertEqual(self.history().checkpoint, digest(step[1][0].encode()))

    def test_recovery_races_live_authorization(self):
        steps = list(self.steps(self.a))
        for step in steps[:2]:
            self.write(*step)
        recovered = r.Session(self.path, self.trust, self.secret)

        def submit(session, action, data):
            try:
                return session.write(self.head, action, self.a, data)
            except ValueError as error:
                self.assertEqual(str(error), "stale head")
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            live = pool.submit(submit, self.session, *steps[2])
            abort = pool.submit(submit, recovered, "aborted", ABORT)
        outcomes = (live.result(), abort.result())
        self.assertEqual(outcomes.count(None), 1)
        self.head = next(x for x in outcomes if x)
        self.assertEqual(self.history().seq, 3)
        self.assertEqual(self.history().current, self.a if live.result() else None)


class ProvisionalPolicy(unittest.TestCase):
    def test_review_dates_and_holds(self):
        start = date(2028, 2, 29)
        for kind, days in (("success", 90), ("failure", 180)):
            self.assertEqual((r.review_date(kind, start)-start).days, days)
        self.assertEqual(r.review_date("summary", start), date(2030, 3, 1))
        self.assertIsNone(r.review_date("release", start))
        end = date(2029, 3, 15)
        self.assertEqual(r.review_date("release", start, release_end=end), date(2031, 3, 15))
        for kind in ("success", "failure", "summary", "release"):
            self.assertIsNone(r.review_date(kind, start, hold=True, release_end=end))
        with self.assertRaises(ValueError):
            r.review_date("release", end, release_end=start)

    def test_capacity_boundary_with_held_evidence(self):
        limit = r.op.MAX_TOTAL
        r.capacity(3*limit, limit, 2)
        for bad in ((3*limit-1, limit, 2), (limit, -1, 1), (limit, 0, True)):
            with self.assertRaises(ValueError):
                r.capacity(*bad)
