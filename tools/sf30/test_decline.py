"""Synthetic refusal grading challenges. No external processes or fixture execution."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from .decline import BINARY, Refusal, main, observe, receipt, scope
from .observer import RUNTIME
from .rehearse import WORK, phase_hashes
from .streams import TRACER, invocation
from .test_observer import CONTROL


def evidence(layout, first):
    cwd = WORK[layout]
    args = invocation(layout, first, "text")
    argv = json.dumps(["/tmp/forge", *args])
    events = Refusal(layout).events
    events[events.index("readable")] = (
        "ppoll([{fd=0</dev/pts/0<char 136:0>>, events=POLLIN}], 1, {tv_sec=0, tv_nsec=30000000}, "
        "NULL, 0) = 1 ([{fd=0, revents=POLLIN}], left {tv_sec=0, tv_nsec=100})")
    lines = [f'execve("/tmp/forge", {argv}, 0x1 /* 0 vars */) = 0']
    for fd, path in enumerate(sorted(RUNTIME), 3):
        target = path.replace("/proc/self/", "/proc/1/")
        lines.extend([f'openat(AT_FDCWD<{cwd}>, "{path}", O_RDONLY) = {fd}<{target}>',
                      f'read({fd}<{target}>, "x", 1) = 1'])
        if not path.endswith("/cpu.max"):
            lines.append(f"close({fd}<{target}>) = 0")
    lines.extend([*events, "exit_group(130) = ?", "+++ exited with 130 +++"])
    files = {f"{phase}.{key}": b"stable" for phase in ("pre", "post")
             for key in ("source", "state", "destination")}
    files.update(before=CONTROL.encode(), after=CONTROL.replace("0x1", "0x2").encode(),
                 candidate="".join("1 " + line + "\n" for line in lines).encode(),
                 environment=b"Linux 6.1.0 #1 SMP aarch64\ntmpfs\n" + TRACER + b"  /usr/bin/strace\n",
                 binding=f"{'a'*32} {layout} {cwd} {BINARY}\n".encode(), cwd=(cwd+"\n").encode(),
                 out=(scope(layout)+"Ready > ").replace("\n", "\r\n").encode(),
                 err=b"cancelled\n", status=b"130\n", closing=b"0\n", restored=receipt(b"a"*32, args))
    files["seal"] = phase_hashes(files, ("restored",))
    return files, args


class DeclineTests(TestCase):
    def setUp(self):
        self.files, self.args = evidence("parent", "app")

    def grade(self, **changes):
        files = dict(self.files, **changes)
        files["seal"] = phase_hashes(files, ("restored",))
        return observe(files, "parent", self.args).verdict()

    def test_layout_and_order(self):
        for layout in WORK:
            for first in ("app", "api"):
                files, args = evidence(layout, first)
                self.assertEqual(observe(files, layout, args).verdict(), "ready")
                self.assertNotEqual(observe(files, layout, list(reversed(args))).verdict(), "ready")

    def test_missing_event_or_early_answer(self):
        lines = self.files["candidate"].splitlines(keepends=True)
        for i, line in enumerate(lines):
            with self.subTest(index=i):
                self.assertNotEqual(self.grade(candidate=b"".join(lines[:i]+lines[i+1:])), "ready")
        enter = next(line for line in lines if b"read(0" in line)
        lines.remove(enter)
        lines.insert(4, enter)
        self.assertNotEqual(self.grade(candidate=b"".join(lines)), "ready")

    def test_forbidden_attempt_even_if_denied(self):
        for call in (b'openat(AT_FDCWD</tmp/demo>, "app", O_RDONLY) = 3</tmp/demo/app>',
                     b'openat(AT_FDCWD</tmp/demo>, "private", O_RDONLY) = -1 EACCES',
                     b'newfstatat(AT_FDCWD</tmp/demo>, ".tforge", 0, 0) = -1 ENOENT',
                     b'connect(4, {}, 16) = -1 EPERM', b'write(3</tmp/state/lock>, "x", 1) = 1'):
            trace = self.files["candidate"].replace(b"1 exit_group", b"1 "+call+b"\n1 exit_group")
            self.assertEqual(self.grade(candidate=trace), "failed")

    def test_resealed_substitutions(self):
        for key in ("before", "after", "status", "closing", "environment", "out", "err", "restored",
                    "post.source", "post.destination", "post.state", "binding", "cwd"):
            with self.subTest(key=key):
                self.assertNotEqual(self.grade(**{key: b"changed"}), "ready")
        wrong = self.files["out"].replace(b"No, cancel", b"Yes, inspect")
        self.assertNotEqual(self.grade(out=wrong), "ready")

    def test_receipt_and_seal_required(self):
        self.files["seal"] = phase_hashes(self.files)
        self.assertFalse(observe(self.files, "parent", self.args).complete)
        del self.files["restored"]
        self.assertFalse(observe(self.files, "parent", self.args).complete)

    def test_wrong_pins_before_store(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/"bad"
            path.write_bytes(b"wrong")
            with self.assertRaises(ValueError):
                main(path, path, Path(tmp)/"private")
            self.assertFalse((Path(tmp)/"private").exists())

    def test_terminal_intervals(self):
        lines = self.files["candidate"].splitlines(keepends=True)
        ready = next(i for i, line in enumerate(lines) if b'"Ready > "' in line)
        enter = next(i for i, line in enumerate(lines) if b"read(0<" in line)
        self.assertEqual(enter, ready+2)
        for index, op in ((enter, b"read"), (enter-1, b"ppoll")):
            for start in (ready, index-1, index):
                with self.subTest(op=op, start=start):
                    trace = lines.copy()
                    prefix, tail = trace[index].split(b", ", 1)
                    trace[index] = b"2 <... "+op+b" resumed>, "+tail
                    trace.insert(start, b"2 "+prefix[2:]+b" <unfinished ...>\n")
                    trace.insert(1, b"1 clone(child_stack=NULL, flags=CLONE_THREAD) = 2\n")
                    trace.insert(-1, b"2 +++ exited with 130 +++\n")
                    self.assertEqual(self.grade(candidate=b"".join(trace)) == "ready", start == index)

    def test_unrelated_runtime_interleaving(self):
        lines = self.files["candidate"].splitlines(keepends=True)
        index = next(i for i, line in enumerate(lines) if b'"Ready > "' in line)
        fd = sorted(RUNTIME).index("/sys/fs/cgroup/cpu.max") + 3
        lines.insert(index, f"2 pread64({fd}</sys/fs/cgroup/cpu.max> <unfinished ...>\n".encode())
        lines.insert(index+4, b'2 <... pread64 resumed>, "x", 1, 0) = 1\n')
        lines.insert(1, b"1 clone(child_stack=NULL, flags=CLONE_THREAD) = 2\n")
        lines.insert(-1, b"2 +++ exited with 130 +++\n")
        self.assertEqual(self.grade(candidate=b"".join(lines)), "ready")

    def test_receipt_replay(self):
        for challenge, args in [(b"b"*32, self.args),
                                (b"a"*32, invocation("parent", "api", "text")),
                                (b"a"*32, invocation("independent", "app", "text"))]:
            self.assertEqual(self.grade(restored=receipt(challenge, args)), "blocked")
        self.assertEqual(self.grade(restored=b"Enter restored\n"), "blocked")
