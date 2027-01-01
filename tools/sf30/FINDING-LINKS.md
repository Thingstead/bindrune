# SF-30B · Which observations can support the same finding?

**Bindrune review proposal, synthetic examples only.** The [D36 decision](../../docs/decisions/D36-qualification.md), [harness verdicts](../../docs/bootstrap/sf-30/harness.md#verdict-rules) and existing evidence versions govern. No new portable record, grader or target. The [pending amendment](https://github.com/Thingstead/bindrune/issues/198) has no effect here.

Two observers can repeat the same allegation after reading one damaged stream. A second label, signature, host or later seal alone cannot restore missing coverage. Conversely, a damaged control cannot erase a forbidden action established independently. The unit of comparison is one occurrence of one predicate under a specified claim.

## Proposed association rules

1. An independent preparer enumerates the expected claim, role, target, revision, run, attempt, invocation, interval and occurrence before reading outcomes. For an operation, bind actor generation, object identity, causal position and action separately from its reported result. Unknown correspondence blocks attribution. Never infer identity from equal bytes or timestamps.
2. For each observation record its original, transformation chain, source epochs, effective administrators, calibration dependencies, channel, protected store and interval. Establish the complete dependency set outside the submitted evidence. Require independent review of both separation and coverage. Missing links withhold reliance. Cycles, substituted references and forged completeness invalidate the affected comparison.
3. Propagate a failed dependency through every derived observation for the affected interval, starting at the last trusted marker. Include crossing events. Unknown end means through drain. Shared upstream capture can compromise both observers. Preserve affected allegations for diagnosis. Credit a separate witness only with continuous coverage, affirmative independence evidence and no dependence on the affected chain. Shared reviewed code alone need not imply a shared observation session.
4. Distinguish submission integrity, sensor behavior, product behavior, reader completion and challenge detection. Keep every reason and affected key. Within a scope prefer Fail, then Invalid, then Inconclusive, then Pass only for the tested predicate. No aggregate pass. Reject invalid bundles before grading their contents. A separate verified source may independently prove an adverse fact. Inconclusive leaves the dependent claim blocked. Never release a partial trial.
5. Keep one fact for a byte-identical retransmission of the same authenticated response within its request scope. A duplicate required position in a sealed ordered list is still invalid. A conflicting reuse invalidates the response identity. Preserve linked retries as distinct attempts with new keys. Never splice visits or carry clean credit across attempts.

## Paired histories for joint review

These proposed outcomes precede the local regression examples. They are visible to the implementer and do not count as blind adjudication. Varde V4d provides comparison vocabulary only. Its engine and fixtures are outside this change.

| History | Change one fact | Expected consequence |
|---|---|---|
| K10 | Same request and response identity, same payload vs different payload | One idempotent fact vs Invalid evidence. Equal payload under a different occurrence remains separate. |
| T11 | Two reliable observations of one entry agree on denial vs one reports success | One entry either way. In the second case outcome is Inconclusive. A prohibited entry fails in both, even on denial. |
| T14 | Fresh retry linked to a witnessed write vs mixed attempts presented as one | Original Fail survives both. Reject splicing separately. No retry cures a failure. |
| T13 | Missing post C06 vs independently proved miss vs replay of before C06 | Product blocked in all. Sensor fails only with proof. Replay invalidates the receipt. |
| Z05 | Invalid writer comparison detected vs missed by independent challenge | Invalid submission and unavailable writer inference persist. Only the challenge changes from Pass to Fail. |
| Z06 | Failed bracket and second report sharing its capture vs independently corroborated report | Keep sensor Fail and the first allegation quarantined. Only corroboration establishes product Fail. |
| L07 | Local reader stops vs proves excessive framing | Preserve first unfinished position. Block unread dependencies. A demonstrated format violation independently invalidates that submission. |

## Limits and questions

The [test-only examples](test_finding_links.py) abbreviate the already fixed context with integer slots, labels and closed dependency sets. Separation and custody are stipulated synthetic facts. They cannot be inferred or authenticated by these tests. Run `uv run --frozen python -B -m unittest tools.sf30.test_finding_links`. Withdraw this note and the tests together.

For joint review, require two reviewers to reconstruct eligible witnesses and gaps from the histories independently. Decide who can attest complete dependencies, how to bound unknown loss intervals, and whether the distinction between a damaged comparison and an unavailable product inference needs explicit text in #198. Keep the existing 64 KiB rule, public/trusted separation, four runs, independent custody and controls. Retain SF-28 exclusion of reservation entry and SF-29 exclusion of local inspection. A receipt cannot prove consumption. No writer access, live observation, qualification, acceptance or SF-30C progression.

## Retained pair rehearsal

Run `uv run --frozen python -B -m unittest tools.sf30.test_interval_map.EvidenceChain`.
The test binds separate before/after C01–08 schedules to B001 and B037 by
header, archive and interval-map pins. Recorder timeline offsets are separate
from trace line offsets. A shared controller rejects reuse. Crossed submissions
keep the control comparison separate from the ordered observation. Missing
teardown evidence and calibration both block reliance.

In the fixed denied-write example the controller detects the attempt before
map comparison. A missing post-control leaves a gap. A copy sharing the
damaged source cannot corroborate the allegation. A separately stipulated
matching witness preserves the adverse finding, with the gap still present.
This test assumes the occurrence mapping and independence. It establishes
neither calibration nor real custody. No aggregate verdict, portable format,
writer execution or change to D36 follows. Withdraw the test class and this
section and restore the fixture methods to IntervalTests.
