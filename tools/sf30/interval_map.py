"""Offline B001/B037 comparison for a single-threaded synthetic T fixture.

The recorder supplies a separate canonical byte record and a trusted pin.
Never derive the pin or the expected visit from the candidate archive.
"""
import json

from .observer import digest, intervals
from .ordered import Result
from .rehearse import WORK, unpack_trial


def _compare(plan, witness, trace, record, pin):
    layout = plan.header[4]
    case = {"parent": "B001", "independent": "B037"}[layout]
    if (plan.header[5] != "T" or plan.header[7] != case or plan.status != 0
            or len(plan.visits) != 1):
        return "reject:scope"
    visit, window = plan.visits[0], witness.windows[0]
    route, fd = WORK[layout], visit.fd
    if ((visit.phase, visit.occurrence, visit.position, visit.boundary, visit.route,
         visit.states, visit.generation) !=
            ("initial", 1, "pre", "destination", route, ("absent", "absent"), 1)
            or fd < 3):
        return "reject:visit"

    # intervals() uses one-based inclusive line numbers in completion order.
    # Require whole, contiguous calls even when a syscall spans two lines.
    calls = list(intervals(trace.decode()))
    labels = ("exec", "acquire", ".tforge", ".bind", "close", "exit_group", "exit")
    rows = []
    offset = 0
    for tid, call, start, end in calls:
        if call == "gap" or start != offset + 1 or tid != calls[0][0]:
            return "block:interval"
        offset = end
    if offset != trace.count(b"\n") or not trace.endswith(b"\n"):
        return "block:interval"
    if len(calls) != len(labels):
        return "fail:surroundings"
    for label, (_, _, start, end) in zip(labels, calls, strict=True):
        rows.append([label, start - 1, end])
    if (window.start, window.stop) != (rows[2][1], rows[3][2]):
        return "reject:window"

    # The controller checks exec, both ordered lookups and exit lifetime.
    # Independently check the root handle across the entire visit, even
    # when the surrounding byte pins themselves describe a bad fixture.
    if (calls[1][1] != f'openat(AT_FDCWD<{route}>, "{route}", O_RDONLY) = {fd}<{route}>'
            or calls[4][1] != f"close({fd}<{route}>) = 0"
            or calls[5][1] != "exit_group(0) = ?" or calls[6][1] != "+++ exited with 0 +++"):
        return "fail:surroundings"

    if record is None or pin is None:
        return "block:map"
    if type(record) is not bytes or len(record) > 65536 or digest(record) != pin:
        return "reject:map"
    expected = dict(version="sf30b-intervals-v1", header=plan.header, archive=witness.archive_pin,
                    trace=digest(trace), visit=[visit.phase, visit.occurrence, visit.position,
                    visit.boundary, route, visit.parent, fd, visit.generation], intervals=rows)
    # Byte equality enforces the closed schema, exact integer types, unique
    # keys and order without accepting alternate encodings or parsing input.
    if record != json.dumps(expected, sort_keys=True, separators=(",", ":")).encode():
        return "reject:map"
    return None


def observe_map(controller, plan, witness, store, record, pin):
    """Grade one retained trial using the assessment's existing controller."""
    result = controller.observe_store(plan, witness, store)
    if result.verdict != "matched":
        return result

    # Reopen only controller-owned evidence and verify the same immutable
    # archive identity before unpacking. Never launch or recapture on drift.
    try:
        with store.open("rb") as stream:
            raw = stream.read(2**20 + 1)
    except OSError:
        return Result("blocked", ("block:store",), ())
    if digest(raw) != witness.archive_pin:
        return Result("rejected", ("reject:archive",), ())
    trace = unpack_trial(raw)["candidate"]
    reason = _compare(plan, witness, trace, record, pin)
    if reason is None:
        return result
    verdict = {"block": "blocked", "reject": "rejected", "fail": "failed"}
    return Result(verdict[reason.partition(":")[0]], (reason,), ())
