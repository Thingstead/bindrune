"""Implementer replay of SF-30-18 on the pinned guided terminal subject."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tarfile

from .observer import Observation, controls, digest, trace_events
from .rehearse import (CASES, DOCS, FIXTURE, FLAGS, HERE, IMAGE, WORK, bound, capture_trial,
                       initial_state, pack, require)
from .streams import invocation, valid_environment

SOURCE = "5c66f46f7626e2c753523dddf46c25bbdf62616c"
BINARY = "a5001e8692ffee37f2ab20eae1d112f01e7453d199c2155ca64c3463a5529be2"
TERMINAL = "5a022acbf2db0e7ad17d5b33c960c9aec533b1df7d5e8801d92b65789fa9b95e"


def scope(layout):
    return (f"\n~/ Forge   demo\nScope\nDestination {WORK[layout]}\nLayout {layout}\n"
            "Selected roots\ndemo/api = /tmp/demo/api\ndemo/app = /tmp/demo/app\n"
            "Inspection requires consent.\nWriting needs separate approval.\n"
            "Inspect these roots?\n> 1. No, cancel\n  2. Yes, inspect\n"
            "Tab or arrows move focus\nNumber or Enter selects   ? Help\n")


class Refusal:
    """Exact stdio protocol of the pinned driver, image and 80-column fallback."""
    def __init__(self, layout):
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

        self.events = [
            *(f"fcntl({fd}, F_GETFD) = 0" for fd in (inp, out, err)),
            flags(inp), flags(out), flags(err),
            *(f"ioctl({fd}, TCGETS, {normal}) = 0" for fd in (out, inp)),
            *(f"fstat({fd}, {stat}) = 0" for fd in (inp, out)),
            f"ioctl({inp}, TCGETS, {normal}) = 0", flags(inp), flags(inp),
            f"fcntl({inp}, F_SETFL, O_RDWR|O_NONBLOCK|O_LARGEFILE) = 0",
            flags(out, True), size, flush, f"ioctl({inp}, TCSETS, {raw}) = 0", size, size, empty,
            f"write({out}, {json.dumps(frame[:256])}..., {len(frame)}) = {len(frame)}",
            empty, f'write({out}, "Ready > ", 8) = 8', "readable",
            f'read({inp}, "\\r", 32) = 1', f"ioctl({inp}, TCSETS, {normal}) = 0", flush,
            flags(inp, True), f"fcntl({inp}, F_SETFL, O_RDWR|O_LARGEFILE) = 0",
            flags(err), flags(err), f"fcntl({err}, F_SETFL, O_WRONLY|O_NONBLOCK|O_LARGEFILE) = 0",
            'write(2</tmp/err>, "cancelled\\n", 10) = 10',
            flags(err, True), f"fcntl({err}, F_SETFL, O_WRONLY|O_LARGEFILE) = 0",
        ]

    def consume(self, call):
        if not self.events:
            return False
        call = re.sub(r"\) += ", ") = ", call, count=1)
        if self.events[0] == "readable":
            if call == self.timeout:
                return True
            if not self.readable.fullmatch(call):
                return False
        elif call != self.events[0]:
            return False
        self.events.pop(0)
        return True

    def complete(self):
        return not self.events


def receipt(challenge, args):
    # The driver receives the controller nonce separately from Forge's argv.
    payload = b"\0".join([challenge, *(arg.encode() for arg in args)])
    return f"Enter restored {digest(payload)}\n".encode()


def observe(files, layout, args):
    before, after = (controls(files[key].decode()) for key in ("before", "after"))
    complete, unexpected = trace_events(files["candidate"].decode(), WORK[layout],
                                        preview=args, refusal=Refusal(layout))
    stable = all(files["pre."+key] and files["pre."+key] == files["post."+key]
                 for key in ("source", "destination", "state"))
    screen = (scope(layout) + "Ready > ").replace("\n", "\r\n").encode()
    complete &= (valid_environment(files["environment"])
                 and files.get("restored") == receipt(files["binding"].partition(b" ")[0], args)
                 and bound(files, layout, BINARY, extra=("restored",))
                 and files["out"] == screen and files["err"] == b"cancelled\n"
                 and files["status"] == b"130\n" and files["closing"] == b"0\n")
    return Observation(before, after, complete, unexpected, stable)


def main(subject, driver, private):
    binary, terminal = subject.read_bytes(), driver.read_bytes()
    require(digest(binary) == BINARY and digest(terminal) == TERMINAL)
    fixture = (DOCS / "m15-shared/workspace.json").read_bytes()
    require(digest((DOCS / "sf-30/cases.json").read_bytes()) == CASES)
    payload = pack(binary, fixture, terminal=terminal)
    private.mkdir(mode=0o700)
    records = {}
    adapter = digest(b"".join((HERE / f).read_bytes() for f in (
        "linux.sh", "observer.py", "rehearse.py", "streams.py", "decline.py", "terminal/main_linux.go")))
    for layout in WORK:
        for first in ("app", "api"):
            key = f"{layout}-{first}"
            args = invocation(layout, first, "text")
            files = capture_trial(layout, payload, private / (key + ".tar"), BINARY, ["decline", *args])
            initial_state(files, layout, fixture)
            require(observe(files, layout, args).verdict() == "ready")
            manifest = [SOURCE, BINARY, TERMINAL, FIXTURE, CASES, adapter, IMAGE, FLAGS, 100, "tmpfs",
                        args, "Enter", digest(files["environment"]), digest(files["seal"])]
            raw = json.dumps(manifest, separators=(",", ":")).encode()
            (private / (key + ".json")).write_bytes(raw)
            records[key] = digest(raw)
    print(json.dumps({"guidedDecline": records}, sort_keys=True))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit("expected pinned subject, terminal driver and new private directory")
    try:
        main(*map(Path, sys.argv[1:]))
    except (OSError, ValueError, KeyError, TypeError, tarfile.TarError, subprocess.SubprocessError):
        sys.exit("SF-30B refusal withheld. Check pins and private evidence.")
