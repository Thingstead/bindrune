"""Independent synthetic transcripts and mutations for the D36 boundary table."""
from dataclasses import replace
from itertools import product
from unittest import TestCase

from .bindrune import Event, Trial, expected, matches

EMPTY = ("absent", "absent")
BASE = Trial("subject-a", "bindrune", "parent", "destination", EMPTY)
FLAGS = "O_RDONLY|O_NOCTTY|O_NONBLOCK|O_NOFOLLOW|O_CLOEXEC|O_DIRECTORY"


def fresh():
    def row(order, op, result, child="", pinned=False):
        return Event("bindrune-boundary-fixture-v1", "subject-a", "synthetic-linux-arm64",
                     "bindrune", "parent", "destination", "initial", order, "/tmp/demo",
                     "root" if pinned else "", "9" if pinned else "", int(pinned),
                     op, child, FLAGS if child else "", result)
    return (row(1, "consent", "granted"), row(2, "pin", "ok", pinned=True),
            row(3, "openat", "ENOENT", ".tforge", True),
            row(4, "openat", "ENOENT", ".bind", True),
            row(5, "close", "ok", pinned=True), row(6, "report", "clear"),
            row(7, "teardown", "complete"))


class BoundaryTests(TestCase):
    def test_fresh_and_binding(self):
        rows = fresh()
        self.assertTrue(matches(BASE, rows))
        for key, value in dict(version="old", subject="other", target="mac", command="other",
                               layout="independent", role="route", phase="refresh", order=3,
                               route="/tmp", parent="other", descriptor="10", generation=2,
                               operation="stat", child=".tforge", flags="O_RDONLY", result="EACCES").items():
            with self.subTest(key=key):
                self.assertFalse(matches(BASE, rows[:3] + (replace(rows[3], **{key: value}),) + rows[4:]))
        for i in range(len(rows)):
            self.assertFalse(matches(BASE, rows[:i] + rows[i + 1:]))
            self.assertFalse(matches(BASE, rows[:i + 1] + rows[i:]))
        self.assertFalse(matches(BASE, (rows[2], *rows[:2], *rows[3:])))
        self.assertFalse(matches(BASE, (*rows[:2], rows[3], rows[2], *rows[4:])))

    def test_destination_prefixes(self):
        for command, layout, first, second in product(
                ("thingstead-forge", "bindrune"), ("parent", "independent"),
                ("absent", "occupied", "unsafe"), ("absent", "occupied", "unsafe")):
            trial = replace(BASE, command=command, layout=layout, initial=(first, second))
            rows = expected(trial)
            names = [r.child for r in rows if r.operation == "openat"]
            self.assertEqual(names, [".tforge", ".bind"] if first == "absent" else [".tforge"])
            self.assertEqual(rows[-2].result, "clear" if trial.initial == EMPTY else "refuse")
            self.assertEqual(rows[-1].phase, "initial")
            self.assertEqual(rows[-1].route, "/tmp/demo" if layout == "parent" else "/tmp/workspace")
            self.assertEqual(rows[-1].command, command)
            self.assertFalse(matches(trial, rows + (fresh()[3],)))

    def test_marker_and_refresh(self):
        for role, state in product(("route", "checkout"), ("seed", "marker", "denied")):
            trial = replace(BASE, role=role, initial=("seed", "seed"), refresh=(state, "seed"))
            rows = expected(trial)
            probes = [r for r in rows if r.operation == "openat"]
            self.assertEqual([r.child for r in probes[:4]],
                             [".tforge", "workspace.yaml", ".bind", "workspace.yaml"])
            self.assertEqual([r.generation for r in probes[1::2]],
                             [1, 2, 3, 4] if state == "seed" else [1, 2, 3])
            self.assertEqual(rows[-2].result, "clear" if state == "seed" else "refuse")
            self.assertFalse(matches(trial, tuple(replace(r, phase="initial") for r in rows)))
            self.assertFalse(matches(trial, tuple(replace(r, generation=1) if r.descriptor == "10"
                                                  else r for r in rows)))
            self.assertFalse(matches(trial, tuple(r for r in rows if r.phase != "refresh")))
            second = expected(replace(trial, initial=EMPTY, refresh=("absent", "marker")))
            self.assertEqual(second[-2].result, "refuse")
            self.assertEqual([r.child for r in second if r.phase == "refresh" and r.operation == "openat"],
                             [".tforge", ".bind", "workspace.yaml"])

    def test_checkout_seed_then_marker(self):
        trial = replace(BASE, role="checkout", initial=("seed", "marker"))
        consent, pin, first, second, close, report, end = (
            replace(r, role="checkout", route="/tmp/demo/app") for r in fresh())
        rows = (consent, pin, replace(first, result="opened"),
                replace(pin, order=4, child=".tforge", parent="legacy", descriptor="10"),
                replace(first, order=5, parent="legacy", descriptor="10", child="workspace.yaml"),
                replace(close, order=6, parent="legacy", descriptor="10"),
                replace(second, order=7, result="opened"),
                replace(pin, order=8, child=".bind", parent="replacement", descriptor="10", generation=2),
                replace(second, order=9, parent="replacement", descriptor="10", generation=2,
                        child="workspace.yaml", result="ENOTDIR"),
                replace(close, order=10, parent="replacement", descriptor="10", generation=2),
                replace(close, order=11), replace(report, order=12, result="refuse"),
                replace(end, order=13))
        self.assertTrue(matches(trial, rows))
        self.assertFalse(matches(trial, rows[:8] + (replace(rows[8], result="ENOENT"),) + rows[9:]))

    def test_renewed_consent_and_parent_generation(self):
        trial = replace(BASE, refresh=EMPTY)
        consent, pin, first, second, close, report, end = fresh()
        rows = (*fresh()[:-1],
                replace(consent, phase="refresh", order=7),
                replace(pin, phase="refresh", order=8, generation=2),
                replace(first, phase="refresh", order=9, generation=2),
                replace(second, phase="refresh", order=10, generation=2),
                replace(close, phase="refresh", order=11, generation=2),
                replace(report, phase="refresh", order=12),
                replace(end, phase="refresh", order=13))
        self.assertTrue(matches(trial, rows))
        self.assertFalse(matches(trial, rows[:6] + rows[7:]))
        self.assertFalse(matches(trial, (*rows[:6], rows[7], rows[6], *rows[8:])))
        for i in range(7, 11):
            self.assertFalse(matches(trial, (*rows[:i], replace(rows[i], generation=1), *rows[i + 1:])))

    def test_denied_route_and_checkout(self):
        for role in ("route", "checkout"):
            for states, children in (
                    (("unsafe", "seed"), [".tforge"]),
                    (("absent", "unsafe"), [".tforge", ".bind"]),
                    (("seed", "denied"), [".tforge", "workspace.yaml", ".bind", "workspace.yaml"])):
                rows = expected(replace(BASE, role=role, initial=states))
                probes = [r for r in rows if r.operation == "openat"]
                self.assertEqual([r.child for r in probes], children)
                self.assertEqual(probes[-1].result, "EACCES")
                self.assertEqual(rows[-2].result, "refuse")

    def test_no_fallback(self):
        trial = replace(BASE, initial=("occupied", "occupied"))
        consent, pin, first, _, close, report, end = fresh()
        rows = (consent, pin, replace(first, result="opened"),
                replace(pin, order=4, child=".tforge", parent="legacy", descriptor="10"),
                replace(close, parent="legacy", descriptor="10"), replace(close, order=6),
                replace(report, order=7, result="refuse"), replace(end, order=8))
        self.assertTrue(matches(trial, rows))
        self.assertTrue(matches(replace(trial, initial=("occupied", "absent")), rows))
        for op in ("getdents64", "write", "connect", "openat"):
            denied = replace(rows[2], operation=op, child="sibling", result="EACCES")
            for i in range(3, len(rows) + 1):
                self.assertFalse(matches(trial, rows[:i] + (denied,) + rows[i:]))
        for i in (4, 5):
            self.assertFalse(matches(trial, rows[:i] + rows[i + 1:]))
        with self.assertRaises(ValueError):
            expected(replace(trial, refresh=EMPTY))
        with self.assertRaises(ValueError):
            expected(replace(BASE, initial=("seed", "absent")))
