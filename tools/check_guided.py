"""Exercise a trusted local Forge executable on disposable Unix terminals."""
import fcntl
import json
import os
from pathlib import Path
import pty
import select
import signal
import struct
import subprocess
import sys
import tempfile
import termios
import time

FIXTURE = Path(__file__).resolve().parents[1] / "docs/bootstrap/m15-shared/workspace.json"


def snapshot(root):
    return {p.relative_to(root): (p.stat().st_mode, p.read_bytes() if p.is_file() else None)
            for p in root.rglob("*")}


def session(command, root, steps, status):
    master, slave = pty.openpty()
    try:
        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 24, 80, 0, 0))
        original = termios.tcgetattr(slave)
        with subprocess.Popen(command, cwd=root, stdin=slave, stdout=slave, stderr=subprocess.PIPE,
                              env={}) as child:
            raw = bytearray()
            deadline = time.monotonic() + 12

            def drain():
                if time.monotonic() > deadline:
                    raise AssertionError("terminal deadline")
                if select.select([master], [], [], 0.02)[0]:
                    raw.extend(os.read(master, 16384))
                    return True
                return False

            try:
                offset = 0
                for prompt, action in steps:
                    while (prompt not in raw[offset:] or
                           (prompt != b"Waiting for inspection" and b"Ready > " not in raw[offset:])):
                        if not drain() and child.poll() is not None:
                            raise AssertionError(f"missing prompt {prompt!r}")
                    offset = len(raw)
                    if action == "signal":
                        child.send_signal(signal.SIGINT)
                    elif action == "down":
                        os.write(master, b"\x1b")
                        time.sleep(0.09)
                        os.write(master, b"[B")
                    elif action == "held":
                        time.sleep(0.62)
                        os.write(master, b"2")
                    elif action == "resize":
                        fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 48, 0, 0))
                    else:
                        os.write(master, action)
                while child.poll() is None or drain():
                    drain()
                assert child.returncode == status, (child.returncode, status)
                assert child.stderr.read() == {0: b"", 5: b"", 130: b"cancelled\n",
                                               3: b"unsafe_or_unreadable\n"}[status]
                assert termios.tcgetattr(slave) == original
                assert b"DO_NOT_" not in raw and b"request write" not in raw
                return bytes(raw).replace(b"\r\n", b"\n")
            finally:
                if child.poll() is None:
                    child.kill()
    finally:
        os.close(master)
        os.close(slave)


def stalled(binary, root, action, diagnostics=None):
    # A scope larger than the PTY queue. These missing paths must never be inspected.
    command = [binary, "init", "--workspace", "dest", "--name", "demo"]
    for i in range(250):
        command.extend(["--repo", f"demo/r{i}=" + "x"*180 + str(i)])
    master, slave = pty.openpty()
    try:
        original = termios.tcgetattr(slave)
        source = os.open(os.ttyname(slave), os.O_RDONLY | os.O_NOCTTY)
        flags = fcntl.fcntl(slave, fcntl.F_GETFL)
        with subprocess.Popen(command, cwd=root, stdin=source, stdout=slave,
                              stderr=slave if diagnostics is None else diagnostics, env={}) as child:
            try:
                assert select.select([master], [], [], 5)[0]
                time.sleep(0.1)
                assert termios.tcgetattr(slave) != original
                if action == "signal":
                    child.terminate()
                else:
                    os.write(master, action)
                if action == b"2":
                    raw = bytearray()
                    deadline = time.monotonic() + 5
                    while b"Ready > " not in raw:
                        assert time.monotonic() < deadline and select.select([master], [], [], 1)[0]
                        raw.extend(os.read(master, 16384))
                    time.sleep(0.2)
                    while select.select([master], [], [], 0.02)[0]:
                        raw.extend(os.read(master, 16384))
                    assert b"Waiting for inspection" not in raw and child.poll() is None
                    os.write(master, b"\r")
                # No output drain is allowed before cancellation and restoration.
                assert child.wait(timeout=2) == 130
                assert termios.tcgetattr(slave) == original
                assert os.get_blocking(source)
                assert not (fcntl.fcntl(slave, fcntl.F_GETFL) ^ flags) & os.O_NONBLOCK
            finally:
                if child.poll() is None:
                    child.kill()
    finally:
        os.close(master)
        os.close(slave)
        os.close(source)


