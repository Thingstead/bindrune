"""Offline ordered grading of the Linux controller's private stream archives.

Plan and Witness come from separate trusted controller inputs, never from
archive members. A match is a rehearsal comparison, not a qualification.
"""
from dataclasses import dataclass
import json
import re
import tarfile

from . import ordered
from .observer import CONTROLS, digest, intervals
from .rehearse import PHASES, bound, unpack_trial, verify_opening
from .streams import control_set, invocation, valid_environment


@dataclass(frozen=True)
class Plan:
    header: tuple[str, ...]
    argv: tuple[str, ...]
    visits: tuple[ordered.Visit, ...]
    outside: tuple[str, ...]  # exact byte pins before, between and after windows
    status: int
    stdout: str
    stderr: str
    snapshots: tuple[str, str, str]


@dataclass(frozen=True)
class Window:
    start: int  # zero-based raw line indices, stop exclusive
    stop: int
    phase: str
    occurrence: int
    position: str
    parent: str
    generation: int
    listing: tuple[str, ...] | None = ()
    complete: bool = True


@dataclass(frozen=True)
class Witness:
    header: tuple[str, ...]
    archive_pin: str
    before: bytes  # retained at controller release
    windows: tuple[Window, ...]


def _partition(plan, windows, trace, reasons):
    # Never search the subject trace for a convenient matching subsequence.
    # Keep LF delimiters and check every byte not passed to the ordered grader.
    lines = [line + b"\n" for line in trace.split(b"\n")[:-1]]
    if trace and not trace.endswith(b"\n"):
        reasons.append("block:truncation")
        lines.append(trace.rsplit(b"\n", 1)[-1])
    if len(windows) != len(plan.visits) or len(plan.outside) != len(windows) + 1:
        raise ValueError("inventory")
    offset = 0
    for i, w in enumerate(windows):
        if (not isinstance(w, Window) or type(w.start) is not int or type(w.stop) is not int
                or not offset <= w.start <= w.stop <= len(lines)):
            raise ValueError("range")
        offset = w.stop
    captures = []
    offset = 0
    for i, w in enumerate(windows):
        if digest(b"".join(lines[offset:w.start])) != plan.outside[i]:
            reasons.append("fail:outside")
        raw = b"".join(lines[w.start:w.stop])
        captures.append(ordered.Capture(plan.header, i + 1, w.phase, w.occurrence,
                                        w.position, w.parent, w.generation, raw.decode(),
                                        w.listing, w.complete))
        offset = w.stop
    if digest(b"".join(lines[offset:])) != plan.outside[-1]:
        reasons.append("fail:outside")
    return captures


def _write_open(call):
    # This fixture profile permits only symbolic flags and simple -yy paths.
    flags = re.match(r'openat\((?:AT_FDCWD|[0-9]+)(?:<[^>]*>)?, "[^"\\]*", ([A-Z0-9_|]+)[,)]', call)
    if not flags:
        return True
    tokens = set(flags[1].split("|"))
    return bool(tokens & {"O_WRONLY", "O_RDWR", "O_CREAT", "O_TRUNC", "O_APPEND", "O_TMPFILE"})


def _lifetime(plan, raw, reasons):
    # Exact surrounding pins additionally bind argument order, all thread
    # events, permitted cleanup, reporting and the complete exit sequence.
    trace = raw.decode()
    first, _, _ = trace.partition("\n")
    exe = plan.argv[0]
    expected_exec = f'execve({json.dumps(exe)}, {json.dumps(plan.argv)}, '
    if (plan.header[5] == "P" and exe != "/tmp/" + plan.header[3]
            or not re.fullmatch(r'[1-9][0-9]* ' + re.escape(expected_exec)
                                + r'0x[0-9a-f]+ /\* 0 vars \*/\) += 0', first)):
        reasons.append("fail:invocation")
    leader = first.partition(" ")[0]
    # A child can run before clone returns. Compare syscall entry positions
    # after learning each child ID from its completed clone.
    created = {leader: 0}
    earliest = {}
    ended, started = set(), set()
    exit_group = False
    for tid, call, start, _ in intervals(trace):
        if call == "gap":
            reasons.append("block:interval")
            continue
        started.add(tid)
        earliest[tid] = min(earliest.get(tid, start), start)
        op = call.partition("(")[0]
        if op == "clone" and "CLONE_THREAD" in call:
            child = re.search(r" = ([1-9][0-9]*)$", call)
            if not child or child[1] == tid or child[1] in created:
                reasons.append("block:thread")
            else:
                created[child[1]] = start
        elif (op == "execve" and start != 1
              or op == "write" and not re.match(r"write\([12][<,]", call)
              or op == "openat" and _write_open(call)
              or op not in {"execve", "openat", "close", "read", "write", "getdents64",
                            "newfstatat", "fstat", "exit_group", f"+++ exited with {plan.status} +++"}):
            reasons.append("fail:attempt")
        if tid in ended:
            reasons.append("fail:after-exit")
        if call == f"+++ exited with {plan.status} +++":
            if not exit_group:
                reasons.append("block:early-exit")
            ended.add(tid)
        elif exit_group:
            reasons.append("fail:after-exit")
        elif call == f"exit_group({plan.status}) = ?":
            exit_group = True
    if any(created.get(tid, start) >= start for tid, start in earliest.items()):
        reasons.append("block:thread-order")
    return exit_group and created.keys() == started == ended and bool(ended)


