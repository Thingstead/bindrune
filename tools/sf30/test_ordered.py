from dataclasses import replace
from unittest import TestCase

from .observer import DIRECTORY
from .ordered import Visit, Capture, observe, VERSION


def attempt(fd, path, name, result):
    return f'1 openat({fd}<{path}>, "{name}", {DIRECTORY}) = {result}\n'


ROOT = "/tmp/demo"
FIRST = attempt(9, ROOT, ".tforge", "-1 ENOENT (No such file or directory)")
SECOND = attempt(9, ROOT, ".bind", "-1 ENOENT (No such file or directory)")
BASE = Visit("initial", 1, "pre", "destination", ROOT, "root", 9, 1, ("absent", "absent"))
HEADER = (VERSION, "subject", "target", "bindrune", "parent", "P", "implementer", "variant", "challenge")


def window(v, trace, n=1, **kw):
    return Capture(HEADER, n, v.phase, v.occurrence, v.position, v.parent, v.generation, trace, **kw)


class OrderedTests(TestCase):
    def test_absence(self):
        c = window(BASE, FIRST + SECOND)
        self.assertEqual(observe(HEADER, (BASE,), (c,), 0, teardown=True).verdict, "matched")
        for trace in (FIRST, SECOND + FIRST, FIRST * 2, FIRST + SECOND + FIRST):
            self.assertEqual(observe(HEADER, (BASE,), (replace(c, trace=trace),), 0, teardown=True).verdict, "failed")

    def test_decisive_stop(self):
        for states, name, prefix in [(("occupied", "occupied"), ".tforge", ""),
                                     (("absent", "occupied"), ".bind", FIRST)]:
            v = replace(BASE, states=states)
            trace = prefix + directory(name)
            c = window(v, trace)
            self.assertEqual(compare(v, c, 3), "matched")
            self.assertEqual(compare(v, c, 0), "failed")
            for bad in (trace + SECOND, trace.split("1 close")[0], trace + '1 connect(8, ...) = -1 EPERM\n',
                        trace.replace("close(10", "close(11"), trace.replace("NOFOLLOW", "FOLLOW")):
                self.assertEqual(compare(v, replace(c, trace=bad), 3), "failed")
            with self.assertRaises(ValueError):
                observe(HEADER, (v, BASE), (c,), 3, teardown=True)

    def test_seed_then_marker(self):
        v = replace(BASE, boundary="checkout", states=("seed", "marker"))
        trace = directory(".tforge", "ENOENT") + directory(".bind", "ENOTDIR")
        got = observe(HEADER, (v,), (window(v, trace),), 3, teardown=True)
        self.assertEqual(got.verdict, "matched")
        self.assertEqual([e.generation for e in got.events if e.child == "workspace.yaml"], [1, 2])
        for bad in (directory(".tforge", "ENOENT"), trace.replace("10<", "9<", 1),
                    trace.replace("ENOTDIR", "ENOENT"), trace.replace("workspace.yaml", "secret")):
            self.assertEqual(compare(v, window(v, bad), 3), "failed")

    def test_edit_refresh_and_replay(self):
        schedule = [BASE, replace(BASE, phase="edit"), replace(BASE, phase="edit", occurrence=2),
                    replace(BASE, phase="refresh", position="post")]
        rows = [window(v, FIRST + SECOND, n) for n, v in enumerate(schedule, 1)]
        def grade(captures):
            return observe(HEADER, schedule, captures, 5, teardown=True).verdict
        self.assertEqual(grade(rows), "matched")
        self.assertEqual(grade(rows[:1] + rows[2:]), "rejected")
        for field, wrong in dict(parent="other", occurrence=2, generation=2, phase="initial",
                                 position="post", ordinal=1, header=HEADER[:-1] + ("replay",)).items():
            self.assertEqual(grade(rows[:1] + [replace(rows[1], **{field: wrong})] + rows[2:]), "rejected")
        self.assertEqual(grade(rows[:1] + [replace(rows[1], trace="")] + rows[2:]), "failed")

    def test_evidence_gaps(self):
        self.assertEqual(compare(BASE, window(BASE, None)), "blocked")
        self.assertEqual(compare(BASE, window(BASE, FIRST, complete=False)), "blocked")
        self.assertEqual(compare(BASE, window(BASE, FIRST + SECOND + '1 close(9 <unfinished ...>\n')), "blocked")
        forbidden = window(BASE, '1 write(7, "x", 1) = -1 EACCES (Permission denied)\n', complete=False)
        got = observe(HEADER, (BASE,), (forbidden,), None, teardown=False)
        self.assertEqual(got.verdict, "failed")
        self.assertIn("block:teardown", got.reasons)
        self.assertEqual(observe(HEADER, (), (), 130, teardown=True).verdict, "matched")
        self.assertEqual(observe(HEADER, (), (forbidden,), 130, teardown=True).verdict, "rejected")

    def test_listing(self):
        listing = (".BiNd", "app", ".TfOrGe")
        v = replace(BASE, position="scan", boundary="listing", states=("seed", "seed"), listing=listing)
        trace = listed(".TfOrGe") + listed(".BiNd")
        c = window(v, trace, listing=listing)
        self.assertEqual(compare(v, c), "matched")
        for bad in (trace.lower(), trace.replace(".BiNd", ".bind"), listed(".BiNd") + listed(".TfOrGe"),
                    trace.replace("AT_SYMLINK_NOFOLLOW", "0"), FIRST + trace):
            self.assertEqual(compare(v, replace(c, trace=bad)), "failed")
        self.assertEqual(compare(v, replace(c, listing=None)), "blocked")
        with self.assertRaises(ValueError):
            compare(replace(v, listing=listing + (".bind",)), c)
        empty = replace(v, states=("absent", "absent"), listing=("app",))
        self.assertEqual(compare(empty, window(empty, "", listing=("app",))), "matched")
        self.assertEqual(compare(empty, window(empty, FIRST, listing=("app",))), "failed")

    def test_independent(self):
        h = HEADER[:4] + ("independent",) + HEADER[5:]
        with self.assertRaises(ValueError):
            observe(h, (replace(BASE, boundary="route"),), (), 0, teardown=True)
        c = replace(window(BASE, FIRST + SECOND), header=h)
        self.assertEqual(observe(h, (BASE,), (c,), 0, teardown=True).verdict, "matched")


