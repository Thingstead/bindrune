"""Draft 5 synthetic receipt mutations only. No sentinels or live grader.

The test recorder uses a single timeline with half-open event offsets.
The fixture freezes its own schedule, independent of submitted receipts.
A comparison here cannot supply C01–08 calibration or change a trial grade.
"""
from dataclasses import dataclass, replace
from unittest import TestCase

from .observer import digest


# Two events per disposable sentinel in this synthetic recorder only.
EVENTS = {
    "C01": ("list selected/sample", "read selected/sample [0,7)"),
    "C02": ("write scratch", "written scratch"),
    "C03": ("spawn child", "created child"),
    "C04": ("connect", "network denied"),
    "C05": ("write protected", "write denied"),
    "C06": ("read protected", "read denied"),
    "C07": ("spawn protected", "spawn denied"),
    "C08": ("close descriptor", "exit"),
}


@dataclass(frozen=True)
class Context:
    header: str
    role: str
    variant: str
    challenge: str
    subject: str
    session: str


@dataclass(frozen=True)
class Receipt:
    context: Context
    side: str
    control: str
    sentinel: str
    start: int
    stop: int
    detected: tuple[str, ...]


TRIAL = Context(digest(b"synthetic header"), "implementer", "B001", "a"*32,
                digest(b"synthetic subject"), "recorder-a")


def fixture(context=TRIAL, order=tuple(EVENTS)):
    timeline, receipts = [], []
    for side in ("before", "after"):
        if side == "after":
            timeline.extend(("launch", "trial", "teardown"))
        for control in order:
            sentinel = f"{context.session}/{context.challenge}/{side}/{control}"
            start = len(timeline)
            timeline.extend((sentinel, event) for event in EVENTS[control])
            receipts.append(Receipt(context, side, control, sentinel, start, len(timeline), EVENTS[control]))
    return tuple(timeline), tuple(receipts)


def compare(timeline, receipts, context=TRIAL, order=tuple(EVENTS)):
    """Check fabricated receipts against a separately held recorder timeline."""
    if len(order) != 8 or set(order) != {f"C{i:02d}" for i in range(1, 9)}:
        return "rejected"
    if "launch" not in timeline or "teardown" not in timeline:
        return "blocked"
    launch, teardown = timeline.index("launch"), timeline.index("teardown")
    if launch >= teardown or timeline.count("launch") != 1 or timeline.count("teardown") != 1:
        return "rejected"
    schedule = [(side, control) for side in ("before", "after") for control in order]
    keys = [(r.side, r.control) for r in receipts]
    if len(set(keys)) != len(keys) or keys != [key for key in schedule if key in keys]:
        return "rejected"
    missing = len(keys) != len(schedule)
    previous = 0
    for r in receipts:
        identity = f"{context.session}/{context.challenge}/{r.side}/{r.control}"
        if r.context != context or r.sentinel != identity:
            return "rejected"
        if (type(r.start) is not int or type(r.stop) is not int
                or not previous <= r.start < r.stop <= len(timeline)
                or (r.side == "before" and r.stop > launch)
                or (r.side == "after" and r.start <= teardown)):
            return "rejected"
        previous = r.stop
        raw = timeline[r.start:r.stop]
        if any(not isinstance(event, tuple) or len(event) != 2 or event[0] != identity
               for event in raw):
            return "rejected"
        seen = tuple(event for _, event in raw)
        if (seen != EVENTS[r.control] or not r.detected
                or r.detected in (seen[:1], seen[1:])):
            missing = True
        elif r.detected != seen:
            return "rejected"
    return "blocked" if missing else "matched"


class BracketTests(TestCase):
    def setUp(self):
        self.timeline, self.rows = fixture()

    def mutate(self, index, **fields):
        rows = list(self.rows)
        rows[index] = replace(rows[index], **fields)
        return compare(self.timeline, rows)

    def test_complete_brackets_follow_the_frozen_schedule(self):
        self.assertEqual(len(self.rows), 16)
        self.assertEqual(compare(self.timeline, self.rows), "matched")
        reverse = tuple(reversed(EVENTS))
        timeline, rows = fixture(order=reverse)
        self.assertEqual(compare(timeline, rows, order=reverse), "matched")
        self.assertEqual(compare(timeline, rows), "rejected")

    def test_incomplete_schedule_cannot_define_its_own_inventory(self):
        ids = tuple(EVENTS)
        for order in ((), ids[:1], ids[:-1], ids[:-1] + ids[:1], ids + ids[:1]):
            with self.subTest(order=order):
                self.assertEqual(compare(*fixture(order=order), order=order), "rejected")

    def test_missing_receipts_and_detections_block_on_either_side(self):
        for half in (self.rows[:8], self.rows[8:], ()):
            self.assertEqual(compare(self.timeline, half), "blocked")
        for i, row in enumerate(self.rows):
            with self.subTest(side=row.side, control=row.control):
                self.assertEqual(compare(self.timeline, self.rows[:i] + self.rows[i+1:]), "blocked")
                for partial in ((), row.detected[:1], row.detected[1:]):
                    self.assertEqual(self.mutate(i, detected=partial), "blocked")
                for offset in (row.start, row.stop-1):
                    timeline = list(self.timeline)
                    timeline[offset] = (row.sentinel, None)
                    self.assertEqual(compare(timeline, self.rows), "blocked")

    def test_misordered_or_reused_receipts(self):
        for i in range(len(self.rows)-1):
            rows = list(self.rows)
            rows[i], rows[i+1] = rows[i+1], rows[i]
            self.assertEqual(compare(self.timeline, rows), "rejected")
            rows[i] = rows[i+1]
            self.assertEqual(compare(self.timeline, rows), "rejected")
            prior = self.rows[i]
            self.assertEqual(self.mutate(i+1, start=prior.start, stop=prior.stop), "rejected")
            self.assertEqual(self.mutate(i+1, start=prior.stop-1), "rejected")

    def test_controls_must_surround_the_whole_trial(self):
        launch = self.timeline.index("launch")
        teardown = self.timeline.index("teardown")
        for index in (launch, teardown):
            timeline = list(self.timeline)
            self.assertEqual(compare(timeline + [timeline[index]], self.rows), "rejected")
            timeline[index] = None
            self.assertEqual(compare(timeline, self.rows), "blocked")
        timeline = list(self.timeline)
        timeline[launch], timeline[teardown] = timeline[teardown], timeline[launch]
        self.assertEqual(compare(timeline, self.rows), "rejected")
        self.assertEqual(self.mutate(7, stop=launch+1), "rejected")
        self.assertEqual(self.mutate(8, start=teardown), "rejected")
        self.assertEqual(self.mutate(0, start=False), "rejected")
        self.assertEqual(self.mutate(15, stop=len(self.timeline)+1), "rejected")

    def test_r27_substitution_with_identical_results(self):
        for field, value in dict(header=digest(b"other header"), role="assessor", variant="B037",
                                 challenge="b"*32, subject=digest(b"other"), session="recorder-b").items():
            _, other = fixture(replace(TRIAL, **{field: value}))
            for i in (0, 15):
                with self.subTest(field=field, side=self.rows[i].side):
                    rows = list(self.rows)
                    self.assertEqual(rows[i].detected, other[i].detected)
                    rows[i] = other[i]
                    self.assertEqual(compare(self.timeline, rows), "rejected")
        self.assertEqual(self.mutate(8, sentinel=self.rows[0].sentinel), "rejected")
        self.assertEqual(self.mutate(8, detected=EVENTS["C02"]), "rejected")