def check(binary, root):
    for name, data in json.loads(FIXTURE.read_bytes())["files"].items():
        path = root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(data)
    (root / "dest").mkdir()
    before = snapshot(root)
    for action in (b"2", b"\x03", "signal"):
        stalled(binary, root, action)
    # A redirected diagnostic must not delay exit after terminal restoration.
    reader, writer = os.pipe()
    try:
        os.set_blocking(writer, False)
        try:
            while True:
                os.write(writer, b"x"*4096)
        except BlockingIOError:
            pass
        try:
            while True:
                os.write(writer, b"x")
        except BlockingIOError:
            pass
        os.set_blocking(writer, True)
        for action in (b"\x03", "signal"):
            stalled(binary, root, action, writer)
            assert os.get_blocking(writer)
    finally:
        os.close(reader)
        os.close(writer)
    scope = b"Yes, inspect"
    choice = b"Decide later"
    diff = b"A   Finish preview"
    for dest in (".", "dest"):
        cmd = [binary, "init", "--workspace", dest, "--name", "demo",
               "--repo", "demo/app=app", "--repo", "demo/api=api"]
        machine = subprocess.run(cmd+["--format", "json"], cwd=root, input=b"yes\n",
                                 capture_output=True, timeout=10, env={})
        assert machine.returncode == 5 and not machine.stderr
        assert session(cmd+["--format", "json"], root, [], 5) == machine.stdout
        redirected = subprocess.run(cmd, cwd=root, input=b"yes\n", capture_output=True,
                                    timeout=10, env={})
        assert redirected.returncode == 5 and not redirected.stderr
        assert redirected.stdout.endswith(machine.stdout)
        for action in (b"\r", b"\x1b", b"\x03", "signal"):
            raw = session(cmd[:-1]+["demo/api=missing"], root, [(scope, action)], 130)
            assert b"Waiting for inspection" not in raw
        assert b"Waiting for inspection" not in session(cmd, root, [(scope, b"22")], 3)
        session(cmd, root, [(scope, b"2"), (b"Waiting for inspection", b"\x03")], 130)
        session(cmd, root, [(scope, "down"), (b"> 2. Yes", b"\r"), (choice, b"\x03")], 130)
        for repeat in (b"2", "held"):
            steps = [(scope, b"2"), (choice, repeat), (b"confirm option 2", b"\r"),
                     (b"D Diff", b"\x1b")]
            raw = session(cmd, root, steps, 130)
            assert raw.index(b"confirm option 2") < raw.index(b"Refreshing review")
        session(cmd, root, [(scope, b"\t"), (b"> 2. Yes", b"\r"), (choice, b"\r"),
                            (b"Repeated Enter", b"\x03")], 130)
        deferred = session(cmd, root, [(scope, b"2"), (choice, b"3")], 5)
        assert deferred.endswith(redirected.stdout)
        inspect = [(scope, b"\t"), (b"> 2. Yes", b"\r")]
        review = inspect + [(choice, b"2"), (b"D Diff", b"d")]
        cancelled = session(cmd, root, review+[(diff, b"\x1b")], 130)
        assert b".tforge/workspace.yaml" in cancelled.split(b"Local diff")[-1]
        session(cmd, root, review+[(diff, b"a"), (b"Finish preview?", b"\r")], 130)
        for selection, manager in [(b"1", "npm"), (b"2", "pnpm")]:
            steps = inspect + [(choice, selection), (b"D Diff", b"D"),
                               (diff, b"A"), (b"Finish preview?", b"2")]
            raw = session(cmd, root, steps, 0)
            plan = json.loads(raw.splitlines()[-1])
            assert plan["layout"] == ("parent" if dest == "." else "independent")
            assert plan["decisions"][1]["effective"] == manager and len(plan["changes"]) == 3
            assert plan["readiness"] == {"local": "unknown", "deployment": "unknown"}
        session(cmd, root, [(scope, "resize"), (b"Enter a number", b"\x1b")], 130)
        assert snapshot(root) == before
    print("Both guided layouts passed. Terminal settings and workspace snapshots unchanged.")


if __name__ == "__main__":
    if len(sys.argv) != 2 or not __debug__:
        sys.exit("Use Python with assertions enabled and supply the trusted Forge binary.")
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(sys.argv[1]).resolve(strict=True), Path(tmp))
