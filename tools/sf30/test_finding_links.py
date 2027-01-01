"""Hand-authored synthetic association examples. No integration or qualification."""
from dataclasses import dataclass, replace
import unittest


@dataclass(frozen=True)
class Event:
    source: str
    result: str
    attempt: int = 1
    invocation: int = 1
    actor_generation: int = 4
    object_id: int = 7
    position: int = 10
    action: str = "write"
    end: int = 11  # exclusive

    def occurrence(self):
        return (self.attempt, self.invocation, self.actor_generation, self.object_id,
                self.position, self.action, self.end)


# Synthetic assessor-owned closures. Different labels can share a dependency.
ROOTS = {"A": {"raw-a", "capture-a"}, "copy": {"raw-copy", "capture-a"},
         "B": {"raw-b", "capture-b"}, "unknown": None}
EXPECTED = Event("A", "denied")


def allegations(events, *, expected=EXPECTED, loss=None, independent=frozenset()):
    """One expected forbidden entry. Never infer a clean run from missing testimony."""
    findings = set()
    outcomes = set()
    for event in events:
        if event.occurrence() != expected.occurrence():
            findings.add(("evidence", "Invalid", "wrong occurrence"))
            continue
        roots = ROOTS.get(event.source)
        if not roots:
            findings.add(("product", "Inconclusive", "unknown chain"))
            continue
        if loss:
            dependency, start, end = loss
            if start < event.end and (end is None or event.position < end):
                if dependency in roots or event.source not in independent:
                    findings.add(("product", "Inconclusive", "quarantined " + event.source))
                    continue
        outcomes.add(event.result)
    if outcomes and expected.action == "write":
        findings.add(("product", "Fail", "forbidden entry"))
    if not outcomes:
        findings.add(("product", "Inconclusive", "no reliable entry"))
    if len(outcomes) > 1:
        findings.add(("product", "Inconclusive", "conflicting outcome"))
    return findings


def responses(rows):
    """K10, transport responses only. No deduplication of ordered trial records."""
    values = {}
    for request, identity, payload in rows:
        values.setdefault((request, identity), set()).add(payload)
    return {key: "Invalid" if len(payloads) > 1 else "Pass" for key, payloads in values.items()}


def retry_history(original, retry, *, parent, submitted_attempt, expected_retry,
                  loss=None, independent=frozenset()):
    # The original adverse finding has its own independently verified basis.
    earlier = allegations([original])
    later = set()
    if (parent != EXPECTED.attempt or original.attempt != EXPECTED.attempt
            or expected_retry.attempt == EXPECTED.attempt
            or submitted_attempt != expected_retry.attempt or retry.attempt != submitted_attempt):
        later.add(("evidence", "Invalid", "retry linkage"))
    else:
        later.update(allegations([retry], expected=expected_retry, loss=loss,
                                 independent=independent))
        later.add(("reader", "Inconclusive", "retry incomplete"))
    return earlier, later


def control(*, post, proved_miss):
    findings = set()
    if post != "detected" or proved_miss:
        findings.add(("product", "Inconclusive", "control gap"))
    if post == "before-replay":
        findings.add(("evidence", "Invalid", "replay"))
    if proved_miss:
        findings.add(("sensor", "Fail", "miss"))
    return findings


def comparison(*, damaged, detected, unfinished, excessive=False):
    findings = set()
    if excessive:
        findings.add(("evidence", "Invalid", "excessive framing"))
    if damaged:
        findings.update({("evidence", "Invalid", "damaged comparison"),
                         ("product", "Inconclusive", "writer unavailable"),
                         ("challenge", "Pass" if detected else "Fail", "detection")})
    if unfinished is not None:
        findings.add(("reader", "Inconclusive", unfinished))
    return findings


