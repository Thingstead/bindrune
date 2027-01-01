"""Synthetic recorder records are built separately from retained trace lines."""
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from .interval_map import observe_map
from .observer import digest
from .ordered import VERSION
from .ordered_controller import Controller, Plan, Window, Witness
from .rehearse import PHASES, phase_hashes
from .streams import TRACER, invocation
from .test_observer import CONTROL
from .test_ordered import BASE, FIRST, SECOND
from .test_ordered_controller import archive


def encode(record):
    return json.dumps(record, sort_keys=True, separators=(",", ":")).encode()


class IntervalTests(TestCase):
    def setUp(self):
        private = TemporaryDirectory()
        self.addCleanup(private.cleanup)
        self.root = Path(private.name)
        self.controller = Controller()

    def fixture(self, independent=False, *, prefix="", suffix="", probes=None, tail=None, opened=9):
        case, layout, route, nonce = (("B037", "independent", "/tmp/workspace", "b"*32)
                                      if independent else ("B001", "parent", "/tmp/demo", "a"*32))
        subject = digest(b"synthetic")
        env = b"Linux 6.1.0 #1 SMP aarch64\ntmpfs\n" + TRACER + b"  /usr/bin/strace\n"
        header = (VERSION, subject, digest(env), "bindrune", layout, "T", "implementer", case, nonce)
        argv = ("/tmp/synthetic", *invocation(layout, "app", "json"))
        start = (f'1 execve("/tmp/synthetic", {json.dumps(argv)}, 0x1 /* 0 vars */) = 0\n'
                 f'1 openat(AT_FDCWD<{route}>, "{route}", O_RDONLY) = {opened}<{route}>\n' + prefix)
        end = suffix + (tail if tail is not None else
                        f"1 close(9<{route}>) = 0\n1 exit_group(0) = ?\n1 +++ exited with 0 +++\n")
        middle = (FIRST + SECOND if probes is None else probes).replace("/tmp/demo", route)
        trace = (start + middle + end).encode()
        visit = replace(BASE, route=route)
        plan = Plan(header, argv, (visit,), (digest(start.encode()), digest(end.encode())),
                    0, digest(b""), digest(b""), (digest(b"snapshot"),)*3)
        files = dict.fromkeys(PHASES, b"snapshot")
        files.update(binding=f"{nonce} {layout} {route} {subject}\n".encode(),
                     cwd=(route+"\n").encode(), environment=env, before=CONTROL.encode(),
                     after=CONTROL.replace("0x1", "0x2").encode(), candidate=trace,
                     out=b"", err=b"", status=b"0\n", closing=b"0\n")
        raw = archive(dict(files, seal=phase_hashes(files)))
        store = self.root / (case + ".tar")
        store.write_bytes(raw)
        store.with_suffix(".before").write_bytes(files["before"])
        store.with_suffix(".stderr").write_bytes(b"")
        lo = start.count("\n")
        hi = lo + middle.count("\n")
        witness = Witness(header, digest(raw), files["before"],
                          (Window(lo, hi, "initial", 1, "pre", "root", 1),))
        record = dict(version="sf30b-intervals-v1", header=list(header), archive=digest(raw),
                      trace=digest(trace), visit=["initial", 1, "pre", "destination", route, "root", 9, 1],
                      intervals=[["exec", 0, 1], ["acquire", 1, 2], [".tforge", 2, 3],
                                 [".bind", 3, 4], ["close", 4, 5], ["exit_group", 5, 6], ["exit", 6, 7]])
        return (plan, witness, store), record

    def grade(self, inputs, record, pin=None, controller=None):
        raw = encode(record) if isinstance(record, dict) else record
        return observe_map(controller or Controller(), *inputs, raw, pin or digest(raw))

    def test_pair_and_replay(self):
        for independent in (False, True):
            inputs, record = self.fixture(independent)
            result = self.grade(inputs, record, controller=self.controller)
            self.assertEqual(result.verdict, "matched", result.reasons)
            self.assertEqual([e.child for e in result.events], [".tforge", ".bind"])
            self.assertEqual(self.grade(inputs, record, controller=self.controller).verdict, "rejected")

    def test_independent_binding(self):
        inputs, record = self.fixture()
        _, other = self.fixture(True)
        for key in ("header", "archive", "trace", "visit"):
            self.assertEqual(self.grade(inputs, dict(record, **{key: other[key]})).verdict, "rejected")
        self.assertEqual(self.grade(inputs, record, "0"*64).verdict, "rejected")
        for bad in (dict(record, extra=True), b"{" + encode(record)[1:-1] + b',"trace":"x"}',
                    b"x"*65537, b"\xff"):
            self.assertEqual(self.grade(inputs, bad).verdict, "rejected")
        self.assertEqual(observe_map(Controller(), *inputs, None, None).verdict, "blocked")

    def test_inventory(self):
        inputs, record = self.fixture()
        rows = record["intervals"]
        for altered in (rows[:-1], rows[::-1], rows + rows[-1:],
                        [["exec", False, 1]] + rows[1:], rows[:3] + [[".bind", 2, 4]] + rows[4:],
                        rows[:3] + [[".bind", 4, 5]] + rows[4:]):
            self.assertEqual(self.grade(inputs, dict(record, intervals=altered)).verdict, "rejected")

    def test_resumed_calls(self):
        def split(probe):
            return probe.replace(" = -1", " <unfinished ...>\n1 <... openat resumed> = -1")

        close = ("1 close(9</tmp/workspace> <unfinished ...>\n1 <... close resumed>) = 0\n"
                 "1 exit_group(0) = ?\n1 +++ exited with 0 +++\n")
        for index, change in ((2, dict(probes=split(FIRST) + SECOND)),
                              (3, dict(independent=True, probes=FIRST + split(SECOND))),
                              (4, dict(independent=True, tail=close))):
            inputs, record = self.fixture(**change)
            self.assertEqual(self.grade(inputs, record).verdict, "rejected")
            record["intervals"][index][2] += 1
            for row in record["intervals"][index+1:]:
                row[1] += 1
                row[2] += 1
            self.assertEqual(self.grade(inputs, record).verdict, "matched")

    def test_failed_teardown(self):
        for independent, route in ((False, "/tmp/demo"), (True, "/tmp/workspace")):
            close = f"1 close(9<{route}>) = "
            tail = close + "-1 EBADF (Bad file descriptor)\n1 exit_group(0) = ?\n1 +++ exited with 0 +++\n"
            inputs, record = self.fixture(independent, tail=tail)
            self.assertEqual(self.grade(inputs, record).reasons, ("fail:surroundings",))
            tail = close + "0\n1 exit_group(5) = ?\n1 +++ exited with 5 +++\n"
            inputs, record = self.fixture(independent, tail=tail)
            self.assertEqual(self.grade(inputs, record).verdict, "failed")

    def test_surroundings_and_teardown(self):
        for change in (dict(opened=8), dict(prefix=FIRST), dict(suffix=SECOND), dict(probes=SECOND + FIRST),
                       dict(tail="1 close(8</tmp/demo>) = 0\n1 exit_group(0) = ?\n1 +++ exited with 0 +++\n")):
            inputs, record = self.fixture(**change)
            self.assertEqual(self.grade(inputs, record).verdict, "failed")
        inputs, record = self.fixture(tail="1 close(9</tmp/demo>) = 0\n1 exit_group(0) = ?\n")
        self.assertEqual(self.grade(inputs, record).verdict, "blocked")
        inputs, _ = self.fixture(suffix='1 write(8, "x", 1) = -1 EACCES (Permission denied)\n')
        self.assertEqual(observe_map(Controller(), *inputs, None, None).verdict, "failed")

    def test_archive_drift_between_checks(self):
        inputs, record = self.fixture()
        other, _ = self.fixture(True)

        class Replaced(Controller):
            def observe_store(self, plan, witness, store):
                result = super().observe_store(plan, witness, store)
                store.write_bytes(other[2].read_bytes())
                return result

        result = self.grade(inputs, record, controller=Replaced())
        self.assertEqual(result.reasons, ("reject:archive",))

    def test_archive_unavailable_after_match(self):
        inputs, record = self.fixture(True)

        class Unavailable(Controller):
            def observe_store(self, plan, witness, store):
                result = super().observe_store(plan, witness, store)
                store.rename(store.with_suffix(".unavailable"))
                return result

        result = self.grade(inputs, record, controller=Unavailable())
        self.assertEqual((result.verdict, result.reasons), ("blocked", ("block:store",)))

    def test_scope_and_identity(self):
        (plan, witness, store), record = self.fixture()
        # Relabeling the private executable as public violates invocation binding.
        for index, wrong, expected in ((5, "P", "failed"), (7, "B037", "rejected")):
            header = (*plan.header[:index], wrong, *plan.header[index+1:])
            inputs = (replace(plan, header=header), replace(witness, header=header), store)
            self.assertEqual(self.grade(inputs, dict(record, header=header)).verdict, expected)
        for index, value in ((5, "another-root"), (6, 8), (7, 2)):
            wrong = record["visit"].copy()
            wrong[index] = value
            self.assertEqual(self.grade((plan, witness, store), dict(record, visit=wrong)).verdict,
                             "rejected")
