"""D36 Linux boundary windows. The independent recorder owns pins and intervals.

Consume complete, unfiltered strace -f -yy windows for the protected calls
only. Never infer consent, physical identity or a complete listing from a
pathname. The enclosing harness must establish those facts and grade the
rest of the run, including gaps between windows, calibration and teardown.
"""
from dataclasses import dataclass
import re

from .observer import DIRECTORY, intervals

VERSION = "bindrune-ordered-v1"
NAMES = (".tforge", ".bind")
OPEN = re.compile(r'openat\(([0-9]{1,10})<([^>]+)>, "([^"/\\]+)", ([A-Z_|0-9]+)\) += (.+)')
HANDLE = re.compile(r'([1-9][0-9]{0,9})<([^>]+)>')
ERROR = re.compile(r'-1 (E[A-Z0-9]+) \([^()\n]+\)')
LIST_FLAGS = "O_RDONLY|O_NOFOLLOW|O_CLOEXEC"
STAT = re.compile(r'newfstatat\(([0-9]{1,10})<([^>]+)>, "([^"/\\]+)", '
                  r'(?:\{st_mode=(S_IF[A-Z]+)\|[0-7]+, [^}]*\}|0x[0-9a-f]+), AT_SYMLINK_NOFOLLOW\) += (.+)')
CLOSE = re.compile(r'close\(([0-9]{1,10})<([^>]+)>\) += 0')


@dataclass(frozen=True)
class Visit:
    phase: str
    occurrence: int
    position: str
    boundary: str
    route: str
    parent: str
    fd: int
    generation: int
    states: tuple[str, str]
    listing: tuple[str, ...] = ()  # frozen complete listing, in observed order
    # Exact intervening stat calls pinned independently for this directory.
    identity: tuple[tuple[int, str], ...] = ()


@dataclass(frozen=True)
class Capture:
    header: tuple[str, ...]  # version, subject, target, command, layout, claim, role, variant, challenge
    ordinal: int
    phase: str
    occurrence: int
    position: str
    parent: str
    generation: int
    trace: str | None
    listing: tuple[str, ...] | None = ()
    complete: bool = True


@dataclass(frozen=True)
class Event:
    visit: int
    order: int
    tid: str
    fd: int
    generation: int
    parent: str
    operation: str
    child: str
    flags: str
    result: str


@dataclass(frozen=True)
class Result:
    verdict: str
    reasons: tuple[str, ...]
    events: tuple[Event, ...]


def _steps(v):
    """Compile the permitted prefix. Each marker is relative to its seed."""
    if v.boundary not in ("checkout", "route", "destination", "listing"):
        raise ValueError("boundary")
    if v.phase not in ("initial", "edit", "refresh") or v.position not in ("pre", "scan", "post"):
        raise ValueError("visit")
    if not v.parent or not v.route.startswith("/") or len(v.states) != 2 or any(
            type(i) is not int or i < 1 for i in (v.occurrence, v.fd, v.generation)):
        raise ValueError("pin")
    listing = v.boundary == "listing"
    if v.identity and not listing:
        raise ValueError("unexpected identity checks")
    if listing and (len(set(n.lower() for n in v.listing)) != len(v.listing)
                    or any(not n or "/" in n or not n.isascii() for n in v.listing)):
        raise ValueError("unsupported or ambiguous listing")
    if listing != (v.position == "scan") or (not listing and v.listing):
        raise ValueError("listing scope")
    allowed = {"absent", "unsafe"} | ({"occupied"} if v.boundary == "destination"
                                       else {"marker", "denied", "seed"})
    if not set(v.states) <= allowed:
        raise ValueError("state")
    names = []
    for name, state in zip(NAMES, v.states):
        if listing:
            hits = [entry for entry in v.listing if entry.casefold() == name]
            if len(hits) != int(state != "absent"):
                raise ValueError("ambiguous or inconsistent listing")
            if not hits:
                continue
            name = hits[0]
        names.append((name, state))
    steps = []
    for name, state in names:
        result = {"absent": "ENOENT", "unsafe": "EACCES"}.get(state, "opened")
        if listing:
            steps.append(("root", name, "stat:unsafe" if state == "unsafe" else "stat:directory"))
            if state == "unsafe":
                return steps, True
        steps.append(("root", name, result))
        if state in ("marker", "denied", "seed"):
            marker = {"marker": "ENOTDIR", "denied": "EACCES", "seed": "ENOENT"}[state]
            if listing:
                marker = "stat:" + ("present" if state == "marker" else marker)
            steps.append(("child", "workspace.yaml", marker))
        if result == "opened":
            steps.append(("child", "", "closed"))
        if state not in ("absent", "seed"):
            return steps, True
    return steps, False


