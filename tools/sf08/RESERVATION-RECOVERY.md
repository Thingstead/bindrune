# SF-08B · Disposable pre-launch reservations and recovery

**Synthetic engineering only. Qualification remains blocked.** The
[reservation fixture](reservation_fixture.py) extends the
[checkpoint design](OPERATIONAL-EVIDENCE.md) in a separate temporary
journal. It has no controller, execution capability, real credentials,
retention authority or connection to the contributor path. The word
authorized below describes a simulated state only.

## State and evidence

One journal models one serial verification lane. Each event signs the
synthetic version, eligibility flags, sequence, previous event digest,
Linux context, public key identity, action, attempt, session identifier
and payload. Use the existing disposable Ed25519 helper with the additional
reservation/synthetic-v1 domain and a trailing zero byte. The reader takes
an independent expected head and key schedule, verifies every event and
reconstructs all spent IDs. Test sessions use a random in-memory identity.
The identity digest models continuity within a trusted process. It cannot
authenticate an independent operator.

| Transition | Rule |
| --- | --- |
| reserved | Check capacity and serial admission. Atomically consume the attempt and three distinct phase challenges before any preflight. |
| preflight | Require the expected challenge and exact synthetic receipt including calibration and job pins. |
| authorized | Bind the immediately preceding receipt digest once. No executable is launched. |
| sealed | Require the matching synthetic seal including the after controls and drain. Repeat the three phase transitions in missing, build, test order. |
| closed | Verify the signed checkpoint over retained originals and closure, the prior completed checkpoint and the provisional budget. |
| aborted | Retain the signed prefix and reason. A new attempt must use fresh IDs. Never resume a partial attempt. |

The fixture intentionally accepts only the deterministic
[Linux trace](test_linux_evidence.py). Its public challenges make tests
repeatable. They carry no operational freshness. A failed active phase
submission by its owner appends a signed failure and reports the new head.
Keep up to 4096 characters of synthetic failure input when the whole input
fits. For larger input keep only its event digest. Digest-only failure
records cannot establish completeness. An unencodable submission leaves
a fixed failure marker. Unauthenticated or stale writers
cannot advance the journal. A signing or storage outage can prevent abort
recording. Keep the existing reservation blocked in that case.

## Recovery and key changes

Use one immediate SQLite transaction per transition, compare the expected
head under the write lock, verify one exact persisted event and return the
new head only after commit.
A transaction interrupted before commit confers no rights. Reopening
the only copy of an interrupted session with a new identity permits an
abort and preserves the spent IDs, including challenges for unstarted phases.
A stale head, missing journal or damaged history blocks progress. If a commit
outlives its acknowledgement, independently reconcile the retained head
before recording an abort. Never infer a head from an untrusted writer.
Timeout and revocation are explicit abort reasons. No clock or watchdog runs.

The fixture models rotation by an externally pinned first sequence per key.
A revocation cutoff is exclusive. Verify earlier history with its original
key. At or beyond the cutoff require an authorized successor. A retroactive
cutoff invalidating history blocks the lane pending independent review.
An annual rotation schedule remains provisional. Mapping dates to trusted
sequences and preventing stale trust snapshots require a separate authority.
The event chain includes aborts. The nested checkpoint chain covers completed
attempts only. The original checkpoint-intake simulation remains separate.

## Provisional retention and capacity

Compute review dates only. Use 90 days for successful originals, 180 for
failed originals, two calendar years for summaries and two years after a
known release end for release records. Defer a February 29 anniversary to
March 1 when necessary. Holds and unknown release ends block disposition.
No deletion follows. Preserve spent IDs and historical verification material
independently of any future original-evidence expiry.

Capacity uses a supplied logical allocation, retained bytes and 2 GiB per
new attempt. The fixture defaults to one empty 2 GiB slot. Recompute retained
bytes externally before each reservation. Inside the attempt cap reserve
11 × (32768 + 64) = 361152 bytes for the maximum signed journal including
closure or abort. Keep the earlier checkpoint, originals and stream charges
as well. Physical database overhead, durable failure capacity and concurrent
lanes across hosts remain unmeasured. No production limits are approved.

## Linux feasibility and next decisions

The [Linux coverage matrix](OPERATIONAL-EVIDENCE.md#linux-observation-feasibility)
still applies. Require independent proof that external denial and observation
are armed before lease consumption, that caught and delegated requests are
visible before denial, and that the registry dispatch and denial belong to
the same lifetime. Block if controls cannot be reached under identical
restrictions, producer accounting is incomplete, or pending work can outlive
the drain. After a crash an operator must preserve containment and establish
quiescence before another admission. A signed abort alone cannot prove this.

Resolve independent head publication and recovery, clock and lease authority,
key provisioning and revocation distribution, capacity measurement and
retention ownership before any operational work. Kernel observation,
independent custody and native Linux behavior remain unverified.

## Offline reproduction and reversal

The [tests](test_reservation_fixture.py) use the existing disposable signing
fixtures and synthetic records. They simulate crashes by dropping session
state and injecting transaction failure. They exercise no host outage.

    uv run --offline --frozen python -m unittest tools.sf08.test_reservation_fixture

Withdraw this document, the reservation fixture and its test module together.
No existing code or evidence needs migration.
