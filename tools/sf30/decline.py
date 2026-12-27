"""Implementer replay of SF-30-18 and SF-30-19 on the pinned guided terminal subject."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile

from .observer import Observation, controls, digest, trace_events
from .rehearse import (CASES, DOCS, FIXTURE, FLAGS, HERE, IMAGE, WORK, bound, capture_trial,
                       initial_state, pack, require, unpack_trial)
from .streams import invocation, valid_environment

SOURCE = "5c66f46f7626e2c753523dddf46c25bbdf62616c"
BINARY = "a5001e8692ffee37f2ab20eae1d112f01e7453d199c2155ca64c3463a5529be2"
TERMINAL = "d0e48d49de04b6a3a4b2d29e057b5b5d5c6b796d7031faf14d9040afc841fc0c"


# Exact reviewed synthetic screens after scope. Includes pending frames,
# CRLF, the complete proposed workspace file and the final ready marker.
SCREENS = (
    "e1b6549bca6c4900439c936e98d7edfd3f00733db8a65d1316474e8f2cc5f513",
    "cea6ee1d6b51682e80f9444f57c076e7ad95b6453b43468c1bc1e5d01d82eea2",
    "8a365167a44cc4bbbff58986c4af0b48a1eca7b9333244436243c04591e2df87",
)


# Expected normalized strace writes (256 visible bytes and exact count).
# Grade these independently even when the full PTY transcript is missing.
WRITES = {
    "waiting": "44cc5661a58aacb207bf6089fd264ddc2338860272a64d9f8e41455151650f20",
    "practices": "2dbdaedbe1d598501c180e576baa13ed89e74c01ec9681d1ee799fe2bca45824",
    "refresh": "e3cc83088c57431eddab35564ba646e653f96a715170ad5d9e0601254560da77",
    "review": "84f1f7e81e2b745c77d23564e7177e5603025eae16ce646c71d94f2f184043e3",
    "diff": "f4bc183835ab9177932e99888d2eabeb79f6741bb5e3f829c5188be040e768d6",
}


def review_frames(raw, layout):
    first = (scope(layout) + "Ready > ").replace("\n", "\r\n").encode()
    require(raw.startswith(first))
    pieces = raw[len(first):].split(b"Ready > ")
    require(len(pieces) == 4 and not pieces[-1])
    require(tuple(digest(p+b"Ready > ") for p in pieces[:-1]) == SCREENS)
    return [p.replace(b"\r\n", b"\n").decode("ascii") for p in pieces[:-1]]


def scope(layout):
    return (f"\n~/ Forge   demo\nScope\nDestination {WORK[layout]}\nLayout {layout}\n"
            "Selected roots\ndemo/api = /tmp/demo/api\ndemo/app = /tmp/demo/app\n"
            "Inspection requires consent.\nWriting needs separate approval.\n"
            "Inspect these roots?\n> 1. No, cancel\n  2. Yes, inspect\n"
            "Tab or arrows move focus\nNumber or Enter selects   ? Help\n")


class Refusal:
    """Exact stdio protocol of the pinned driver, image and 80-column fallback."""
    def __init__(self, layout, *, cancel=False):
        tty = "</dev/pts/0<char 136:0>>"
        err = "2</tmp/err>"
        inp, out = "0" + tty, "1" + tty
        normal = ("{c_iflag=ICRNL|IXON, c_oflag=NL0|CR0|TAB0|BS0|VT0|FF0|OPOST|ONLCR, "
                  "c_cflag=B38400|CS8|CREAD, c_lflag=ISIG|ICANON|ECHO|ECHOE|ECHOK|IEXTEN|ECHOCTL|ECHOKE, ...}")
        raw = ("{c_iflag=, c_oflag=NL0|CR0|TAB0|BS0|VT0|FF0|OPOST|ONLCR, "
               "c_cflag=B38400|CS8|CREAD, c_lflag=ECHOE|ECHOK|ECHOCTL|ECHOKE, ...}")
        size = f"ioctl({inp}, TIOCGWINSZ, {{ws_row=0, ws_col=0, ws_xpixel=0, ws_ypixel=0}}) = 0"
        flush = f"ioctl({inp}, TCFLSH, TCIFLUSH) = 0"
        stat = "{st_mode=S_IFCHR|0620, st_rdev=makedev(0x88, 0), ...}"
        poll = f"ppoll([{{fd={inp}, events=POLLIN}}], 1, {{tv_sec=0, tv_nsec="
        empty = poll + "0}, NULL, 0) = 0 (Timeout)"
        wait = poll + "30000000}, NULL, 0) = "
        self.interrupted = wait + "? ERESTARTNOHAND (To be restarted if no handler)"
        self.retry = re.compile(re.escape(poll) + r"(?:[1-9]|[12][0-9]|30)000000" +
                                re.escape("}, NULL, 0) = 0 (Timeout)"))
        self.listener = None
        self.signalled = False
        self.timeout = wait + "0 (Timeout)"
        self.readable = re.compile(re.escape(wait + "1 ([{fd=0, revents=POLLIN}], left {tv_sec=0, tv_nsec=")
                                   + r"\d{1,8}\}\)")
        frame = scope(layout)

        def flags(fd, nonblock=False):
            mode, bits = ("O_WRONLY", 1) if fd == err else ("O_RDWR", 2)
            if nonblock:
                mode += "|O_NONBLOCK"
                bits += 0x800
            return f"fcntl({fd}, F_GETFL) = {0x20000 + bits:#x} (flags {mode}|O_LARGEFILE)"

        self.inspecting = False
        self.empty = empty

        def write(text):
            visible = json.dumps(text[:256]) + ("..." if len(text) > 256 else "")
            return f"write({out}, {visible}, {len(text)}) = {len(text)}"

        def prompt(event, key):
            return [size, size, empty, event, empty, write("Ready > "),
                    "readable", f'read({inp}, "{key}", 32) = 1']

        journey = prompt(write(frame), "2" if cancel else r"\r")
        if cancel:
            journey.extend([size, empty, "waiting", "inspection"])
            journey.extend(prompt("practices", "1"))
            journey.extend([size, empty, "refresh", "inspection"])
            journey.extend(prompt("review", "d"))
            journey.extend(prompt("diff", r"\3"))

        self.events = [
            *(f"fcntl({fd}, F_GETFD) = 0" for fd in (inp, out, err)),
            flags(inp), flags(out), flags(err),
            *(f"ioctl({fd}, TCGETS, {normal}) = 0" for fd in (out, inp)),
            *(f"fstat({fd}, {stat}) = 0" for fd in (inp, out)),
            f"ioctl({inp}, TCGETS, {normal}) = 0", flags(inp), flags(inp),
            f"fcntl({inp}, F_SETFL, O_RDWR|O_NONBLOCK|O_LARGEFILE) = 0",
            flags(out, True), size, flush, f"ioctl({inp}, TCSETS, {raw}) = 0",
            *journey, f"ioctl({inp}, TCSETS, {normal}) = 0", flush,
            flags(inp, True), f"fcntl({inp}, F_SETFL, O_RDWR|O_LARGEFILE) = 0",
            flags(err), flags(err), f"fcntl({err}, F_SETFL, O_WRONLY|O_NONBLOCK|O_LARGEFILE) = 0",
            'write(2</tmp/err>, "cancelled\\n", 10) = 10',
            flags(err, True), f"fcntl({err}, F_SETFL, O_WRONLY|O_LARGEFILE) = 0",
        ]

    def consume(self, call, pid=None):
        if not self.events:
            return False
        call = re.sub(r"\) += ", ") = ", call, count=1)
        if self.events[0] in WRITES:
            if digest(call.encode()) != WRITES[self.events[0]]:
                return False
        elif self.events[0] == "inspection":
            # A Go preemption can shorten the pending listener timeout.
            # Neither interruption nor retry closes the inspection window.
            if self.listener is not None:
                if pid != self.listener:
                    return False
                if not self.signalled and call.startswith("--- SIGURG "):
                    self.signalled = True
                    return True
                if not self.signalled or not self.retry.fullmatch(call):
                    return False
                self.listener = None
                return True
            if pid and call == self.interrupted:
                self.listener, self.signalled = pid, False
                return True
            if call == self.timeout:
                return True
            if call != self.empty:
                return False
        elif self.events[0] == "readable":
            if call == self.timeout:
                return True
            if not self.readable.fullmatch(call):
                return False
        elif call != self.events[0]:
            return False
        self.events.pop(0)
        self.inspecting = self.events[:1] == ["inspection"]
        return True

    def complete(self):
        return not self.events


def receipt(challenge, args, trace, action="Enter"):
    # The driver receives the controller nonce separately from Forge's argv.
    payload = b"\0".join([challenge, *(arg.encode() for arg in args), digest(trace).encode()])
    return f"{action} restored {digest(payload)}\n".encode()


def observe(files, layout, args, *, cancel=False):
    before, after = (controls(files[key].decode()) for key in ("before", "after"))
    transcript = files.get("out", b"")
    visible = transcript == (scope(layout) + "Ready > ").replace("\n", "\r\n").encode()
    fixture = None
    if cancel:
        try:
            review_frames(transcript, layout)
            visible = True
        except ValueError:
            visible = False
        raw = (DOCS / "m15-shared/workspace.json").read_bytes()
        require(digest(raw) == FIXTURE)
        fixture = json.loads(raw)["files"]
    complete, unexpected = trace_events(files["candidate"].decode(), WORK[layout], preview=args,
                                        refusal=Refusal(layout, cancel=cancel), fixture=fixture)
    stable = all(files["pre."+key] and files["pre."+key] == files["post."+key]
                 for key in ("source", "destination", "state"))
    action = "2 1 d Ctrl+C" if cancel else "Enter"
    complete &= (visible and valid_environment(files["environment"])
                 and files.get("restored") == receipt(files["binding"].partition(b" ")[0], args, files["candidate"], action)
                 and bound(files, layout, BINARY, extra=("restored",))
                 and files["err"] == b"cancelled\n"
                 and files["status"] == b"130\n" and files["closing"] == b"0\n")
    return Observation(before, after, complete, unexpected, stable)


def assess(files, layout, args, cancel):
    """Grade before emitting a manifest. Never surface candidate diagnostic text."""
    result = observe(files, layout, args, cancel=cancel)
    if result.verdict() != "ready":
        stages = ("setup", "scope", "practices", "review", "diff", "exit", "drain", "restore", "receipt")
        stage = next((name for name in stages
                      if files.get("restored") == f"interrupted {name}\n".encode()), "evidence")
        first = "app" if args == invocation(layout, "app", "text") else "api"
        raise SystemExit(f"SF-30B {layout}-{first} {result.verdict()} during {stage}. "
                         "Retain the private store and retry in a new directory.")
    fixture = (DOCS / "m15-shared/workspace.json").read_bytes()
    require(digest(fixture) == FIXTURE and digest((DOCS / "sf-30/cases.json").read_bytes()) == CASES)
    initial_state(files, layout, fixture)
    adapter = digest(b"".join((HERE / f).read_bytes() for f in (
        "linux.sh", "observer.py", "rehearse.py", "streams.py", "decline.py", "terminal/main_linux.go")))
    manifest = [SOURCE, BINARY, TERMINAL, FIXTURE, CASES, adapter, IMAGE, FLAGS, 100, "tmpfs",
                args, "2 1 d Ctrl+C" if cancel else "Enter", digest(files["environment"]), digest(files["seal"])]
    return json.dumps(manifest, separators=(",", ":")).encode()


def replay(private, summary, *, cancel=False):
    """Compare every archive with a separately retained trusted controller summary."""
    records = summary["guidedCancel" if cancel else "guidedDecline"]
    require(set(records) == {f"{layout}-{first}" for layout in WORK for first in ("app", "api")})
    for layout in WORK:
        for first in ("app", "api"):
            key = f"{layout}-{first}"
            with (private / (key + ".tar")).open("rb") as stream:
                files = unpack_trial(stream.read(2**20 + 1))
            raw = assess(files, layout, invocation(layout, first, "text"), cancel)
            require(digest(raw) == records[key])
            with (private / (key + ".json")).open("rb") as stream:
                require(stream.read(len(raw)+1) == raw)


def main(subject, driver, private, *, cancel=False):
    mode = "cancel" if cancel else "decline"
    binary, terminal = subject.read_bytes(), driver.read_bytes()
    require(digest(binary) == BINARY and digest(terminal) == TERMINAL)
    fixture = (DOCS / "m15-shared/workspace.json").read_bytes()
    require(digest((DOCS / "sf-30/cases.json").read_bytes()) == CASES)
    payload = pack(binary, fixture, terminal=terminal)
    private.mkdir(mode=0o700)
    records = {}
    for layout in WORK:
        for first in ("app", "api"):
            key = f"{layout}-{first}"
            args = invocation(layout, first, "text")
            try:
                files = capture_trial(layout, payload, private / (key + ".tar"), BINARY, [mode, *args])
            except (OSError, ValueError, KeyError, tarfile.TarError, subprocess.SubprocessError):
                sys.exit(f"SF-30B {key} capture interrupted. Retain the private store and retry in a new directory.")
            raw = assess(files, layout, args, cancel)
            (private / (key + ".json")).write_bytes(raw)
            records[key] = digest(raw)
    print(json.dumps({"guidedCancel" if cancel else "guidedDecline": records}, sort_keys=True))


if __name__ == "__main__":
    cancel = sys.argv[1:2] == ["--after-diff"]
    paths = sys.argv[2:] if cancel else sys.argv[1:]
    if len(paths) != 3:
        sys.exit("expected SUBJECT DRIVER NEW_STORE or --replay TRUSTED_SUMMARY STORE")
    try:
        if paths[0] == "--replay":
            replay(Path(paths[2]), json.loads(Path(paths[1]).read_bytes()), cancel=cancel)
            print("All four trial manifests matched.")
        else:
            main(*map(Path, paths), cancel=cancel)
    except (OSError, ValueError, KeyError, TypeError, tarfile.TarError, subprocess.SubprocessError):
        sys.exit("SF-30B refusal withheld. Check pins and private evidence.")
