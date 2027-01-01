"""Local strace and archive fixtures only. Never start a subject or Docker."""
from dataclasses import replace
import io
import json
import tarfile
from unittest import TestCase

from .observer import digest
from .ordered import VERSION
from .ordered_controller import Plan, Witness, Window, Controller
from .rehearse import PHASES, phase_hashes
from .streams import TRACER, invocation
from .test_observer import CONTROL
from .test_ordered import BASE, FIRST, SECOND, directory


def archive(files):
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w") as out:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            out.addfile(info, io.BytesIO(data))
    return raw.getvalue()


class ControllerTests(TestCase):
    def setUp(self):
        self.subject = digest(b"synthetic")
        self.env = b"Linux 6.1.0 #1 SMP aarch64\ntmpfs\n" + TRACER + b"  /usr/bin/strace\n"
        self.header = (VERSION, self.subject, digest(self.env), "bindrune", "parent",
                       "P", "implementer", "synthetic-stream", "a"*32)
        argv = ("/tmp/bindrune", *invocation("parent", "app", "json"))
        self.start = (f'1 execve("/tmp/bindrune", {json.dumps(argv)}, 0x1 /* 0 vars */) = 0\n'
                      '1 openat(AT_FDCWD</tmp/demo>, "/tmp/demo", O_RDONLY) = 9</tmp/demo>\n')
        self.end = ('1 close(9</tmp/demo>) = 0\n1 exit_group(3) = ?\n'
                    '1 +++ exited with 3 +++\n')
        self.visit = replace(BASE, states=("occupied", "occupied"))
        self.trace = self.start + directory(".tforge") + self.end
        self.plan = Plan(self.header, argv, (self.visit,), (digest(self.start.encode()),
                         digest(self.end.encode())), 3, digest(b""), digest(b""), (digest(b"snapshot"),) * 3)
        self.files = dict.fromkeys(PHASES, b"snapshot")
        self.files.update(binding=("a"*32 + f" parent /tmp/demo {self.subject}\n").encode(),
                          cwd=b"/tmp/demo\n", environment=self.env, before=CONTROL.encode(),
                          after=CONTROL.replace("0x1", "0x2").encode(), candidate=self.trace.encode(),
                          out=b"", err=b"", closing=b"0\n", status=b"3\n")
        self.window = Window(2, 4, "initial", 1, "pre", "root", 1)

    def run_case(self, *, plan=None, windows=None, controller=None, **changes):
        files = dict(self.files, **changes)
        files["seal"] = phase_hashes(files)
        raw = archive(files)
        witness = Witness(self.header, digest(raw), self.files["before"],
                          (self.window,) if windows is None else windows)
        return (controller or Controller()).observe(plan or self.plan, witness, raw)

    def test_full_capture(self):
        controller = Controller()
        result = self.run_case(controller=controller)
        self.assertEqual(result.verdict, "matched")
        self.assertEqual([e.operation for e in result.events], ["openat", "close"])
        self.assertEqual(self.run_case(controller=controller).verdict, "rejected")

    def test_unauthorized_suffix_and_gaps(self):
        bad = b'1 write(8, "x", 1) = -1 EACCES (Permission denied)\n'
        for trace in (bad + self.trace.encode(), self.trace.encode() + bad,
                      self.trace.replace(self.end, SECOND + self.end).encode()):
            self.assertEqual(self.run_case(candidate=trace, after=b"").verdict, "failed")
        self.assertEqual(self.run_case(after=b"").verdict, "blocked")
        self.assertEqual(self.run_case(after=b"", **{"post.state": b"changed"}).verdict, "failed")
        self.assertEqual(self.run_case(status=b"0\n").verdict, "failed")

    def test_wrong_custody_or_window(self):
        for changes in (dict(binding=b"bad"), dict(before=self.files["after"]),
                        dict(environment=b"other")):
            self.assertEqual(self.run_case(**changes).verdict, "rejected")
        for windows in ((), (self.window, self.window), (replace(self.window, phase="edit"),),
                        (replace(self.window, start=-1),), (replace(self.window, stop=100),)):
            self.assertEqual(self.run_case(windows=windows).verdict, "rejected")

    def test_retained_controller_store(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        files = dict(self.files, seal=phase_hashes(self.files))
        raw = archive(files)
        witness = Witness(self.header, digest(raw), files["before"], (self.window,))
        with TemporaryDirectory() as tmp:
            store = Path(tmp) / "trial.tar"
            store.write_bytes(raw)
            store.with_suffix(".before").write_bytes(files["before"])
            def grade(record=witness):
                return Controller().observe_store(self.plan, record, store).verdict
            self.assertEqual(grade(), "blocked")
            store.with_suffix(".stderr").write_bytes(b"")
            self.assertEqual(grade(), "matched")
            self.assertEqual(grade(replace(witness, archive_pin=digest(b"other"))), "rejected")
            store.with_suffix(".stderr").write_bytes(b"error")
            self.assertEqual(grade(), "rejected")
            store.with_suffix(".stderr").write_bytes(b"")
            store.with_suffix(".before").write_bytes(files["after"])
            self.assertEqual(grade(), "rejected")

    def test_multiple_windows(self):
        visits = (BASE, replace(BASE, phase="edit"), replace(BASE, phase="refresh", position="post"))
        windows = tuple(replace(self.window, phase=v.phase, position=v.position,
                                start=2+i*2, stop=4+i*2) for i, v in enumerate(visits))
        end = self.end.replace("3", "5")
        trace = self.start + (FIRST + SECOND)*3 + end
        plan = replace(self.plan, visits=visits, status=5, outside=(
            digest(self.start.encode()), digest(b""), digest(b""), digest(end.encode())))
        def grade(rows):
            return self.run_case(plan=plan, windows=rows, candidate=trace.encode(), status=b"5\n")
        self.assertEqual(grade(windows).verdict, "matched")
        self.assertEqual(grade(windows[::-1]).verdict, "rejected")
        self.assertEqual(grade((windows[0], windows[0], windows[2])).verdict, "rejected")
        self.assertEqual(grade((*windows[:2], replace(windows[2], complete=False))).verdict, "blocked")

    def test_even_pinned_attempt_is_forbidden(self):
        for call in ('write(8, "x", 1)', 'connect(8, ...)', 'openat(9, "x", O_CREAT)'):
            end = f"1 {call} = -1 EACCES (Permission denied)\n" + self.end
            plan = replace(self.plan, outside=(self.plan.outside[0], digest(end.encode())))
            result = self.run_case(plan=plan, candidate=self.trace.replace(self.end, end).encode())
            self.assertIn("fail:attempt", result.reasons)

    def pinned_tail(self, tail):
        plan = replace(self.plan, outside=(self.plan.outside[0], digest(tail.encode())))
        return self.run_case(plan=plan, candidate=self.trace.replace(self.end, tail).encode())

    def test_thread_entry_order(self):
        child = "2 read(7, \"x\", 1) = 1\n"
        exit_lines = self.end + "2 +++ exited with 3 +++\n"
        for prefix in (child, child + "1 clone(flags=CLONE_THREAD) = 2\n",
                       "2 clone(flags=CLONE_THREAD) = 2\n"):
            self.assertEqual(self.pinned_tail(prefix + exit_lines).verdict, "blocked")
        interleaved = ("1 clone(flags=CLONE_THREAD <unfinished ...>\n" + child
                       + "1 <... clone resumed>) = 2\n")
        self.assertEqual(self.pinned_tail(interleaved + exit_lines).verdict, "matched")

    def test_open_flags(self):
        for flags, verdict in (("O_RDONLY", "matched"), ("O_RDONLY|O_CREAT", "failed"),
                               ("O_RDWR|O_CLOEXEC", "failed")):
            call = f'1 openat(9</tmp/O_TRUNC>, "O_CREAT", {flags}) = -1 ENOENT (No such file or directory)\n'
            self.assertEqual(self.pinned_tail(call + self.end).verdict, verdict)

    def test_independent_controller_retention(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from . import rehearse

        argv = ("/tmp/bindrune", *invocation("independent", "app", "json"))
        header = (*self.header[:4], "independent", *self.header[5:])
        opening = self.start.splitlines(keepends=True)[1]
        start = (f'1 execve("/tmp/bindrune", {json.dumps(argv)}, 0x1 /* 0 vars */) = 0\n'
                 + opening.replace("/tmp/demo", "/tmp/workspace"))
        end = self.end.replace("/tmp/demo", "/tmp/workspace")
        trace = start + directory(".tforge").replace("/tmp/demo", "/tmp/workspace") + end
        plan = replace(self.plan, header=header, argv=argv,
                       visits=(replace(self.visit, route="/tmp/workspace"),),
                       outside=(digest(start.encode()), digest(end.encode())))
        files = dict(self.files, candidate=trace.encode(), cwd=b"/tmp/workspace\n",
                     binding=("a"*32 + f" independent /tmp/workspace {self.subject}\n").encode())
        files["seal"] = phase_hashes(files)
        raw = archive(files)
        before = files["before"]
        witness = Witness(header, digest(raw), before, (self.window,))
        # Exercise the actual retention and release logic with in-memory pipes.
        with TemporaryDirectory() as tmp, patch.object(rehearse.subprocess, "Popen") as launch, \
                patch.object(rehearse.secrets, "token_hex", return_value=header[-1]):
            store = Path(tmp) / "trial.tar"
            proc = launch.return_value.__enter__.return_value
            proc.stdout = io.BytesIO(f"{len(before)}\n".encode() + before + raw)
            proc.stdin = io.BytesIO()
            proc.wait.return_value = 0
            rehearse.capture_trial("independent", b"synthetic", store, self.subject, list(argv[1:]))
            result = Controller().observe_store(plan, witness, store)
            self.assertEqual(result.verdict, "matched", result.reasons)
