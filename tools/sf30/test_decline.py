"""Synthetic refusal grading challenges. No external processes or fixture execution."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from .decline import BINARY, Refusal, main, observe, receipt, scope
from .observer import RUNTIME, digest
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
                 err=b"cancelled\n", status=b"130\n", closing=b"0\n")
    files["restored"] = receipt(b"a"*32, args, files["candidate"])
    files["seal"] = phase_hashes(files, ("restored",))
    return files, args


class DeclineTests(TestCase):
    def setUp(self):
        self.files, self.args = evidence("parent", "app")

    def grade(self, **changes):
        files = dict(self.files, **changes)
        if "candidate" in changes and "restored" not in changes:
            files["restored"] = receipt(b"a"*32, self.args, files["candidate"])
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
            self.assertEqual(self.grade(restored=receipt(challenge, args, self.files["candidate"])), "blocked")
        self.assertEqual(self.grade(restored=b"Enter restored\n"), "blocked")

    def test_cancel_requires_full_review(self):
        from .decline import review_frames
        scope_only = self.files["out"]
        for raw in (scope_only, scope_only+b"Ready > "*3,
                    scope_only+b"Local diff\r\ncreate .tforge/workspace.yaml\r\nReady > ",
                    scope_only+b"Ready > "*4):
            with self.assertRaises(ValueError):
                review_frames(raw, "parent")
        self.assertNotEqual(receipt(b"a"*32, self.args, self.files["candidate"], "2 1 d Ctrl+C"), self.files["restored"])

    def test_after_diff_protocol(self):
        from .decline import WRITES
        from unittest.mock import patch
        protocol = Refusal("parent", cancel=True)
        writes = patch.dict(WRITES, {key: digest(key.encode()) for key in WRITES})
        writes.start()
        self.addCleanup(writes.stop)
        keys = []
        windows = 0
        for event in protocol.events.copy():
            if event == "inspection":
                self.assertTrue(protocol.inspecting)
                windows += 1
                self.assertTrue(protocol.consume(protocol.timeout))
                event = protocol.empty
            if event == "readable":
                event = ('ppoll([{fd=0</dev/pts/0<char 136:0>>, events=POLLIN}], 1, '
                         '{tv_sec=0, tv_nsec=30000000}, NULL, 0) = 1 '
                         '([{fd=0, revents=POLLIN}], left {tv_sec=0, tv_nsec=10})')
            if event.startswith("read("):
                keys.append(event.split('"')[1])
            self.assertTrue(protocol.consume(event))
        self.assertTrue(protocol.complete())
        self.assertFalse(protocol.inspecting)
        self.assertEqual(windows, 2)
        self.assertEqual(keys, ["2", "1", "d", r"\3"])

    def test_resealed_foreign_trace(self):
        # Different scheduling, still a valid trace with the same invocation.
        other = self.files["candidate"].replace(b"1 exit_group", b"1 --- SIGURG ---\n1 exit_group")
        self.assertEqual(self.grade(candidate=other), "ready")
        self.assertEqual(self.grade(candidate=other, restored=self.files["restored"]), "blocked")

    def test_interrupted_stage_is_bounded(self):
        from .decline import assess
        for marker, stage in [(b"interrupted diff\n", "diff"), (b"interrupted private\n", "evidence")]:
            for first in ("app", "api"):
                files, args = evidence("parent", first)
                message = f"parent-{first} blocked during {stage}.*retry in a new directory"
                with self.assertRaisesRegex(SystemExit, message):
                    assess(dict(files, status=b"125\n", restored=marker), "parent", args, False)

    def test_incomplete_screen_preserves_violations(self):
        files = dict(self.files, out=b"", candidate=b"")
        def verdict(**changes):
            return observe(dict(files, **changes), "parent", self.args, cancel=True).verdict()
        self.assertEqual(verdict(), "blocked")
        self.assertEqual(verdict(**{"post.state": b"lock"}), "failed")
        denied = b'1 openat(AT_FDCWD</tmp/demo>, ".tforge/lock", O_WRONLY) = -1 EACCES\n'
        self.assertEqual(verdict(candidate=denied), "failed")

    def test_interrupted_listener_requires_same_thread_timeout(self):
        protocol = Refusal("parent", cancel=True)
        protocol.events = ["inspection"]
        protocol.inspecting = True
        retry = protocol.timeout.replace("30000000", "29000000")
        self.assertFalse(protocol.consume(retry, "7"))
        self.assertTrue(protocol.consume(protocol.interrupted, "7"))
        self.assertFalse(protocol.consume(retry, "7"))
        self.assertTrue(protocol.consume("--- SIGURG ---", "7"))
        self.assertFalse(protocol.consume(protocol.empty, "7"))
        self.assertFalse(protocol.consume(retry, "8"))
        self.assertTrue(protocol.consume(retry, "7"))
        self.assertTrue(protocol.inspecting)
        self.assertTrue(protocol.consume(protocol.empty, "7"))

    def test_split_closing_poll(self):
        from .observer import DIRECTORY, ROOTS, PreviewCoverage, trace_events
        from unittest.mock import patch

        # Isolate timing from manifest byte coverage. Keep real descriptor
        # accounting, phase transitions and interval reconstruction.
        fixture = {"app/web/" + name: "" for name in ("package-lock.json", "pnpm-lock.yaml")}
        header = self.files["candidate"].decode().split("1 fcntl", 1)[0]
        header += "1 clone(child_stack=NULL, flags=CLONE_THREAD) = 2\n1 epoll_create1(0) = 5<anon_inode:[eventpoll]>\n"
        roots = [*ROOTS, "/tmp/demo"]
        handles = [f"{i}<{path}>" for i, path in enumerate(roots, 10)]
        opening = "".join(f'1 openat(AT_FDCWD</tmp/demo>, "{path}", {DIRECTORY}) = {fd}\n'
                          for path, fd in zip(roots, handles))
        scan = "".join(f'1 openat({fd}, ".tforge", {DIRECTORY}) = -1 ENOENT (No such file or directory)\n'
                       for fd in handles)
        scan += "".join(f"1 getdents64({fd}, 0, 16) = 1\n" for fd in handles[:2])
        for name in ("tools", "web"):
            fd = f"14</tmp/demo/app/{name}>"
            scan += (f'1 openat({handles[1]}, "{name}", {DIRECTORY}) = {fd}\n'
                     f'1 getdents64({fd}, 0, 16) = 1\n1 close({fd}) = 0\n')
        cancel = r'read(0<tty>, "\3", 32) = 1'
        tail = f"1 {cancel}\n" + "".join(f"1 close({fd}) = 0\n" for fd in handles)
        tail += "1 exit_group(130) = ?\n2 +++ exited with 130 +++\n1 +++ exited with 130 +++\n"

        def grade(probe, overlap):
            protocol = Refusal("parent", cancel=True)
            protocol.events = ["begin", "inspection", "begin", "inspection", cancel]
            start, end = protocol.empty.split(")", 1)
            poll = f"2 {start} <unfinished ...>\n"
            finish = f"2 <... ppoll resumed>){end}\n"
            trace = header
            for phase in (0, 1):
                trace += "1 begin\n" + (opening if phase == 0 else "") + scan
                trace += (poll + probe if phase == overlap else probe + poll) + finish
            with patch.object(PreviewCoverage, "inputs_complete", return_value=True):
                return trace_events(trace + tail, preview=self.args, fixture=fixture, refusal=protocol)

        for probe in ("1 fstat(10</tmp/demo/api>, {}) = 0\n",
                      "1 epoll_ctl(5<anon_inode:[eventpoll]>, EPOLL_CTL_ADD, 10</tmp/demo/api>, {})"
                      " = -1 EPERM (Operation not permitted)\n"):
            self.assertEqual(grade(probe, None), (True, False))
            for phase in (0, 1):
                self.assertEqual(grade(probe, phase), (False, False))

    def test_replay_requires_external_and_local_manifest(self):
        from .decline import replay
        from unittest.mock import patch
        with TemporaryDirectory() as directory, patch("tools.sf30.decline.unpack_trial"), \
                patch("tools.sf30.decline.assess", return_value=b"original"):
            store = Path(directory)
            records = {}
            for layout in WORK:
                for first in ("app", "api"):
                    key = f"{layout}-{first}"
                    (store / (key + ".tar")).write_bytes(b"archive")
                    manifest = store / (key + ".json")
                    manifest.write_bytes(b"original")
                    records[key] = digest(b"original")
            summary = {"guidedCancel": records}
            replay(store, summary, cancel=True)
            manifest.write_bytes(b"modified")
            with self.assertRaises(ValueError):
                replay(store, summary, cancel=True)
            manifest.write_bytes(b"original")
            records[key] = digest(b"unrelated")
            with self.assertRaises(ValueError):
                replay(store, summary, cancel=True)
