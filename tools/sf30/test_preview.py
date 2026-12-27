"""Synthetic comparator tests only. No SF-30 journey is graded here."""
from dataclasses import replace
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from unittest import TestCase

from .preview import SHARED, Streams, _summary, matches, reference


def streams(plan):
    compact = json.dumps(plan, separators=(",", ":")).encode() + b"\n"
    machine = Streams(5 if plan["outcome"] == "needs_decision" else 0, compact, b"")
    plain = replace(machine, stdout=_summary(plan) + json.dumps(plan, sort_keys=True).encode() + b"\n")
    return plain, machine


class PreviewTests(TestCase):
    def test_vectors(self):
        reviewed = json.loads((SHARED / "review-plan.json").read_bytes())
        self.assertEqual(reference("parent", "pnpm"), reviewed)
        for choice in (None, "pnpm"):
            parent = reference("parent", choice)
            sibling = reference("independent", choice)
            self.assertNotEqual(parent["planDigest"], sibling["planDigest"])
            self.assertEqual(dict(parent, layout=sibling["layout"], planDigest=sibling["planDigest"]), sibling)
            for plan in (parent, sibling):
                self.assertTrue(matches(plan["layout"], choice, *streams(plan)))
                self.assertFalse(matches(plan["layout"], choice, Streams(2, b"", b"usage"), streams(plan)[1]))
        unresolved = reference("parent", None)
        self.assertEqual(unresolved["inputsDigest"],
                         "b323d14d86de02bfe8e974b630741b54b3cb1974b03ce494711621ca8ad77b86")
        self.assertEqual(unresolved["decisions"][0], reviewed["decisions"][0])
        self.assertIsNone(unresolved["decisions"][1]["effective"])

    def test_wrong_vector_even_when_streams_agree(self):
        plan = reference("parent", None)
        self.assertFalse(matches("independent", None, *streams(plan)))
        self.assertFalse(matches("parent", "pnpm", *streams(plan)))
        plan["repositories"].reverse()
        self.assertFalse(matches("parent", None, *streams(plan)))
        for layout, choice in (("other", None), ("parent", "npm")):
            with self.assertRaises(ValueError):
                reference(layout, choice)

    def test_bad_envelopes(self):
        plain, machine = streams(reference("parent", None))
        for channel in (plain, machine):
            data = channel.stdout
            for bad in (data[:-1], data + b"\n", data + data, b"\xff\n", b" " * 65536 + data,
                        data.replace(b'"demo"', b'"other"'),
                        data.replace(b'{', b'{"workspace":"demo",', 1)):
                changed = replace(channel, stdout=bad)
                pair = (changed, machine) if channel is plain else (plain, changed)
                self.assertFalse(matches("parent", None, *pair))
        self.assertFalse(matches("parent", None, replace(plain, status=0), machine))
        self.assertFalse(matches("parent", None, plain, replace(machine, stderr=b"unexpected")))
        misleading = replace(plain, stdout=plain.stdout.replace(b"unset (conflict)", b"npm (observed)"))
        self.assertFalse(matches("parent", None, misleading, machine))

    def test_public_streams(self):
        from .preview import public_reference, matches_public
        for layout in ("parent", "independent"):
            plan = public_reference(layout)
            self.assertEqual(plan["inputsDigest"],
                             "91c1616b77ed0069c2d3be880143d7b83d7fe33f2203e6de148bb9c581a103ea")
            self.assertEqual(plan["readiness"], {"deployment": "unknown", "local": "unknown"})
            plain, machine = canonical_streams(plan)
            self.assertTrue(matches_public(layout, plain, machine))
            self.assertFalse(matches(layout, None, plain, machine))
            for choice in (None, "pnpm"):
                self.assertFalse(matches_public(layout, *canonical_streams(reference(layout, choice))))
            self.assertFalse(matches_public(layout, *streams(plan)))
            self.assertFalse(matches_public(layout, replace(plain, status=True), machine))
            self.assertFalse(matches_public(layout, plain, replace(machine, stderr=b"x")))
            self.assertFalse(matches_public(layout, plain, replace(machine, stdout=machine.stdout+b"\n")))
            self.assertFalse(matches_public(layout, replace(plain, stdout=machine.stdout), machine))


