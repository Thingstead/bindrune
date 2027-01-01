# SF-08B · Linux controller specification for offline review

**Proposal · Synthetic evidence only · Qualification blocked.** This covers
the disposable S05–S07 path in the [case inventory](../../docs/bootstrap/sf-08/cases.json)
and [contributor contract](CONTRIBUTOR.md). The [evidence schema](linux-evidence.schema.json)
and [conformance tests](test_linux_evidence.py) exercise a proposed private
format. No Linux adapter, launch path or operational evidence reader is installed.

## Admission and control

Use native Linux AMD64, Go 1.26.12 and CGO_ENABLED=0. Require independent
host, CPU, OS, toolchain and prerequisite identities. A cross-build or the
earlier Darwin simulation supplies no Linux evidence. The maintainer pins
revision, v1alpha2 policy, recipe, both source sizes and SHA-256 identities,
all managed and member pins, vendor inventory and expected package set.
Check the immutable SF-08A bytes and reference together before bounded
extraction. Carry forward unresolved observations. Keep S08 and clean
runtime verification separate.

The independent operator owns the supervisor, isolation policy, observer,
calibration fixtures, quotas and evidence channel. Before any subject
instruction, isolate an unprivileged job from external and loopback
networks and apply inherited restrictions across forks and execs. Deny
IPv4, IPv6, datagrams, raw sockets, DNS, proxy and resolver delegation,
inherited handles and indirect service or asynchronous routes. Inventory
essential local IPC and prove it cannot relay requests. Require a Git-free
read-only tree and toolchain, pristine private scratch and the exact
[Job environment](contributor.py). No credentials, installed Bindrune,
ambient caches or command fallback. The historical [source guard](source_guard.c)
alone cannot establish independent detection or registry intent.

Observe before filtering and before denial. Correlate every entry with
its disposition by lifetime identity, including helpers, descendants,
caught failures and delayed work. Count network-capable socket creation,
resolution, connect, send and delegated requests at entry. Count dependency
fetches and observe transient module-cache writes independently. Unknown
attribution, inaccessible paths or pre-observation failures block the run.
Any subject attempt fails even if denied. Preserve violations alongside
loss, never infer a zero from silence.

Bracket each phase with separate disposable controls under unchanged
restrictions. Require quiet, denied socket and connect, a child handling
denial, and a uniquely attributable synthetic registry dispatch followed
by denial and no delivery. Bind the inert request to its exact dispatch
and denied transport using the same lifetime and side-specific token.
No real registry, DNS lookup, listener or delivery is allowed. A socket
signal alone cannot identify a registry request. If an earlier restriction
prevents reaching a control, stop. Never relax it for calibration.

## Ordered handoff

| Phase | Required evidence under one fresh lease per phase |
| --- | --- |
| missing | Remove only the vendored MCP SDK package on a separate copy. Require exit 1, the exact S07 vendor diagnostic, empty stdout and no output file. |
| build | Fresh intact extraction and absent caches. Require the S06 vendor build, exit 0, empty streams, native output digest and guarded Go metadata for those bytes. Never launch the binary. |
| test | Another intact extraction and absent caches. Require the uncached S06 test command, exit 0, empty stderr and exact independent package inventory. |

Require unchanged staged inputs and zero subject activity in every phase.
Issue a single-use lease after preflight. Recheck the job at consumption.
Revoke abandoned leases on expiry or disconnect. Keep denial through
quiescence and event drain, including metadata inspection. Reconcile
producer counts before filtering, retained events, loss, survivors and
post-controls. Fail closed on drift, missing calibration, timeout, overflow,
restart, incomplete drain or cleanup uncertainty. Stop subsequent launches,
contain survivors, preserve the failure prefix and start any retry from
fresh inputs and identities. A failure before a record can be sealed leaves
an incomplete log. Never synthesize missing observations.

## Evidence and independent reading

The operator must retain originals and failures in authenticated append-only
custody outside scratch. A separate reader obtains an authenticated ordered
checkpoint directly from that authority and compares it with independent
attempt and input expectations. The job cannot write, truncate or select
the checkpoint. Preserve custody through disposal. Retain protected raw
streams, observer originals, policies and identities separately from shared
summaries. No retention authority is granted here.

The v1 simulation uses one closed JSON object per record. Encode compact
sorted-key ASCII JSON with no newline, duplicate keys, floats or extensions.
Hash the exact bytes with SHA-256 in lowercase hex. Allow at most 4096
bytes per record and seven records (28,672 bytes excluding the checkpoint
and originals). These are fixture bounds only. Sequence starts at zero,
previous starts null and then names the immediately preceding digest.
Every record binds the same attempt and context. Only simulated=true
and eligible=false are representable.

| Record | Reader checks |
| --- | --- |
| Preflight receipt | Match target, plan context, exact job identity, fresh 24-byte challenge, isolation, inheritance and before controls. Guard.observer would identify this receipt. |
| Phase seal | Match the preflight digest, phase and challenge. Reconcile the subject transcript, counts, exit, result identity, drain and after controls. Keep the preflight reference immutable. |
| Attempt closure | Require three ordered pairs, their exact seal digests, summary binding, successful grading and disposal. An aborted closure may reference a shorter prefix and always blocks reliance. |

The [fixture](test_linux_evidence.py) defines the precise toy inputs.
Its context and job pins stand in for approved originals. Result pins
represent stream, output and grading expectations. The summary hashes the
ordered array of attempt, context, seal list and expected result map.
Control tokens hash the challenge, side and inert request label as an array.
Dispatch, denial and no-delivery observations each carry that request
token and the expected client lifetime derived from challenge, side and
the registry-client label. A separate cacheWrites count and cache-write
event expose transient activity even with zero downloads. Either fails
reconciliation. Events are symbolic and the build trace includes metadata
before drain.
The schema admits failed observations for preservation. The reader checks
links, semantics and limits separately. Only a complete matching simulation
returns an ineligible result.

The immutable tuple and separate checkpoint argument model operator custody
in one process. A Boolean models authentication. Neither provides real
authentication, durable replay prevention, completeness proof or independent
execution. The reader assumes a freshly assigned expected attempt. Real
custody must reject spent IDs and challenges across attempts, including
aborts. No simulation record can be upgraded to operational evidence.

## Offline checks and reversal

    uv run --offline --frozen python -m unittest tools.sf08.test_linux_evidence

Review the Linux observation mechanism and registry witness, evidence
authentication and reader independence, retention and numeric resource
budgets before operational work. Require separate authorization for any
deployment or rehearsal. To withdraw, remove this specification, its
schema and its test module together. The existing missing-controller
refusal, prior tests, release authority and qualification gates remain intact.