def _metadata(v, active, call):
    # The recorder pins exact successful directory identity rechecks, never
    # arbitrary ignored calls. Marker and failed lookups stay in the matcher.
    if "st_mode=S_IFDIR|" not in call or not call.endswith(" = 0"):
        return False
    match = re.fullmatch(
        r'(?:fstat|newfstatat)\((?:[0-9]{1,10}|AT_FDCWD)<([^>]+)>, '
        r'(?:"([^"]*)", )?\{[^{}]+\}(?:, AT_(?:EMPTY_PATH|SYMLINK_NOFOLLOW))?\) += 0', call)
    if not match:
        return False
    base, child = match.groups()
    path = base if child in (None, "", ".") else (
        child if child.startswith("/") else base.rstrip("/") + "/" + child)
    return (path == v.route or v.route.startswith(path.rstrip("/") + "/")
            or path == v.route + "/" + active)



def observe(header, visits, captures, exit_code, *, teardown):
    """Match a frozen schedule. 'matched' is only a boundary comparison."""
    if (type(header) is not tuple or len(header) != 9 or header[0] != VERSION
            or not all(type(x) is str and x for x in header)
            or header[3] not in ("bindrune", "thingstead-forge", "tforge")
            or header[4] not in ("parent", "independent") or header[5] not in ("P", "T")
            or header[6] not in ("implementer", "assessor")):
        raise ValueError("header")
    schedule = []
    refused = False
    for v in visits:
        if refused or (v.boundary == "route" and header[4] != "parent"):
            raise ValueError("out of scope")
        steps, refused = _steps(v)
        # Only recheck the active directory before a marker lookup or
        # after definite marker absence. A decisive result permits close only.
        slots = {}
        for i, (slot, child, result) in enumerate(steps):
            if slot == "child" and child == "workspace.yaml":
                slots[i] = steps[i - 1][1]
                if result == "stat:ENOENT":
                    slots[i + 1] = slots[i]
        previous = -1
        for inserted, (at, call) in enumerate(v.identity):
            if type(at) is not int or at <= previous:
                raise ValueError("identity order")
            active = slots.get(at - inserted)
            if not active or not _metadata(v, active, call):
                raise ValueError("identity check")
            steps.insert(at, ("metadata", call, "checked"))
            previous = at
        schedule.append((v, steps))

    reasons, events = [], []
    generations, retired, parents = {}, {}, {}
    if len(captures) != len(schedule):
        reasons.append("reject:inventory")
    for ordinal, ((v, steps), c) in enumerate(zip(schedule, captures), 1):
        if (type(c) is not Capture or c.header != header or type(c.complete) is not bool
                or any(type(x) is not int for x in (c.ordinal, c.generation, c.occurrence))
                or (c.ordinal, c.phase, c.occurrence, c.position, c.parent, c.generation) !=
                (ordinal, v.phase, v.occurrence, v.position, v.parent, v.generation)):
            reasons.append("reject:binding")
            continue
        if c.listing is None or c.trace is None or not c.complete:
            reasons.append("block:gap")
        if c.listing is not None and c.listing != v.listing:
            reasons.append("fail:listing")
        if c.trace is None:
            continue
        if type(c.trace) is not str or len(c.trace.encode("utf-8", "surrogatepass")) > 65536:
            reasons.append("reject:trace")
            continue
        root = (v.fd, v.route, v.generation)
        handles = {"root": root}
        lifetime = (v.fd, v.generation)
        if (generations.get(v.fd, 0) > v.generation or retired.get(v.fd, 0) >= v.generation
                or parents.setdefault(lifetime, (v.route, v.parent)) != (v.route, v.parent)):
            reasons.append("reject:generation")
        generations[v.fd] = max(generations.get(v.fd, 0), v.generation)
        index = 0
        gap = not c.complete
        last = 0
        for tid, call, start, end in intervals(c.trace) if c.trace else ():
            if call == "gap" or start <= last:
                reasons.append("block:interval")
                gap = True
                if call == "gap":
                    continue
            last = end
            if index < len(steps) and steps[index] == ("metadata", call, "checked"):
                events.append(Event(ordinal, len(events) + 1, tid, v.fd, v.generation,
                                    v.route, "identity", call, "", "checked"))
                index += 1
                continue
            op, close = OPEN.fullmatch(call), CLOSE.fullmatch(call)
            stat = STAT.fullmatch(call)
            if not op and not close and not stat:
                reasons.append("fail:unexpected-call")
                continue
            match = op or close or stat
            fd, path = int(match[1]), match[2]
            child, flags, result = "", "", "closed"
            opened = None
            if op:
                child, flags = op[3], op[4]
                opened = HANDLE.fullmatch(op[5])
                error = ERROR.fullmatch(op[5])
                result = "opened" if opened else error[1] if error else "unknown"
            if stat:
                child, flags = stat[3], "AT_SYMLINK_NOFOLLOW"
                error = ERROR.fullmatch(stat[5])
                result = "stat:unknown"
                if error and not stat[4]:
                    result = "stat:" + error[1]
                elif stat[4] and stat[5] == "0":
                    result = "stat:present" if child == "workspace.yaml" else (
                        "stat:directory" if stat[4] == "S_IFDIR" else "stat:unsafe")
            slot = next((k for k, val in handles.items() if val[:2] == (fd, path)), None)
            generation = handles[slot][2] if slot else 0
            events.append(Event(ordinal, len(events) + 1, tid, fd, generation, path,
                                "openat" if op else "newfstatat" if stat else "close", child, flags, result))
            if (op and flags != (LIST_FLAGS if v.boundary == "listing" else DIRECTORY)) or slot is None:
                reasons.append("fail:handle-or-flags")
            step = (slot, child, result)
            if index >= len(steps) or step != steps[index]:
                # A lost interval cannot establish a skipped probe. A later
                # forbidden operation still fails even when evidence is lost.
                if gap and step in steps[index:]:
                    index = steps.index(step, index)
                else:
                    reasons.append("fail:sequence")
            index += 1
            if opened:
                new = int(opened[1])
                if (slot != "root" or "child" in handles or new == v.fd
                        or opened[2] != v.route + "/" + child):
                    reasons.append("fail:child-handle")
                else:
                    generations[new] = generations.get(new, 0) + 1
                    handles["child"] = (new, opened[2], generations[new])
            if close and slot == "child":
                retired[fd] = generation
                del handles["child"]
        if not gap and (index != len(steps) or "child" in handles):
            reasons.append("fail:incomplete-sequence")
    if teardown is not True or exit_code is None:
        reasons.append("block:teardown")
    if exit_code is not None and (type(exit_code) is not int or
                                  exit_code not in ((3,) if refused else (0, 4, 5, 6, 130))):
        reasons.append("fail:exit")
    verdict = next((v for k, v in (("fail:", "failed"), ("reject:", "rejected"), ("block:", "blocked"))
                    if any(r.startswith(k) for r in reasons)), "matched")
    return Result(verdict, tuple(reasons), tuple(events))