class Controller:
    """One instance per private assessment. Never reuse a trial challenge."""

    def __init__(self):
        self._seen = set()

    def observe_store(self, plan, witness, store):
        """Read capture_trial's private paths, supplied only by the controller."""
        def read(path, limit):
            with path.open("rb") as stream:
                return stream.read(limit + 1)

        try:
            raw = read(store, 2**20)
        except OSError:
            return ordered.Result("blocked", ("block:store",), ())
        try:
            intact = (read(store.with_suffix(".before"), 262144) == witness.before
                      and not read(store.with_suffix(".stderr"), 0))
        except OSError:
            intact = None
        return self.observe(plan, witness, raw, intact=intact)

    def observe(self, plan, witness, raw, *, intact=True):
        reasons = [] if intact else ["block:store" if intact is None else "reject:store"]
        events = ()
        try:
            subject, target, layout, challenge = (plan.header[i] for i in (1, 2, 4, 8))
            if (challenge in self._seen or witness.header != plan.header
                    or not re.fullmatch("[0-9a-f]{32}", challenge)
                    or not re.fullmatch("[0-9a-f]{64}", subject)
                    or not plan.visits or type(plan.status) is not int
                    or layout not in ("parent", "independent")
                    or plan.argv[1:] not in {tuple(invocation(layout, repo, mode))
                                           for repo in ("app", "api") for mode in ("text", "json")}):
                raise ValueError("binding")
            self._seen.add(challenge)
            files = unpack_trial(raw)
            if digest(raw) != witness.archive_pin:
                reasons.append("reject:archive")
            for key, pin in zip(("source", "state", "destination"), plan.snapshots, strict=True):
                pre, post = files.get("pre." + key), files.get("post." + key)
                if not pre or not post:
                    reasons.append("block:snapshot")
                elif pre != post:
                    reasons.append("fail:mutation")
                if pre and digest(pre) != pin:
                    reasons.append("reject:fixture")
            if (files.keys() != {*PHASES, "seal"} or not bound(files, layout, subject)
                    or digest(files["environment"]) != target):
                reasons.append("reject:envelope")
            try:
                verify_opening(files, challenge, layout, witness.before, subject)
            except ValueError:
                reasons.append("reject:opening")
            if (not valid_environment(files.get("environment", b""))
                    or files.get("closing") != b"0\n"
                    or any(control_set(files.get(side, b"")) != CONTROLS
                           for side in ("before", "after"))):
                reasons.append("block:calibration")
            if (files.get("status") != f"{plan.status}\n".encode()
                    or digest(files.get("out", b"")) != plan.stdout
                    or digest(files.get("err", b"")) != plan.stderr):
                reasons.append("fail:streams")
            trace = files["candidate"]
            teardown = _lifetime(plan, trace, reasons)
            captures = _partition(plan, witness.windows, trace, reasons)
            result = ordered.observe(plan.header, plan.visits, captures, plan.status, teardown=teardown)
            events = result.events
            reasons.extend(result.reasons)
        except (ValueError, IndexError, KeyError, TypeError, tarfile.TarError, EOFError):
            reasons.append("reject:record")
        for prefix, verdict in (("fail:", "failed"), ("reject:", "rejected"), ("block:", "blocked")):
            if any(code.startswith(prefix) for code in reasons):
                return ordered.Result(verdict, tuple(reasons), events)
        return ordered.Result("matched", (), events)