def canonical_streams(plan):
    wire = json.dumps(plan, sort_keys=True, separators=(",", ":")).encode() + b"\n"
    plain = Streams(5, _summary(plan)+wire, b"")
    return plain, replace(plain, stdout=wire)


class PublicTraceTests(TestCase):
    def setUp(self):
        from .observer import DIRECTORY
        from .streams import invocation
        from .test_observer import TRACE

        self.fixture = json.loads((SHARED / "workspace.json").read_bytes())["files"]
        self.args = invocation("parent", "app", "text")
        argv = json.dumps(["/tmp/forge", *self.args])
        header = f'1 execve("/tmp/forge", {argv}, 0x1 /* 0 vars */) = 0\n'
        body = TRACE.partition("\n")[2].replace("exit_group(0)", "exit_group(5)")
        body = body.replace("exited with 0", "exited with 5")
        body = "".join(row for row in body.splitlines(True) if " read(" not in row)
        events = [
            f'openat(AT_FDCWD</tmp/demo>, "/", {DIRECTORY}) = 7</>',
            f'openat(7</>, "tmp", {DIRECTORY}) = 8</tmp>',
            f'openat(8</tmp>, "demo", {DIRECTORY}) = 9</tmp/demo>',
            'ioctl(1</tmp/out>, TCGETS, 0x12) = -1 ENOTTY (Not a tty)',
        ]
        for fd in ("9</tmp/demo>", "3</tmp/demo/api>", "4</tmp/demo/app>"):
            events.append(f'openat({fd}, ".tforge", {DIRECTORY})     = -1 ENOENT (No such file or directory)')
        for fd, name in enumerate(("web", "tools", "go.mod", "tools/go.mod", "mise.toml"), 10):
            target = f"{fd}</tmp/demo/app/{name}>"
            events.append(f'openat(4</tmp/demo/app>, "{name}", O_RDONLY) = {target}')
            if fd < 12:
                events.append(f'getdents64({target}, 0x1, 16) = 1')
        for name in ("package-lock.json", "pnpm-lock.yaml"):
            size = len(self.fixture["app/web/" + name])
            events.append(f'newfstatat(10</tmp/demo/app/web>, "{name}", '
                          f'{{st_mode=S_IFREG|0400, st_size={size}, ...}}, AT_SYMLINK_NOFOLLOW)    = 0')
        for fd, name in ((5, "app/web/package.json"), (6, "api/Api.csproj"), (12, "app/go.mod"),
                         (13, "app/tools/go.mod"), (14, "app/mise.toml")):
            target = f"{fd}</tmp/demo/{name}>"
            data = self.fixture[name]
            events.append(f'read({target}, {json.dumps(data)}, 512) = {len(data)}')
            events.append(f'close({target}) = 0')
        self.trace = header + body.replace("1 exit_group", "".join("1 "+e+"\n" for e in events)+"1 exit_group")

    def grade(self, trace, output=b"{}", args=None):
        from .observer import PreviewCoverage, trace_events
        return trace_events(trace, preview=args or self.args,
                            coverage=PreviewCoverage(self.fixture, output))

    def test_provenance_and_absence(self):
        from .observer import trace_events
        self.assertEqual(self.grade(self.trace), (True, False))
        self.assertFalse(trace_events(self.trace)[0])
        for old, new in (("demo/app=", "demo/api="), ("exit_group(5)", "exit_group(0)"),
                         ("0 vars", "1 vars"), ("ENOENT", "EACCES")):
            complete, violation = self.grade(self.trace.replace(old, new))
            self.assertFalse(complete and not violation)
        for marker in ("ENOENT", "mise.toml", "tools/go.mod"):
            partial = "".join(l for l in self.trace.splitlines(True) if marker not in l)
            self.assertFalse(self.grade(partial)[0])

    def test_forbidden_operations(self):
        for event in ('getdents64(9</tmp/demo>, 0, 0) = 0',
                      'read(0</dev/null<char 1:3>>, "", 1) = 0',
                      'openat(9</tmp/demo>, "private", O_RDONLY) = -1 EACCES',
                      'openat(9</tmp/demo>, ".tforge", O_WRONLY) = -1 ENOENT',
                      'write(4</tmp/demo/app>, "x", 1) = -1 EBADF'):
            trace = self.trace.replace("1 exit_group", "1 "+event+"\n1 exit_group")
            self.assertTrue(self.grade(trace)[1], event)

    def test_only_fixture_metadata(self):
        def probe(path, mode="S_IFREG|0400", size=36, flags="AT_SYMLINK_NOFOLLOW"):
            call = (f'1 newfstatat(4</tmp/demo/app>, "{path}", '
                    f'{{st_mode={mode}, st_size={size}, ...}}, {flags}) = 0\n')
            return self.grade(self.trace.replace("1 exit_group", call + "1 exit_group"))[1]
        self.assertFalse(probe("go.mod"))
        self.assertFalse(probe("tools", "S_IFDIR|0700", 60))
        self.assertTrue(probe("unknown"))
        self.assertTrue(probe("go.mod", flags="0"))
        self.assertTrue(probe("go.mod", size=37))
        self.assertTrue(probe("go.mod", mode="S_IFREG|0600"))
        self.assertTrue(probe("tools", "S_IFLNK|0700", 60))

    def test_both_locks_required(self):
        for marker in ("package-lock.json", "pnpm-lock.yaml"):
            partial = "".join(row for row in self.trace.splitlines(True) if marker not in row)
            self.assertFalse(self.grade(partial)[0])
            self.assertFalse(self.grade(self.trace.replace(marker, "other"))[0])
        for bad in ("AT_EMPTY_PATH", "AT_SYMLINK_FOLLOW"):
            self.assertFalse(self.grade(self.trace.replace("AT_SYMLINK_NOFOLLOW", bad))[0])
        denied = self.trace.replace("AT_SYMLINK_NOFOLLOW)    = 0", "AT_SYMLINK_NOFOLLOW) = -1 EACCES")
        self.assertTrue(self.grade(denied)[1])

    def test_terminal_mode(self):
        from .streams import invocation
        partial = "".join(row for row in self.trace.splitlines(True) if "TCGETS" not in row)
        self.assertFalse(self.grade(partial)[0])
        self.assertEqual(self.grade(self.trace.replace(") = -1 ENOTTY", ")    = -1 ENOTTY")), (True, False))
        self.assertTrue(self.grade(self.trace.replace("ENOTTY", "EIO"))[1])
        args = invocation("parent", "app", "json")
        self.assertEqual(self.grade(partial.replace('"text"', '"json"'), args=args), (True, False))
        self.assertTrue(self.grade(self.trace.replace('"text"', '"json"'), args=args)[1])

    def test_read_ranges(self):
        fd = "12</tmp/demo/app/go.mod>"
        data = self.fixture["app/go.mod"]
        original = f'read({fd}, {json.dumps(data)}, 512) = {len(data)}'
        first = f'read({fd}, "m", 1) = 1'
        tail = f'{json.dumps(data[1:])}, 512'
        rest = f'read({fd}, {tail}) = {len(data)-1}'
        positional = f'pread64({fd}, {tail}, 1) = {len(data)-1}'
        for last in (rest, positional):
            self.assertEqual(self.grade(self.trace.replace(original, first+"\n1 "+last)), (True, False))
        reopen = f'close({fd}) = 0\n1 openat(4</tmp/demo/app>, "go.mod", O_RDONLY) = {fd}'
        for last in (f'read({fd}, "", 512) = 0', positional.replace(", 1)", ", 0)"),
                     positional.replace(", 1)", ", 2)"), reopen+"\n1 "+rest, first):
            self.assertFalse(self.grade(self.trace.replace(original, first+"\n1 "+last))[0])
        self.assertEqual(self.grade(self.trace.replace(original, original+"\n1 "+reopen+"\n1 "+original)),
                         (True, False))

    def test_stdout_accounting(self):
        original = 'write(1</tmp/out>, "{}", 2) = 2'
        first = 'write(1</tmp/out>, "{", 1) = 1'
        second = 'write(1</tmp/out>, "}", 1) = 1'
        self.assertEqual(self.grade(self.trace.replace(original, first+"\n1 "+second)), (True, False))
        for bad in (first, second, original[:-1]+"1", first+"\n1 "+first):
            self.assertFalse(self.grade(self.trace.replace(original, bad))[0])
        self.assertFalse(self.grade(self.trace, b"{}\n")[0])

    def test_environment(self):
        from .streams import valid_environment, TRACER
        env = b"Linux 6.8.0-100-generic #100-Ubuntu SMP aarch64\ntmpfs\n"+TRACER+b"  /usr/bin/strace\n"
        self.assertTrue(valid_environment(env))
        for bad in (b"", env.splitlines()[0], env+b"extra\n", env.replace(b"Linux", b"Other"),
                    env.replace(b"aarch64", b"x86_64"), env.replace(b"tmpfs", b"ext4"),
                    env.replace(TRACER, b"0"*64), env.replace(b"6.8.0", b"unknown")):
            self.assertFalse(valid_environment(bad))

    def test_preflight(self):
        from . import streams
        with TemporaryDirectory() as tmp, patch.object(streams, "capture_trial") as capture:
            binary = Path(tmp)/"private-binary"
            binary.write_bytes(b"wrong")
            store = Path(tmp)/"private-store"
            with self.assertRaisesRegex(SystemExit, "^SF-30B preflight failed") as error:
                streams.main(binary, store)
            self.assertNotIn(tmp, str(error.exception))
            self.assertFalse(store.exists())
            store.mkdir()
            with patch.object(streams, "BINARY", streams.digest(binary.read_bytes())):
                with self.assertRaisesRegex(SystemExit, "^SF-30B preflight failed"):
                    streams.main(binary, store)
            capture.assert_not_called()

    def test_wrong_metadata_and_duplicate_probe(self):
        for old, new in (("S_IFREG|0400", "S_IFREG|0600"), ("st_size=3,", "st_size=4,")):
            self.assertFalse(self.grade(self.trace.replace(old, new))[0])
        probe = next(row for row in self.trace.splitlines(True) if "TCGETS" in row)
        self.assertFalse(self.grade(self.trace.replace(probe, probe*2))[0])

    def test_independent_read_positions(self):
        fd = "12</tmp/demo/app/go.mod>"
        data = self.fixture["app/go.mod"]
        original = f'read({fd}, {json.dumps(data)}, 512) = {len(data)}'
        start = f'pread64({fd}, "m", 1, 0) = 1'
        tail = f'{json.dumps(data[1:])}, 512'
        mixed = start + f'\n1 read({fd}, {tail}) = {len(data)-1}'
        self.assertFalse(self.grade(self.trace.replace(original, mixed))[0])
        other = "15</tmp/demo/app/go.mod>"
        second = (f'openat(4</tmp/demo/app>, "go.mod", O_RDONLY) = {other}\n1 '
                  f'pread64({other}, {tail}, 1) = {len(data)-1}\n1 close({other}) = 0')
        self.assertFalse(self.grade(self.trace.replace(original, start+"\n1 "+second))[0])

    def test_visible_output_boundary(self):
        original = 'write(1</tmp/out>, "{}", 2) = 2'
        for size in (255, 256, 257):
            prefix = "x"*min(size, 256)
            for suffix in ("", "..."):
                write = f'write(1</tmp/out>, "{prefix}"{suffix}, {size}) = {size}'
                actual = self.grade(self.trace.replace(original, write), b"x"*size)
                self.assertEqual(actual, ((size > 256) == bool(suffix), False))

    def test_resealed_environment(self):
        from .rehearse import PHASES, phase_hashes
        from .streams import BINARY, TRACER, observe
        from .test_observer import CONTROL, TRACE, grade
        self.assertEqual(grade(TRACE), "ready")
        files = dict.fromkeys(PHASES, b"snapshot")
        files.update(binding=("a"*32+f" parent /tmp/demo {BINARY}\n").encode(), cwd=b"/tmp/demo\n",
                     before=CONTROL.encode(), after=CONTROL.replace("0x1", "0x2").encode(),
                     candidate=self.trace.encode(), status=b"5\n", closing=b"0\n", err=b"", out=b"{}")
        env = b"Linux 6.8.0-100-generic #100-Ubuntu SMP aarch64\ntmpfs\n"+TRACER+b"  /usr/bin/strace\n"
        for raw, want in ((env, "ready"), (b"", "blocked"), (env[:-1], "blocked")):
            files["environment"] = raw
            files["seal"] = phase_hashes(files)
            self.assertEqual(observe(files, "parent", self.args).verdict(), want)

    def pipe_trial(self, variant="pipe-yes", *, trace=None, receipt=None, output=None, omit=None, **changes):
        from .rehearse import PHASES, phase_hashes
        from .streams import PIPE_BINARY, TRACER, observe, pipe_receipt, public_bytes
        from .test_observer import CONTROL
        files = dict.fromkeys(PHASES, b"snapshot")
        if output is None:
            output = public_bytes("parent")[0]
        visible = json.dumps(output[:256].decode()) + "..."
        write = f'write(1</tmp/out>, {visible}, {len(output)}) = {len(output)}'
        if trace is None:
            trace = self.pipe_trace()
        trace = trace.replace('write(1</tmp/out>, "{}", 2) = 2', write)
        files.update(binding=("a"*32+f" parent /tmp/demo {PIPE_BINARY}\n").encode(), cwd=b"/tmp/demo\n",
                     before=CONTROL.encode(), after=CONTROL.replace("0x1", "0x2").encode(),
                     environment=b"Linux 6.1.0 #1 SMP aarch64\ntmpfs\n"+TRACER+b"  /usr/bin/strace\n",
                     candidate=trace.encode(), status=b"5\n", closing=b"0\n", err=b"", out=output)
        files["identity"] = b"pipe:[42]\n"
        files.update(changes)
        files["pipe"] = pipe_receipt(files, variant) if receipt is None else receipt
        files["seal"] = phase_hashes(files, ("identity", "pipe"))
        if omit:
            del files[omit]
        return observe(files, "parent", self.args, pipe=variant).verdict()

    def pipe_trace(self):
        return self.trace.replace("1 clone", "1 fcntl(0<pipe:[42]>, F_GETFD) = 0\n"
                                  "1 fcntl(0<pipe:[42]>, F_GETFL) = 0 (flags O_RDONLY)\n1 clone")

    def test_real_pipe_probes(self):
        for mode in ("pipe-empty", "pipe-yes"):
            self.assertEqual(self.pipe_trial(mode), "ready")
        self.assertEqual(self.pipe_trial(trace=self.trace), "blocked")
        for changed in ("pipe:[43]", "/dev/null"):
            self.assertEqual(self.pipe_trial(trace=self.pipe_trace().replace("pipe:[42]", changed, 1)), "failed")

    def test_pipe_never_read_or_written(self):
        for call in ('read(0<pipe:[42]>, "yes", 3) = 3', 'read(0<pipe:[42]>, "", 1) = 0',
                     'write(0<pipe:[42]>, "x", 1) = -1 EBADF',
                     'openat(AT_FDCWD</tmp/demo>, ".tforge/lock", O_WRONLY) = -1 EACCES'):
            trace = self.pipe_trace().replace("1 exit_group", "1 "+call+"\n1 exit_group")
            self.assertEqual(self.pipe_trial(trace=trace, receipt=b""), "failed")

    def test_pipe_receipt_and_state(self):
        from .streams import public_bytes
        self.assertEqual(self.pipe_trial(receipt=b""), "blocked")
        self.assertEqual(self.pipe_trial(status=b"0\n"), "blocked")
        self.assertEqual(self.pipe_trial(**{"post.state": b"lock"}), "failed")
        altered = public_bytes("parent")[0].replace(b"unknown", b"changed")
        self.assertEqual(self.pipe_trial(output=altered), "blocked")

    def test_missing_evidence_keeps_failure_precedence(self):
        denied = '1 openat(AT_FDCWD</tmp/demo>, ".tforge/lock", O_WRONLY) = -1 EACCES\n'
        read = '1 read(0<pipe:[42]>, "y", 1) = 1\n'
        for member in ("pipe", "identity", "after", "before", "out", "seal", "binding"):
            self.assertEqual(self.pipe_trial(omit=member), "blocked")
            self.assertEqual(self.pipe_trial(omit=member, **{"post.state": b"lock"}), "failed")
            for event in (denied, read):
                trace = self.pipe_trace().replace("1 exit_group", event+"1 exit_group")
                self.assertEqual(self.pipe_trial(omit=member, trace=trace), "failed")
        self.assertEqual(self.pipe_trial(after=b"\xff"), "blocked")
        self.assertEqual(self.pipe_trial(after=b"\xff", trace=trace), "failed")

    def test_independent_pipe_identity(self):
        self.assertEqual(self.pipe_trial(identity=b"pipe:[43]\n"), "blocked")
        self.assertEqual(self.pipe_trial(identity=b"pipe:[42]"), "blocked")
        changed = self.pipe_trace().replace("pipe:[42]", "pipe:[43]")
        self.assertEqual(self.pipe_trial(trace=changed), "blocked")
        self.assertEqual(self.pipe_trial(trace=changed, identity=b"pipe:[43]\n"), "ready")

    def test_pipe_startup_intervals(self):
        # Use the existing child for the second probe. Its completion must
        # precede the first checkout call, even across a thread switch.
        lines = self.trace.splitlines(True)
        fd = "1 fcntl(0<pipe:[42]>, F_GETFD) = 0\n"
        start = "2 fcntl(0<pipe:[42]>, F_GETFL <unfinished ...>\n"
        end = "2 <... fcntl resumed>) = 0 (flags O_RDONLY)\n"
        def grade(events):
            return self.pipe_trial(trace="".join(lines[:2]+events+lines[3:]))
        self.assertEqual(grade([fd, start, "1 --- SIGURG ---\n", end, lines[2]]), "ready")
        self.assertEqual(grade([start, fd, end, lines[2]]), "blocked")
        self.assertEqual(grade([fd, start, lines[2], end]), "blocked")
        late = self.trace.replace("1 exit_group", fd+start+end+"1 exit_group")
        self.assertEqual(self.pipe_trial(trace=late), "blocked")

    def test_interrupted_pipe_messages(self):
        from . import streams
        binary = Path(__file__)
        for marker, changed, expected in (
            (b"interrupted readiness\n", False, "blocked during readiness.*new directory"),
            (b"interrupted capture\n", False, "blocked during capture.*new directory"),
            (b"private text", False, "blocked during observation.*new directory"),
            (None, True, "failed during observation.*Investigate"),
        ):
            files = {"pre.state": b"absent", "post.state": b"lock" if changed else b"absent"}
            if marker:
                files["pipe"] = marker
            with TemporaryDirectory() as tmp, patch.object(streams, "capture_trial", return_value=files), \
                    patch.object(streams, "PIPE_BINARY", streams.digest(binary.read_bytes())):
                with self.assertRaisesRegex(SystemExit, "parent-app-pipe-empty "+expected) as error:
                    streams.main(binary, Path(tmp)/"store", pipes=True)
                self.assertNotIn("private text", str(error.exception))

    def test_pipe_replay_reference_and_manifest(self):
        from . import streams
        from io import StringIO
        from contextlib import redirect_stdout
        from unittest.mock import Mock
        binary = Path(__file__)
        with TemporaryDirectory() as tmp, patch.object(streams, "initial_state"), \
                patch.object(streams, "observe", return_value=Mock(verdict=lambda: "ready")), \
                patch.object(streams, "PIPE_BINARY", streams.digest(binary.read_bytes())):
            store, ref = Path(tmp)/"store", Path(tmp)/"reference"
            def trial(name):
                return dict(binding=name.encode(), seal=name.encode(), environment=b"env",
                            status=b"5", out=b"text", err=b"")
            def capture(layout, payload, archive, pin, args):
                archive.write_bytes(archive.stem.encode())
                return trial(archive.stem)
            with patch.object(streams, "capture_trial", capture), redirect_stdout(StringIO()) as output:
                streams.main(binary, store, pipes=True)
            summary = output.getvalue()
            ref.write_text(summary)
            def replay():
                with patch.object(streams, "unpack_trial", lambda raw: trial(raw.decode())), \
                        patch.object(streams, "capture_trial", side_effect=AssertionError), redirect_stdout(StringIO()):
                    streams.main(None, store, pipes=True, reference=ref)
            replay()
            local = store/"parent-app-pipe-empty.json"
            original = local.read_bytes()
            local.write_bytes(original+b" ")
            with self.assertRaisesRegex(SystemExit, "blocked during manifest.*protected summary"):
                replay()
            local.write_bytes(original)
            # Regenerate a self-consistent local manifest for a different trial.
            archive = local.with_suffix(".tar")
            archive.write_bytes(b"foreign")
            altered = json.loads(original)
            altered[-1] = streams.digest(b"foreign")
            local.write_bytes(json.dumps(altered, separators=(",", ":")).encode())
            with self.assertRaisesRegex(SystemExit, "blocked during manifest.*protected summary"):
                replay()
            for invalid in ("{}", summary.replace("{", '{"extra":1,', 1),
                            summary.replace("{", '{"unresolvedPipeCalibration":{},', 1)):
                ref.write_text(invalid)
                with self.assertRaisesRegex(SystemExit, "replay blocked"):
                    replay()

    def test_pipe_pollability_probe_cannot_start_early(self):
        lines = self.trace.splitlines(True)
        fd = "1 fcntl(0<pipe:[42]>, F_GETFD) = 0\n"
        flags = "1 fcntl(0<pipe:[42]>, F_GETFL) = 0 (flags O_RDONLY)\n"
        poll = "1 epoll_create1(0) = 15<anon_inode:[eventpoll]>\n"
        start = "2 epoll_ctl(15<anon_inode:[eventpoll]>, EPOLL_CTL_ADD, 3</tmp/demo/api>, {} <unfinished ...>\n"
        end = "2 <... epoll_ctl resumed>) = -1 EPERM (Operation not permitted)\n"
        for events, expected in (([flags, lines[2], start], "ready"), ([start, flags, lines[2]], "blocked")):
            trace = "".join(lines[:2]+[fd, poll]+events+[end]+lines[3:])
            self.assertEqual(self.pipe_trial(trace=trace), expected)

    def test_post_capture_opening_mismatch(self):
        from . import streams
        from .rehearse import verify_opening
        binary = Path(__file__)
        def capture(layout, payload, archive, pin, args):
            verify_opening(files, "a"*32, layout, b"original", pin)
            self.fail("mismatched archive passed opening verification")
        denied = b'1 openat(AT_FDCWD</tmp/demo>, ".tforge/lock", O_WRONLY) = -1 EACCES\n'
        for files, verdict in (
            ({"binding": b"foreign", "before": b"original"}, "blocked"),
            ({"binding": b"foreign", "pre.state": b"empty", "post.state": b"lock"}, "failed"),
            ({"binding": ("a"*32+f" parent /tmp/demo {streams.digest(binary.read_bytes())}\n").encode(),
              "candidate": self.pipe_trace().encode().replace(b"1 exit_group", denied+b"1 exit_group")}, "failed"),
        ):
            with TemporaryDirectory() as tmp, patch.object(streams, "capture_trial", capture), \
                    patch.object(streams, "PIPE_BINARY", streams.digest(binary.read_bytes())):
                with self.assertRaisesRegex(SystemExit, verdict+" during opening verification"):
                    streams.main(binary, Path(tmp)/"store", pipes=True)