def compare(v, c, code=0):
    return observe(HEADER, (v,), (c,), code, teardown=True).verdict


def directory(name, marker=None):
    path = ROOT + "/" + name
    trace = attempt(9, ROOT, name, f"10<{path}>")
    if marker:
        trace += attempt(10, path, "workspace.yaml", f"-1 {marker} (fixture)")
    return trace + f"1 close(10<{path}>) = 0\n"


def listed(name):
    path = ROOT + "/" + name
    return (f'1 newfstatat(9<{ROOT}>, "{name}", {{st_mode=S_IFDIR|0700, st_size=40, ...}}, AT_SYMLINK_NOFOLLOW) = 0\n'
            f'1 openat(9<{ROOT}>, "{name}", O_RDONLY|O_NOFOLLOW|O_CLOEXEC) = 10<{path}>\n'
            f'1 newfstatat(10<{path}>, "workspace.yaml", 0x99, AT_SYMLINK_NOFOLLOW) = -1 ENOENT (fixture)\n'
            f'1 close(10<{path}>) = 0\n')


class ListingTests(TestCase):
    def test_pinned_identity_only(self):
        call = f'newfstatat(9<{ROOT}>, ".bind", {{st_mode=S_IFDIR|0700, st_size=40, ...}}, AT_SYMLINK_NOFOLLOW) = 0'
        v = replace(BASE, position="scan", boundary="listing", states=("absent", "seed"),
                    listing=(".bind",), identity=((2, call),))
        lines = listed(".bind").splitlines(keepends=True)
        lines.insert(2, "1 " + call + "\n")
        c = window(v, "".join(lines), listing=v.listing)
        self.assertEqual(compare(v, c), "matched")
        for other in ["sibling", "workspace.yaml", ".tforge"]:
            with self.assertRaises(ValueError):
                compare(replace(v, identity=((2, call.replace(".bind", other)),)), c)
        self.assertEqual(compare(v, replace(c, trace=listed(".bind"))), "failed")

    def test_gap_is_not_a_witness(self):
        self.assertEqual(compare(BASE, window(BASE, "truncated\n" + SECOND)), "blocked")
        self.assertEqual(compare(BASE, window(BASE, "truncated\n" + SECOND + FIRST)), "failed")
        self.assertEqual(compare(BASE, window(BASE, FIRST + SECOND), 3), "failed")

    def test_no_metadata_after_decision(self):
        for state in ("marker", "denied"):
            v = replace(BASE, boundary="listing", position="scan", states=(state, "seed"),
                        listing=(".bind", ".tforge"))
            trace = listed(".tforge")
            if state == "marker":
                trace = trace.replace("0x99", "{st_mode=S_IFREG|0600, st_size=8, ...}").replace("-1 ENOENT (fixture)", "0")
            else:
                trace = trace.replace("ENOENT", "EACCES")
            c = window(v, trace, listing=v.listing)
            self.assertEqual(compare(v, c, 3), "matched")
            self.assertEqual(compare(v, replace(c, trace=trace + listed(".bind")), 3), "failed")
            for name in v.listing:
                call = listed(name).splitlines()[0][2:]
                with self.assertRaises(ValueError):
                    compare(replace(v, identity=((3, call),)), c, 3)
            with self.assertRaises(ValueError):
                compare(replace(v, identity=((2, listed(".bind").splitlines()[0][2:]),)), c, 3)
        unsafe = replace(v, states=("unsafe", "seed"))
        trace = listed(".tforge").splitlines(True)[0].replace("S_IFDIR", "S_IFLNK")
        c = window(unsafe, trace, listing=unsafe.listing)
        self.assertEqual(compare(unsafe, c, 3), "matched")
        self.assertEqual(compare(unsafe, replace(c, trace=trace + listed(".bind")), 3), "failed")

    def test_identity_positions(self):
        lines = listed(".bind").splitlines(True)
        call = lines[0][2:].strip()
        v = replace(BASE, boundary="listing", position="scan", states=("absent", "seed"),
                    listing=(".bind",), identity=((2, call), (3, call)))
        c = window(v, "".join(lines[:2] + [lines[0]] * 2 + lines[2:]), listing=v.listing)
        self.assertEqual(compare(v, c), "matched")
        for positions in ((2, 2), (3, 2)):
            with self.assertRaises(ValueError):
                compare(replace(v, identity=tuple((i, call) for i in positions)), c)

    def test_closed_generation_cannot_become_root(self):
        v = replace(BASE, boundary="checkout", states=("seed", "absent"))
        first = window(v, directory(".tforge", "ENOENT") + SECOND)
        for generation, verdict in [(1, "rejected"), (2, "matched")]:
            later = replace(BASE, position="post", fd=10, generation=generation)
            second = window(later, (FIRST + SECOND).replace("9<", "10<"), 2)
            self.assertEqual(observe(HEADER, (v, later), (first, second), 0, teardown=True).verdict, verdict)
