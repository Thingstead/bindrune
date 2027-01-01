"""SF-08B disposable Ed25519 identities and temporary custody exercises."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest

from jsonschema import Draft202012Validator, ValidationError

from tools.sf08 import operational_fixture as op, test_linux_evidence as model


def identity():
    key = op.openssl("genpkey", "-algorithm", "ED25519")
    key.check_returncode()
    public = op.openssl("pkey", "-pubout", data=key.stdout)
    public.check_returncode()
    return key.stdout, public.stdout


def sign(key, raw):
    with TemporaryDirectory() as folder:
        message = Path(folder) / "message"
        message.write_bytes(op.DOMAIN + raw)
        result = op.openssl("pkeyutl", "-sign", "-rawin", "-inkey", "/dev/stdin", "-in", message, data=key)
        result.check_returncode()
        return result.stdout


class OperationalFixture(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "simulation.sqlite"
        op.initialize(self.path)
        self.secret, self.public = identity()
        self.attempt = model.pin("attempt-A")

    def package(self, attempt=None, previous=None, **options):
        attempt = attempt or self.attempt
        stream, anchor = model.fixture(attempt, **options)
        usage = [dict(op.LIMITS, phase=phase, elapsedMs=deadline, overflow=False)
                 for phase, deadline in zip(model.PHASES, op.DEADLINES)]
        doc = dict(version="sf08b-operational-checkpoint/draft-1", simulated=True, eligible=False,
                   algorithm="Ed25519", key=model.digest(self.public), attempt=attempt,
                   context=model.CONTEXT, previous=previous, records=list(anchor.heads),
                   usage=usage, otherBytes=0, policy="provisional-1",
                   status="aborted" if options.keys() & {"abort_after", "interrupt"} else "complete")
        return doc, stream

    def signed(self, doc, stream):
        raw = model.encode(doc)
        return raw, sign(self.secret, raw), stream

    def test_schema_and_disposable_signature(self):
        Draft202012Validator.check_schema(op.SCHEMA)
        doc, stream = self.package()
        raw, sig, _ = self.signed(doc, stream)
        result = op.verify((raw, sig, stream), self.public, self.attempt, None)
        self.assertEqual(result, {"simulated": True, "eligible": False})
        for key, message, proof in ((identity()[1], raw, sig), (self.public, raw+b" ", sig),
                                    (self.public, raw, bytes(64)), (self.public, raw, sig[:-1])):
            with self.assertRaisesRegex(ValueError, "signature|envelope"):
                op.verify((message, proof, stream), key, self.attempt, None)

    def test_signed_malformed_document(self):
        doc, stream = self.package()
        for change in (dict(version="sf08b-linux-simulation/v1"), dict(eligible=True),
                       dict(simulated=False), dict(algorithm="none"), dict(extra=True),
                       dict(policy="relaxed"), dict(otherBytes=-1), dict(otherBytes=True),
                       dict(otherBytes=2**53)):
            with self.subTest(change=change), self.assertRaises(ValidationError):
                op.verify(self.signed(dict(doc, **change), stream), self.public, self.attempt, None)
        for change in (dict(key=model.pin("another")), dict(context=model.pin("other")),
                       dict(previous=model.pin("stale")), dict(otherBytes=1.0)):
            with self.assertRaises(ValueError):
                op.verify(self.signed(dict(doc, **change), stream), self.public, self.attempt, None)
        raw = b'{"eligible":false,' + model.encode(doc)[1:]
        with self.assertRaisesRegex(ValueError, "canonical"):
            op.verify((raw, sign(self.secret, raw), stream), self.public, self.attempt, None)
        with self.assertRaisesRegex(ValueError, "envelope"):
            op.authenticate(bytes(op.MAX_DOCUMENT + 1), bytes(64), self.public)

    def test_originals_and_prior_semantics(self):
        doc, stream = self.package()
        raw, sig, _ = self.signed(doc, stream)
        for changed in (stream[:-1], stream[::-1], stream[:1]*7):
            with self.assertRaisesRegex(ValueError, "original|inventory"):
                op.verify((raw, sig, changed), self.public, self.attempt, None)
        for index, fault, reason in ((1, dict(attempts=1), "activity"), (3, dict(lost=1), "coverage"),
                                     (5, dict(survivors=1), "coverage"), (6, dict(disposed=False), "closure")):
            def alter(i, row):
                if i == index:
                    row["body"].update(fault)

            with self.assertRaisesRegex(ValueError, reason):
                op.verify(self.signed(*self.package(alter=alter)), self.public, self.attempt, None)

    def test_phase_caps_and_overflow(self):
        doc, stream = self.package()
        for row in doc["usage"]:
            for name in (*op.LIMITS, "elapsedMs", "overflow"):
                old = row[name]
                row[name] = True if name == "overflow" else old + 1
                with self.subTest(phase=row["phase"], field=name), self.assertRaisesRegex(
                        ValueError, "phase budget|overflow"):
                    op.verify(self.signed(doc, stream), self.public, self.attempt, None)
                row[name] = old
        doc["usage"].reverse()
        with self.assertRaisesRegex(ValueError, "inventory"):
            op.verify(self.signed(doc, stream), self.public, self.attempt, None)

    def test_inclusive_total_with_envelope_and_originals(self):
        doc, stream = self.package()
        doc["otherBytes"] = 100000000
        charged = sum(row["stdout"] + row["stderr"] + row["observation"] for row in doc["usage"])
        doc["otherBytes"] = op.MAX_TOTAL - charged - len(model.encode(doc)) - 64 - sum(map(len, stream))
        op.verify(self.signed(doc, stream), self.public, self.attempt, None)
        doc["otherBytes"] += 1
        with self.assertRaisesRegex(ValueError, "attempt budget"):
            op.verify(self.signed(doc, stream), self.public, self.attempt, None)

    def test_restart_and_append_only(self):
        packet = self.signed(*self.package())
        head = op.append(self.path, packet, self.public, self.attempt, None)
        self.assertFalse(op.read_latest(self.path, self.public, self.attempt, None, head)["eligible"])
        with self.assertRaisesRegex(ValueError, "spent attempt"):
            op.append(self.path, packet, self.public, self.attempt, None)
        with self.assertRaises(FileExistsError):
            op.initialize(self.path)
        db = sqlite3.connect(self.path)
        self.addCleanup(db.close)
        for table, column in (("log", "head"), ("originals", "data"), ("spent", "challenge")):
            for statement in (f"DELETE FROM {table}", f"UPDATE {table} SET {column}=NULL"):
                with self.assertRaisesRegex(sqlite3.IntegrityError, "append only"):
                    db.execute(statement)
                db.rollback()
        second = model.pin("attempt-B")
        with self.assertRaisesRegex(ValueError, "stale head"):
            op.append(self.path, self.signed(*self.package(second)), self.public, second, None)
        next_head = op.append(self.path, self.signed(*self.package(second, head)), self.public, second, head)
        with self.assertRaisesRegex(ValueError, "rollback"):
            op.read_latest(self.path, self.public, second, head, head)
        self.assertTrue(op.read_latest(self.path, self.public, second, head, next_head)["simulated"])

    def test_aborted_attempt_and_challenge_replay_after_reopen(self):
        packet = self.signed(*self.package(abort_after="missing"))
        head = op.append(self.path, packet, self.public, self.attempt, None)
        with self.assertRaisesRegex(ValueError, "aborted"):
            op.read_latest(self.path, self.public, self.attempt, None, head)
        with self.assertRaisesRegex(ValueError, "spent attempt"):
            op.append(self.path, packet, self.public, self.attempt, None)
        nonce = model.pin([self.attempt, "missing"])[:48]

        def reuse(i, row):
            if i < 2:
                side = "before" if i == 0 else "after"
                row["body"].update(challenge=nonce, **{side: model.control(nonce, side)})

        second = model.pin("attempt-B")
        retry = self.signed(*self.package(second, head, alter=reuse))
        # Internally consistent. Only persisted history exposes the replay.
        op.verify(retry, self.public, second, head)
        latest = op.append(self.path, retry, self.public, second, head)
        with self.assertRaisesRegex(ValueError, "spent challenge"):
            op.read_latest(self.path, self.public, second, head, latest)

    def test_invalid_signature_cannot_spend_and_interrupt_cannot_resume(self):
        packet = self.signed(*self.package(interrupt="build"))
        with self.assertRaisesRegex(ValueError, "signature"):
            op.append(self.path, (packet[0], bytes(64), packet[2]), self.public, self.attempt, None)
        head = op.append(self.path, packet, self.public, self.attempt, None)
        with self.assertRaisesRegex(ValueError, "aborted"):
            op.read_latest(self.path, self.public, self.attempt, None, head)
        with self.assertRaisesRegex(ValueError, "spent attempt"):
            op.append(self.path, self.signed(*self.package(previous=head)), self.public, self.attempt, head)

    def test_reader_reconstructs_spent_index(self):
        packet = self.signed(*self.package())
        head = op.append(self.path, packet, self.public, self.attempt, None)
        db = sqlite3.connect(self.path)
        self.addCleanup(db.close)
        db.execute("INSERT INTO spent VALUES (?)", ("b"*48,))
        db.commit()
        with self.assertRaisesRegex(ValueError, "spent index"):
            op.read_latest(self.path, self.public, self.attempt, None, head)

    def test_budget_failure_is_persistently_spent(self):
        doc, stream = self.package()
        doc["usage"][1]["overflow"] = True
        packet = self.signed(doc, stream)
        head = op.append(self.path, packet, self.public, self.attempt, None)
        with self.assertRaisesRegex(ValueError, "overflow"):
            op.read_latest(self.path, self.public, self.attempt, None, head)
        with self.assertRaisesRegex(ValueError, "spent attempt"):
            op.append(self.path, self.signed(*self.package(previous=head)), self.public, self.attempt, head)

    def test_replacement_cannot_overwrite_originals(self):
        packet = self.signed(*self.package())
        head = op.append(self.path, packet, self.public, self.attempt, None)
        db = sqlite3.connect(self.path)
        self.addCleanup(db.close)
        db.execute("PRAGMA recursive_triggers=OFF")
        for table, columns in (("log", ("seq", "attempt", "head")),
                               ("originals", ("seq,position",)), ("spent", ("challenge",))):
            before = db.execute(f"SELECT * FROM {table}").fetchall()
            for column in columns:
                fields = column + (",data" if table == "originals" else "")
                values = column + (",X'00'" if table == "originals" else "")
                with self.subTest(column=column), self.assertRaisesRegex(sqlite3.IntegrityError, "append only"):
                    db.execute(f"INSERT OR REPLACE INTO {table}({fields}) SELECT {values} FROM {table} LIMIT 1")
                db.rollback()
                self.assertEqual(db.execute(f"SELECT * FROM {table}").fetchall(), before)
        op.read_latest(self.path, self.public, self.attempt, None, head)

    def test_float_rejected_before_admission_even_on_abort(self):
        for abort in (None, "missing"):
            for field in ("otherBytes", "tasks"):
                doc, stream = self.package(abort_after=abort) if abort else self.package()
                target = doc if field == "otherBytes" else doc["usage"][0]
                target[field] = 1.0
                packet = self.signed(doc, stream)
                with self.assertRaisesRegex(ValueError, "integer encoding"):
                    op.authenticate(*packet[:2], self.public)
                with self.assertRaisesRegex(ValueError, "integer encoding"):
                    op.append(self.path, packet, self.public, self.attempt, None)
        packet = self.signed(*self.package())
        head = op.append(self.path, packet, self.public, self.attempt, None)
        op.read_latest(self.path, self.public, self.attempt, None, head)

    def test_competing_writers(self):
        attempts = [self.attempt, model.pin("competitor")]
        packets = [self.signed(*self.package(attempt)) for attempt in attempts]

        def submit(i):
            try:
                return op.append(self.path, packets[i], self.public, attempts[i], None)
            except ValueError as error:
                self.assertEqual(str(error), "stale head")
                return None

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(submit, (0, 1)))
        self.assertEqual(outcomes.count(None), 1)
        loser = outcomes.index(None)
        head = outcomes[1-loser]
        op.read_latest(self.path, self.public, attempts[1-loser], None, head)
        retry = self.signed(*self.package(attempts[loser], head))
        latest = op.append(self.path, retry, self.public, attempts[loser], head)
        op.read_latest(self.path, self.public, attempts[loser], head, latest)

    def test_missing_journal_and_corrupt_history(self):
        missing = self.path.with_name("absent.sqlite")
        first = self.signed(*self.package())
        with self.assertRaises(sqlite3.OperationalError):
            op.append(missing, first, self.public, self.attempt, None)
        self.assertFalse(missing.exists())
        for table in ("log", "originals"):
            path = self.path.with_name(table + ".sqlite")
            op.initialize(path)
            head = op.append(path, first, self.public, self.attempt, None)
            second = model.pin("second")
            latest = op.append(path, self.signed(*self.package(second, head)), self.public, second, head)
            # Model storage damage outside the append API, in a disposable copy.
            db = sqlite3.connect(path)
            self.addCleanup(db.close)
            if table == "log":
                db.execute("DROP TRIGGER block_log_UPDATE")
                db.execute("UPDATE log SET document=X'00' WHERE seq=1")
            else:
                db.execute("DROP TRIGGER block_originals_DELETE")
                db.execute("DELETE FROM originals WHERE seq=1 AND position=0")
            db.commit()
            with self.assertRaisesRegex(ValueError, "history|inventory"):
                op.read_latest(path, self.public, second, head, latest)

    def test_missing_or_duplicate_usage(self):
        doc, stream = self.package()
        rows = doc["usage"]
        for usage in (rows[:2], rows[:1]*3):
            with self.assertRaisesRegex(ValueError, "phase inventory"):
                op.verify(self.signed(dict(doc, usage=usage), stream), self.public, self.attempt, None)
