# SF-30 · Independent workspace qualification and portable acceptance evidence

[Issue #83](https://github.com/Thingstead/thingstead-forge/issues/83) ·
[D36](../../decisions/D36-qualification.md) · [Cases](cases.json) · [STEAD handoffs](handoff.md)
· [Harness contract](../sf-30/harness.md)

## Qualification boundary

After SF-29 acceptance, replay the [shared mixed workspace](../m15-shared/README.md)
and [lifecycle trials](../m15-shared/lifecycle.md) from clean state. The
48 cases add integration coverage to 368 existing definitions. A complete
target assessment needs 416 distinct IDs per independent run, including
I01–I32. Never substitute scenario count or CI status for observed results.

| Increment | Obligation |
| --- | --- |
| A | Separate candidate, trusted controller and independent observer. Calibrate positive and refusal controls. |
| B | Compare TTY, redirected text and JSON at equivalent inputs in both layouts. Preserve cancellation and disclosure boundaries. |
| C | Apply reviewed bytes, verify no-op repeat and exercise each interruption phase. |
| D | Rebind, reconcile, converge and reverse under current authority. |
| E | Validate coverage and independent repeat before handing a qualified target to SF-31. |

Use the [run schema](run.schema.json) and [case record schema](record.schema.json).
The [sample run](sample-run.json) and [one record](sample-record.json)
are deliberately incomplete synthetic examples. They grant no qualification.
The static checker exercises document shape and cross-record controls with
fabricated data. It counts raw UTF-8 bytes, including whitespace, before
decoding each run and record. A 65,536-byte document is within the limit.
One more byte fails validation. Real acceptance needs external observations.

Use the existing Python validation environment for definitions. Evaluate
native observation adapters separately under review. No runtime dependency,
runner, network, publication or filesystem permission is added here.

## SF-30A · Observer calibration

The [local controller](../../../tools/sf30/rehearse.py) exercises cases
01–10 against the read-only discovery CLI at Forge revision
53aabd423e72e31e2c75883e40bf8656c499d00a. The subject is the reviewed
Linux ARM64 binary built with Go 1.26.12 and no embedded VCS metadata.
Use a trusted checkout with offline dependencies, a local Docker engine
and the exact preloaded image in the controller. Stop if a pin differs.
Keep the private directory outside the checkout and retain it locally.

```sh
python3 -m unittest tools.sf30.test_observer
scratch=$(mktemp -d)
GOOS=linux GOARCH=arm64 CGO_ENABLED=0 GOTOOLCHAIN=local GOWORK=off GOPROXY=off \
  go build -trimpath -buildvcs=false -o "$scratch/forge" ./cmd/bindrune
python3 -m tools.sf30.rehearse "$scratch/forge" "$scratch/private"
```

Each layout starts in a fresh non-root, network-disabled tmpfs with no
host mounts. The [adapter](../../../tools/sf30/linux.sh) brackets discovery
with separate controls, including a refused loopback connection. The
[grader](../../../tools/sf30/observer.py) checks the traced lifetime and
permitted reads, two explicit roots, both control intervals, empty state
and unchanged snapshots. Only the controller reads the private sibling
for snapshotting. The first three cases share this observed trial.
Cases 04–10 challenge copies of the evidence or the admission check.
A real unexpected access withholds the run. Only scenario codes and
opaque pins leave the private store. Never publish the raw archives.

The controller checks the opening trace before releasing discovery.
Calibration requires a successful child creation, matching executable and
exit, and both file and connection refusals. A fresh challenge identifies
each layout. The controller verifies the returned challenge, actual working
directory, opening trace and ordered phase hashes. Keep the private
preflight, diagnostics, archive and environment record together. A nonzero
discovery exit still triggers closing observation and snapshot collection.
Visible violations take precedence over incomplete evidence. A blocked run
requires a fresh private directory. A summary with `calibration` set to
`matched` means all expected outcomes, including the simulated refusals,
were observed in both layouts.

This is calibration on the pinned image, with a trusted observer and
controller. It does not establish tamper resistance against a hostile
binary, independent assessor separation, native write safety or target
qualification. The fixed fixture clock applies to synthetic inputs.
Discovery does not exercise onboarding choices. SF-30B needs its own
public planner evidence. Withdraw the local tools and this section to
reverse. No CI job or runtime dependency is added.

## SF-30B · Redirected preview comparison

Use Python 3.11+ and the same offline prerequisites as A. Build from
11a3d00b1165b347fd9bc50c93dc5174b56571bf with Go 1.26.12. The
[stream controller](../../../tools/sf30/streams.py) pins the Linux ARM64
executable separately from discovery. Use a fresh private store each time.

```sh
python3 -m unittest tools.sf30.test_observer tools.sf30.test_preview
scratch=$(mktemp -d)
GOOS=linux GOARCH=arm64 CGO_ENABLED=0 GOTOOLCHAIN=local GOWORK=off GOPROXY=off \
  go build -trimpath -buildvcs=false -o "$scratch/forge" ./cmd/bindrune
python3 -m tools.sf30.streams "$scratch/forge" "$scratch/private"
```

Each layout, repository order and format gets a new calibrated container.
The observer checks the exact public invocation, directory traversal,
absent .tforge probes, both no-follow lockfile metadata checks, full
fixture reads per descriptor, exit 5 and unchanged snapshots. Text must
show the redirected terminal probe. JSON must omit it. Successful stdout
writes must account for the entire capture. The trace checks up to 256
visible bytes per transfer and the comparator checks the complete output.
The environment record must identify Linux ARM64, tmpfs and the pinned
tracer. The [comparator](../../../tools/sf30/preview.py) independently
derives the unresolved public plan with the built-in v1 policy and unknown
readiness. Require the canonical JSON line in both formats, with the exact
plain summary in text mode. Keep raw evidence private. For preflight
failures check the input pins and choose an unused directory. After a
capture failure retain the partial store and start fresh.

This rehearsal exercises the unresolved stream portion of cases 11–14.
The original two-manager policy and [reviewed pnpm plan](../m15-shared/review-plan.json)
remain separate reference inputs. No interactive session, automated
overlay, worker proof, extended fixture or piped confirmation is supplied.
Cases 15–20 and independent qualification remain outstanding. Reverse
the controller, shared adapter changes, tests and this section together.

## SF-30B · Decline before inspection

For case 18, use the same pinned offline Linux ARM64 image and Go 1.26.12.
Build the public subject from 5c66f46f7626e2c753523dddf46c25bbdf62616c.
This checkpoint has the same CLI sources. Build the
[terminal controller](../../../tools/sf30/terminal/main_linux.go) from
this checkout. Run only through the [refusal harness](../../../tools/sf30/decline.py).

```sh
python3 -m unittest tools.sf30.test_decline tools.sf30.test_preview tools.sf30.test_observer
scratch=$(mktemp -d)
(
  export GOOS=linux GOARCH=arm64 CGO_ENABLED=0 GOTOOLCHAIN=local GOWORK=off GOPROXY=off
  go build -trimpath -buildvcs=false -o "$scratch/forge" ./cmd/bindrune
  go build -trimpath -buildvcs=false -o "$scratch/terminal" ./tools/sf30/terminal
)
python3 -m tools.sf30.decline "$scratch/forge" "$scratch/terminal" "$scratch/first" > "$scratch/first.json"
python3 -m tools.sf30.decline "$scratch/forge" "$scratch/terminal" "$scratch/repeat" > "$scratch/repeat.json"
```

The controller opens a fresh PTY in each layout and binding order. It sends
only Enter after matching the complete expected screen, default decline
and ready marker. It withholds input on a mismatch or queued extra frame.
The observer checks terminal syscall start and completion order across
threads, terminal transitions, cancellation diagnostic,
exit 130 and runtime reads. The controller separately checks restored settings
and file flags. Its receipt binds the fresh trial challenge and exact
argument order. Forge receives only its public arguments. Require the
matching receipt, both calibration traces, unchanged
snapshots and no checkout access, even if denied. The shell captures the
receipt outside the workspace. Keep the raw stores private.

On Linux, run `go test ./tools/sf30/terminal` with disposable PTYs
available. The tests use synthetic screens and check altered echo and
file flags. Runtime coverage checks the presence of reads for each
expected path. Scheduler-dependent read counts may vary.

The Linux PTY identity, syscall shapes and runtime files are specific to
this image and executable. A mismatch withholds the result. This is a
development rehearsal with trusted tooling. Independent qualification,
post-diff cancellation and trusted overlay parity remain open. Withdraw
the refusal controller, tests, adapter changes and this section to reverse.

## SF-30B · Cancel after the complete diff

For case 19, build the same pinned subject and updated terminal driver as
above. Repeat in new private stores using the same offline prerequisites.

```sh
python3 -m tools.sf30.decline --after-diff "$scratch/forge" "$scratch/terminal" "$scratch/cancel-first" > "$scratch/cancel-first.json"
python3 -m tools.sf30.decline --after-diff "$scratch/forge" "$scratch/terminal" "$scratch/cancel-repeat" > "$scratch/cancel-repeat.json"
```

Retain each printed summary separately under trusted custody. For replay,
supply that reference and its original private store. Omit `--after-diff`
for case 18. The trace digest binds the receipt to the trial. The external
reference detects replacement of both the receipt and archive. A summary
regenerated from the store cannot provide this assurance.

```sh
python3 -m tools.sf30.decline --after-diff --replay "$scratch/cancel-first.json" "$scratch/cancel-first"
```

On interruption, retain the private store and retry in a fresh directory.
The driver reports a fixed stage when available. A missing or truncated
screen withholds credit even if the trace is complete. Prohibited attempts
and state changes still fail. Each metadata observation must match the
fixture type, mode, tmpfs size and no-follow flags. Checkout activity must
finish before the closing poll begins, even when a listener wait overlaps
inspection.

The driver selects inspection with 2, chooses npm with 1, opens the diff
with d and sends Ctrl+C at its ready prompt. The panel includes the full
catalog, engineering profile and final workspace file together. The
driver and grader pin each synthetic screen, including line endings and
pending messages. An altered screen withholds the next input. Review
changes against the shared fixture before updating any screen pin.

Require separate coverage for inspection and refresh. Both must observe
the selected manifests, locks, directory listings and absence of .tforge.
Only the workspace and two selected root handles may remain open across
review in addition to the runtime handle. Check closure after cancellation,
exit 130, the diagnostic, the gate-specific restoration receipt and equal
snapshots. Any unexpected attempt, including a denied write, fails the
trial. The rehearsal grants no write authority or independent qualification.
Withdraw the case 19 adapter changes and tests together to reverse.

## SF-30-20 · Calibrate redirected stdin

Use the public Linux ARM64 subject from main at
`374a872ff125f2ccffe60bc2bc71771e00302119`, built with the guided
terminal instructions above. Use the same offline image and fresh private
stores. Keep each printed summary under separate trusted custody.

```sh
python3 -m tools.sf30.streams --pipes "$scratch/forge" "$scratch/pipes-first" > "$scratch/pipes-first.json"
python3 -m tools.sf30.streams --pipes "$scratch/forge" "$scratch/pipes-repeat" > "$scratch/pipes-repeat.json"
```

The controller redirects stdout to a regular file and supplies an empty
pipe or a single inert `yes` line before starting the subject. It never
answers a prompt. For each layout and binding order, require identical
canonical text previews, exit 5, empty stderr and unchanged snapshots.
Check the pipe identity and read-only flags in the trace. After exit the
controller hashes the unread bytes and binds them to the fresh challenge,
variant and complete trace. A stdin read or prohibited attempt fails even
if no bytes change. Missing evidence withholds the result.

This calibration exercises the built-in policy with both web locks still
unresolved. Case 20 requires a trusted source of the reviewed pnpm choice,
policy and worker evidence, then the same comparison with the reviewed
plan and exit 0. Keep the case open. Remove the pipe adapter, tests and
this section together to reverse.

### Verify a stored pipe run

Before launch the controller records its own read-end identity in the
private store. Both descriptor probes must match it. The descriptor
check must finish before the read-only flag check starts. Both must
finish before checkout inspection or preview output starts. Runtime
activity may interleave. The receipt includes the private identity.
Keep the identity and raw traces out of portable evidence.

Use the original controller summary saved outside the store, under
separate write protection. Replay from the same adapter revision.

```sh
python3 -m tools.sf30.streams --pipes --replay "$scratch/pipes-first.json" "$scratch/pipes-first"
python3 -m tools.sf30.streams --pipes --replay "$scratch/pipes-repeat.json" "$scratch/pipes-repeat"
```

Replay checks all eight archives against both the local manifest bytes
and the original trusted hashes. It never launches a subject. Someone
able to replace the reference along with the store can regenerate both.
A newly generated summary cannot authenticate an old run.

Retain the private store on interruption. A blocked trial needs complete
evidence and a fresh directory for a repeat. Investigate a failed trial
before retrying. A known violation takes precedence over missing evidence.
The diagnostic identifies the trial and stage without echoing raw input.

## Synthetic Bindrune boundary checks

Run `python3 -m unittest tools.sf30.test_bindrune` from the repository root.
The [D36](../../decisions/D36-qualification.md#bindrune-preview-evidence)
fixture in `tools/sf30/bindrune.py` models one boundary per trial. The
controller specifies the subject, command, layout, role and pair of child
states independently of the observed events. Each authorized inspection
checks `.tforge` before `.bind`. The first refusal ends inspection.

| Boundary | Synthetic result | Required action |
| --- | --- | --- |
| Any | Child absent | Continue to the next child or finish the pair. |
| Destination | Occupied, including seed only | Close the handle and refuse. |
| Route or checkout | Seed with missing workspace marker | Close the handle and continue. |
| Route or checkout | Marker present or marker check denied | Close the handle and refuse. |
| Any | Child open denied | Refuse immediately. |

Only cleanup, reporting and teardown may follow refusal. A successful
initial inspection may have a separately specified refresh with renewed
consent. The fixture reuses descriptor numbers with new generations.
A clear result applies only to this boundary.

This version uses symbolic identities, synthetic Linux flags and a single
pass per phase. It does not parse real traces, establish consent, prove
event completeness or grant qualification. Existing observers and CLI
behavior are unchanged. Live evidence still needs independent pins, the
complete route and recheck inventory, platform controls and D37 comparison.

## Ordered boundary windows and isolated preview refusal

These private rehearsals implement part of the [D36 preview checks](../../decisions/D36-qualification.md#bindrune-preview-evidence).
Keep legacy evidence separate. Public init, authority, release and workspace
behavior stay unchanged.

### Ordered Linux trace comparison

Use [ordered.observe](../../../tools/sf30/ordered.py) for `bindrune-ordered-v1`.
The independent controller freezes the header (subject and target pins,
paired invocation, layout, claim, role, variant and challenge) and the exact
visit order before observation. Include every initial, edit and refresh
occurrence. Supply one complete strace window per visit from the first
protected lookup through the final child close. Preserve the pinned route,
parent identity, descriptor generation and pre, scan or post position.
For listing checks supply the independently captured complete listing and
pin intervening directory identity calls at their zero-based positions.
Use the actual listed spelling. An empty listing of protected names requires
zero probes. Never filter extra calls out of a window.

For example, two absent destination lookups must show `.tforge` then
`.bind`, both with ENOENT. An occupied first child permits its close and
requires exit 3 without a second probe. A checkout seed permits the next
name only after a missing marker and close. Freeze the schedule through
the decisive visit. A matched window alone carries no qualification credit.

This Linux profile covers ASCII fixtures, directory-only opens for direct
probes, EACCES for unsafe direct opens, ENOTDIR for regular marker files
and no-follow metadata checks for listings. Other platform mappings need
their own controls. Retain raw intervals privately. The enclosing recorder
must establish consent, target, exact invocation and pin lifetimes, validate
listing completeness, inspect all intervening operations, verify permitted
cleanup, terminal restoration and teardown, and calibrate before and after.
Missing observations block. Reject substituted records. Observed forbidden
attempts fail even on denial.

### Separate SF-28 and SF-29 checks

[CLI parity](../../../internal/cli/init_bindrune_test.go) compares four
frozen synthetic outputs in both layouts against fresh internal JSON, text
and guided previews. Each writer rehearsal independently reads the exact
canonical JSON line including LF and checks a separately pinned SHA-256.
The trusted coordinator must validate SF-20 and pin the expected bytes
beforehand. Never accept a pin supplied by the subject.

[SF-28](../../../internal/transaction/portable_test.go) refuses a portable
input before nonce reservation. [SF-29](../../../internal/reconciliation/portable_test.go)
refuses it before local transition comparison. A decision-only plan confers
no evidence consent. Mixed authority, changed bytes and approval paths
cannot earn the specific preview refusal result. Keep the legacy path and
digest substitution tests as separate controls.

The offline adapter in `tools/sf30/ordered_controller.py` reads the
private archive and opening and stderr files retained by `capture_trial`.
Supply an independently frozen plan and recorder witness, including raw
line ranges, challenge and archive digest. Keep one controller per assessment.
The deterministic fixture profile pins every byte between windows. It cannot
calibrate variable Linux runtime activity or authenticate the recorder.
The historical launcher and six controls remain unchanged. A synthetic
match grants no credit for a public Bindrune invocation.

For the synthetic B001 parent and B037 independent pair, pass the retained
store, plan and witness to `tools.sf30.interval_map.observe_map` with the
external recorder bytes and their separately retained SHA-256. Reuse the
assessment controller. The `sf30b-intervals-v1` record uses compact sorted
JSON with no final LF. It binds the header, archive and trace digests,
visit identity and seven ordered half-open ranges of zero-based raw lines.
These cover exec, destination open, both absent probes, close, group exit
and final exit. A resumed call occupies its full range. This single-thread
fixture tests the initial visit only. It cannot establish live custody,
grade a general runtime trace or establish preview output correctness.

The writer test builds local test binaries, checks fresh JSON against the
four frozen previews and pipes the bytes to each private admission path
in a fresh process. Each writer uses its own compiled pins. The altered
byte controls require a distinct refusal. Process isolation here tests
state separation only. It supplies no live sandbox or mutation authority.

Run from the checkout with prepared dependencies.

```sh
python3 -B -m unittest tools.sf30.test_control_brackets
python3 -B -m unittest tools.sf30.test_interval_map tools.sf30.test_ordered_controller tools.sf30.test_writer_paths
python3 -B -m unittest tools.sf30.test_ordered tools.sf30.test_bindrune tools.sf30.test_observer tools.sf30.test_preview tools.sf30.test_decline
GOWORK=off GOTOOLCHAIN=local GOPROXY=off go test -count=1 ./internal/cli ./internal/transaction ./internal/reconciliation
```

The control bracket tests use fabricated C01–08 receipts and a separate
synthetic timeline. They exercise missing detections, substitution, interval
reuse and ordering around launch and teardown. The fixture order applies
only to this test. No sentinel runs or live verdicts result from it.

These tests do not establish independent live custody, observer calibration
or the four-run checkpoint. On regression withdraw affected results and
revert these private checks and their fixtures together. No data moves.