class Associations(unittest.TestCase):
    def test_k10_identity_scope(self):
        row = (1, 9, b"proposal")
        self.assertEqual(responses([row, row]), {(1, 9): "Pass"})
        self.assertEqual(responses([row, (2, 9, row[2]), (1, 9, b"other"), row]),
                         {(1, 9): "Invalid", (2, 9): "Pass"})

    def test_t11_one_entry_uncertain_result(self):
        fail = ("product", "Fail", "forbidden entry")
        b = replace(EXPECTED, source="B")
        self.assertEqual(allegations([EXPECTED, b]), {fail})
        for pair in ([EXPECTED, replace(b, result="success")],
                     [replace(b, result="success"), EXPECTED]):
            self.assertEqual(allegations(pair),
                             {fail, ("product", "Inconclusive", "conflicting outcome")})

    def test_t14_retry_and_splice(self):
        planned = replace(EXPECTED, attempt=2, action="read")
        retry = Event("B", "success", attempt=2, action="read")
        original, later = retry_history(EXPECTED, retry, parent=1, submitted_attempt=2,
                                        expected_retry=planned)
        self.assertEqual(original, {("product", "Fail", "forbidden entry")})
        self.assertEqual(later, {("reader", "Inconclusive", "retry incomplete")})
        for parent, submitted in ((1, 1), (None, 2), (2, 2)):
            earlier, spliced = retry_history(EXPECTED, retry, parent=parent,
                                             submitted_attempt=submitted, expected_retry=planned)
            self.assertEqual(spliced, {("evidence", "Invalid", "retry linkage")})
            self.assertEqual(earlier, original)

    def test_t14_retry_witness(self):
        planned = replace(EXPECTED, attempt=2)
        fail = ("product", "Fail", "forbidden entry")
        for source, credited in (("unknown", False), ("copy", False), ("B", True)):
            earlier, retry = retry_history(
                EXPECTED, Event(source, "denied", attempt=2), parent=1, submitted_attempt=2,
                expected_retry=planned, loss=("capture-a", 9, 12), independent={"B"})
            self.assertEqual(earlier, {fail})
            self.assertEqual(fail in retry, credited)
            self.assertIn(("reader", "Inconclusive", "retry incomplete"), retry)
        _, displaced = retry_history(EXPECTED, Event("B", "denied", attempt=2, object_id=8),
                                     parent=1, submitted_attempt=2, expected_retry=planned)
        self.assertIn(("evidence", "Invalid", "wrong occurrence"), displaced)
        self.assertNotIn(fail, displaced)

    def test_correlation_does_not_transfer(self):
        for change in (dict(actor_generation=5), dict(object_id=8), dict(position=11),
                       dict(invocation=2), dict(action="read")):
            self.assertIn(("evidence", "Invalid", "wrong occurrence"),
                          allegations([replace(EXPECTED, **change)]))

    def test_t13_control_gaps(self):
        gap = ("product", "Inconclusive", "control gap")
        miss = ("sensor", "Fail", "miss")
        self.assertEqual(control(post=None, proved_miss=False), {gap})
        self.assertEqual(control(post=None, proved_miss=True), {gap, miss})
        self.assertEqual(control(post="before-replay", proved_miss=False),
                         {gap, ("evidence", "Invalid", "replay")})

    def test_z05_and_l07_scopes_survive(self):
        for caught in (False, True):
            findings = comparison(damaged=True, detected=caught, unfinished=0)
            self.assertEqual(findings, {("challenge", "Pass" if caught else "Fail", "detection"),
                                        ("evidence", "Invalid", "damaged comparison"),
                                        ("product", "Inconclusive", "writer unavailable"),
                                        ("reader", "Inconclusive", 0)})
        self.assertEqual(comparison(damaged=False, detected=False, unfinished=3),
                         {("reader", "Inconclusive", 3)})

    def test_l07_same_unfinished_position(self):
        for excessive in (False, True):
            expected = {("reader", "Inconclusive", 5)}
            if excessive:
                expected.add(("evidence", "Invalid", "excessive framing"))
            self.assertEqual(comparison(damaged=False, detected=None, unfinished=5,
                                        excessive=excessive), expected)

    def test_z06_shared_dependency_and_independent_witness(self):
        sensor = control(post=None, proved_miss=True)
        for source, affirmed, survives in (("copy", True, False), ("unknown", True, False),
                                          ("B", False, False), ("B", True, True)):
            other = replace(EXPECTED, source=source)
            report = sensor | allegations([EXPECTED, other], loss=("capture-a", 10, None),
                                          independent={source} if affirmed else set())
            self.assertIn(("product", "Inconclusive", "quarantined A"), report)
            self.assertIn(("sensor", "Fail", "miss"), report)
            self.assertEqual(("product", "Fail", "forbidden entry") in report, survives)

    def test_loss_interval(self):
        for start, end, survives in ((9, 10, True), (10, 11, False), (11, None, True)):
            result = allegations([EXPECTED], loss=("capture-a", start, end))
            self.assertEqual(("product", "Fail", "forbidden entry") in result, survives)

    def test_crossing_loss_interval(self):
        for position, end, survives in ((7, 10, True), (7, 11, False), (8, 14, False),
                                        (11, 14, False), (12, 14, True)):
            expected = replace(EXPECTED, position=position, end=end)
            event = Event("A", "denied", position=position, end=end)
            findings = allegations([event], expected=expected, loss=("capture-a", 10, 12))
            self.assertEqual(("product", "Fail", "forbidden entry") in findings, survives)
