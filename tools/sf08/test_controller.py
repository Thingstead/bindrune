"""In-memory SF-08B protocol tests. No operational adapter or qualification evidence."""
from dataclasses import dataclass, replace
from pathlib import Path
from secrets import token_hex
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from tools.sf08 import contributor as c, test_contributor as fixture

PHASES = ("missing", "build", "test")
LIMIT = 8192  # Synthetic per-record bound only.


def fingerprint(value):
    # Private, same-process fixture equality only. Never deserialize or export.
    raw = repr(value).encode()
    c.check(len(raw) <= LIMIT, "oversized record")
    return c.sha(raw)


def controls(job, side):
    token = (job.challenge, side)
    return (("quiet", token, 0), ("child", token, "socket-denied"),
            ("registry", token, "synthetic/module/@v/list"),
            ("registry", token, "connect-denied", "no-delivery"))


@dataclass(frozen=True)
class Observation:
    events: tuple = ("start", "exit", "drain")
    produced: int = 3
    lost: int = 0
    survivors: int = 0
    policy: str = "synthetic-deny"


@dataclass(frozen=True)
class Phase:
    preflight: tuple
    result: c.Result
    observation: Observation
    after: tuple


class SyntheticBoundary(fixture.Simulator):
    """Single-attempt model. Only the existing inert Simulator supplies results."""

    def __init__(self, inputs, seen):
        super().__init__()
        self.inputs = inputs
        self.seen = seen
        self.attempt = token_hex(16)
        self.expected = self.context()
        self.pending = None
        self.lease = None
        self.records = []
        self.closure = None
        self.abort = None
        self.prepared = []
        self.observation = Observation()

    def context(self):
        f = self.inputs
        return (self.attempt, f.plan, fingerprint(f.reference),
                tuple(sorted((name, c.sha(data)) for name, data in f.files.items())))

    def preflight(self, job, before):
        previous = fingerprint(self.records[-1]) if self.records else None
        return (self.context(), len(self.records), previous, job, before)

    def prepare(self, job):
        c.check(self.closure is None and self.abort is None and self.lease is None
                and len(self.records) < 3 and job.phase == PHASES[len(self.records)], "sequence")
        c.check(job.challenge not in self.seen, "replayed challenge")
        self.seen.add(job.challenge)
        self.prepared.append(job)
        argv = (("go", "test", "-mod=vendor", "-count=1", "./...") if job.phase == "test" else
                ("go", "build", "-mod=vendor", "-o", str(job.scratch / "bindrune"), "./cmd/bindrune"))
        env = dict(GOTOOLCHAIN="local", GOFLAGS="", GOENV="off", GOWORK="off", GOPROXY="off",
                   GONOPROXY="none", GOVCS="*:off", CGO_ENABLED="1")
        for key, name in (("HOME", "home"), ("TMPDIR", "tmp"), ("GOPATH", "gopath"),
                          ("GOCACHE", "build"), ("GOMODCACHE", "modules")):
            env[key] = str(job.scratch / name)
        c.check(self.context() == self.expected and job.argv == argv
                and job.environment == tuple(sorted(env.items())), "job drift")
        before = self.sample(job, "before")
        c.check(before == controls(job, "before"), "pre-control")
        receipt = self.preflight(job, before)
        guard = replace(super().prepare(job), observer=fingerprint(receipt))
        self.lease = (job, guard, receipt)
        return guard

    def sample(self, job, side):
        return controls(job, side)

    def execute(self, job, guard):
        lease, self.lease = self.lease, None
        c.check(lease is not None and lease[:2] == (job, guard)
                and lease[2] == self.preflight(job, controls(job, "before")), "invalid lease")
        result = super().execute(job, guard)
        observation = self.observation
        after = self.sample(job, "after")
        self.pending = Phase(lease[2], result, observation, after)
        attempts = sum(e in ("caught", "delegated", "late") for e in observation.events)
        downloads = observation.events.count("download")
        c.check(not attempts and not downloads, "subject activity")
        c.check(observation == Observation() and observation.produced == len(observation.events),
                "coverage")
        c.check(after == controls(job, "after"), "post-control")
        fingerprint(self.pending)
        self.records.append(self.pending)
        self.pending = None
        return result

    def disposed(self):
        for job in self.prepared:
            for path in (job.root, job.scratch):
                try:
                    path.lstat()
                except FileNotFoundError:
                    continue
                return False
        return True

    def run(self):
        c.check(self.abort is None and self.closure is None and not self.prepared, "spent attempt")
        f = self.inputs
        try:
            report = c.rehearse(f.files, f.reference, f.plan, boundary=self)
            c.check(self.disposed(), "cleanup")
            self.closure = (self.context(), tuple(map(fingerprint, self.records)),
                            fingerprint(report), "disposed")
            self.verify(report, self.records, self.closure)
            return report
        except BaseException as error:
            abandoned = self.lease
            self.lease = self.closure = None
            self.abort = (str(error), abandoned, None)
            try:
                self.abort = (str(error), abandoned, self.disposed())
            except Exception as inspection:
                self.inspection_error = str(inspection)
            raise

    def verify(self, report, records, closure):
        c.check(self.abort is None and closure is not None and closure == self.closure
                and closure == (self.context(), tuple(map(fingerprint, records)),
                                fingerprint(report), "disposed"), "closure")
        c.check(report["simulated"] is True and report["eligible"] is False
                and len(records) == len(report["receipts"]) == 3, "scope")
        f = self.inputs
        plan = f.plan
        c.check(self.context() == self.expected and report["revision"] == plan.revision
                and report["target"] == plan.target and report["packages"] == plan.packages
                and report["toolchainSha256"] == plan.toolchain and report["recipeSha256"] == plan.recipe
                and report["sources"] == c._sources(f.files, f.reference, plan)
                and report["manifestSha256"] == c.sha(f.files["release-manifest.json"])
                and report["distributionSha256"] == f.profile.executables[plan.target], "input binding")
        previous = None
        for index, (phase, record, row) in enumerate(zip(PHASES, records, report["receipts"])):
            job = record.preflight[3]
            result = record.result
            c.check(job.phase == phase and record.preflight == (
                self.context(), index, previous, job, controls(job, "before"))
                and record.after == controls(job, "after") and record.observation == Observation(),
                "sequence")
            c.check(all(type(row[k]) is int for k in ("attempts", "downloads", "exit")), "numeric receipt")
            c.check(result.guard.simulated is True and result.complete is True and result.guard.challenge == job.challenge
                    and fingerprint(record.preflight) == result.guard.observer == row["observer"]
                    and row["phase"] == phase and row["challenge"] == job.challenge
                    and row["exit"] == result.code and row["stdoutSha256"] == c.sha(result.stdout)
                    and row["stderrSha256"] == c.sha(result.stderr)
                    and row["attempts"] == result.attempts == 0
                    and row["downloads"] == result.downloads == 0, "receipt")
            if phase == "build":
                c.check(row["executableSha256"] == report["contributorSha256"] == result.digest
                        and row["stampSha256"] == c.sha(result.metadata), "build binding")
            previous = fingerprint(record)


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.inputs = fixture.Contributor()
        self.inputs.setUp()
        self.seen = set()

    def boundary(self):
        return SyntheticBoundary(self.inputs, self.seen)

    def stopped(self, b, reason, launched):
        with self.assertRaisesRegex(RuntimeError, reason):
            b.run()
        self.assertEqual([j.phase for j in b.jobs], list(PHASES[:launched]))
        self.assertTrue(b.abort[2])
        self.assertIsNone(b.lease)
        self.assertIsNone(b.closure)
        with self.assertRaisesRegex(RuntimeError, "spent"):
            b.run()

    def test_simulated_closure_and_cross_attempt_replay(self):
        b = self.boundary()
        report = b.run()
        self.assertFalse(report["eligible"])
        self.assertTrue(report["simulated"])
        self.assertTrue(b.disposed())
        self.assertEqual(tuple(j.phase for j in b.jobs), PHASES)
        with patch.object(c, "token_hex", return_value=b.jobs[0].challenge):
            self.stopped(self.boundary(), "replayed", 0)

    def test_before_after_controls_every_phase(self):
        for index, phase in enumerate(PHASES):
            for side in ("before", "after"):
                for fault in ("quiet", "marker-only", "wrong-token", "reversed", "duplicate"):
                    def inject(job, when):
                        events = controls(job, when)
                        if (job.phase, when) != (phase, side):
                            return events
                        return {"quiet": (("quiet", 1),) + events[1:], "marker-only": events[:-1],
                                "wrong-token": events[:-1] + (("registry", "old", "connect-denied"),),
                                "reversed": events[::-1], "duplicate": events + events[-1:]}[fault]

                    b = self.boundary()
                    with self.subTest(phase=phase, side=side, fault=fault), patch.object(b, "sample", inject):
                        self.stopped(b, "pre-control" if side == "before" else "post-control",
                                     index + (side == "after"))
                        self.assertEqual(len(b.records), index)

    def test_activity_even_with_loss(self):
        for event in ("caught", "delegated", "download", "late"):
            b = self.boundary()
            b.observation = Observation(("start", "exit", event, "drain"), 4, lost=1)
            with self.subTest(event=event):
                self.stopped(b, "subject activity", 1)
                self.assertIn(event, b.pending.observation.events)

    def test_inconclusive_coverage(self):
        for change in (dict(produced=4), dict(lost=1), dict(survivors=1), dict(policy="changed"),
                       dict(events=("start", "exit")), dict(events=("start", "restart", "drain"))):
            b = self.boundary()
            b.observation = Observation(**change)
            with self.subTest(change=change):
                self.stopped(b, "coverage", 1)

    def test_abandoned_prepare_revokes_lease(self):
        b = self.boundary()
        prepare = b.prepare

        def drift(job):
            guard = prepare(job)
            (job.root / "go.mod").write_bytes(b"changed")
            return guard

        with patch.object(b, "prepare", drift):
            self.stopped(b, "tree|member|mismatch|digest", 0)
        job, guard, _ = b.abort[1]
        with self.assertRaisesRegex(RuntimeError, "lease"):
            b.execute(job, guard)

    def test_refuse_unapproved_job(self):
        original = c._job
        for change in (dict(argv=("unexpected",)), dict(environment=()), dict(phase="build")):
            with self.subTest(change=change), patch.object(
                    c, "_job", lambda *args: replace(original(*args), **change)):
                self.stopped(self.boundary(), "job drift|sequence", 0)
        b = self.boundary()
        self.inputs.plan = replace(self.inputs.plan, packages=("internal/other",))
        self.stopped(b, "job drift", 0)

    def test_bad_lease_or_crash(self):
        for fault in ("expired", "substitute", "crash"):
            b = self.boundary()
            execute = b.execute

            def inject(job, guard):
                if fault == "expired":
                    b.lease = None
                if fault == "substitute":
                    job = replace(job, argv=("other",))
                if fault == "crash":
                    raise RuntimeError("crash")
                return execute(job, guard)

            with self.subTest(fault=fault), patch.object(b, "execute", inject):
                self.stopped(b, "lease|crash", 0)

    def test_abort_preserves_original_failure_and_spends_challenge(self):
        b = self.boundary()
        with patch.object(b, "execute", side_effect=RuntimeError("abandoned")), patch.object(
                b, "disposed", side_effect=OSError("inspection")), self.assertRaisesRegex(RuntimeError, "abandoned"):
            b.run()
        self.assertEqual(b.inspection_error, "inspection")
        self.assertIsNone(b.abort[2])
        self.assertIsNone(b.lease)
        self.assertIsNone(b.closure)
        job, guard, _ = b.abort[1]
        with self.assertRaisesRegex(RuntimeError, "lease"):
            b.execute(job, guard)
        with patch.object(c, "token_hex", return_value=job.challenge):
            self.stopped(self.boundary(), "replayed", 0)

    def test_dangling_entries_block_closure(self):
        with TemporaryDirectory() as directory:
            link = Path(directory) / "residual"
            link.symlink_to("missing")
            for field in ("root", "scratch"):
                b = self.boundary()
                inspect = b.disposed

                def residual():
                    job = replace(b.prepared[-1], **{field: link})
                    with patch.object(b, "prepared", [job]):
                        return inspect()

                with self.subTest(field=field), patch.object(b, "disposed", residual), self.assertRaisesRegex(
                        RuntimeError, "cleanup"):
                    b.run()
                self.assertIsNone(b.closure)
                self.assertFalse(b.abort[2])

    def test_later_phase_failures(self):
        for phase in ("build", "test"):
            for fault in ("lease", "subject activity", "coverage"):
                b = self.boundary()
                execute = b.execute

                def inject(job, guard):
                    if job.phase == phase:
                        if fault == "lease":
                            b.lease = None
                        elif fault == "coverage":
                            b.observation = Observation(lost=1)
                        else:
                            b.observation = Observation(("start", "caught", "exit", "drain"), 4)
                    return execute(job, guard)

                with self.subTest(phase=phase, fault=fault), patch.object(b, "execute", inject):
                    self.stopped(b, fault, PHASES.index(phase) + (fault != "lease"))
                    self.assertEqual(len(b.records), PHASES.index(phase))

    def test_grade_or_cleanup_failure_cannot_close(self):
        with patch.object(fixture, "METADATA", b"bad"):
            self.stopped(self.boundary(), "Go version", 2)
        b = self.boundary()
        with patch.object(b, "disposed", return_value=False), self.assertRaisesRegex(RuntimeError, "cleanup"):
            b.run()
        self.assertFalse(b.abort[2])
        self.assertIsNone(b.closure)
        self.assertTrue(b.disposed())

    def test_record_replay_substitution_and_limits(self):
        b = self.boundary()
        report = b.run()
        other = self.boundary()
        other.run()
        rows = b.records
        altered = replace(rows[1], result=replace(rows[1].result, metadata=b"substituted"))
        for records in (rows[:-1], rows[::-1], rows + rows[:1], [rows[0], altered, rows[2]],
                        [rows[0], other.records[1], rows[2]]):
            with self.assertRaisesRegex(RuntimeError, "closure"):
                b.verify(report, records, b.closure)
        for closure in (None, other.closure):
            with self.assertRaisesRegex(RuntimeError, "closure"):
                b.verify(report, rows, closure)
        for change in (dict(eligible=True), dict(receipts=report["receipts"][::-1]), dict(extra="x"*LIMIT)):
            with self.assertRaisesRegex(RuntimeError, "closure|oversized"):
                b.verify(dict(report, **change), rows, b.closure)

    def test_boolean_evidence_before_closure(self):
        original = c.rehearse
        for index, key in ((0, "exit"), (1, "exit"), (1, "attempts"), (2, "downloads")):
            def altered(*args, **kwargs):
                report = original(*args, **kwargs)
                row = report["receipts"][index]
                row[key] = bool(row[key])
                return report

            with self.subTest(index=index, key=key), patch.object(c, "rehearse", altered):
                self.stopped(self.boundary(), "numeric receipt", 3)

    def test_inconsistent_summary_before_closure(self):
        original = c.rehearse

        def altered(*args, **kwargs):
            report = original(*args, **kwargs)
            if fault == "build binding":
                report["receipts"][1]["stampSha256"] = "a"*64
            else:
                report["revision"] = "f"*40
            return report

        with patch.object(c, "rehearse", altered):
            for fault in ("input binding", "build binding"):
                self.stopped(self.boundary(), fault, 3)
