# SF-20 · Initialize an existing workspace

[Issue #73](https://github.com/Thingstead/thingstead-forge/issues/73) ·
[D26](../../decisions/D26-workspace-adoption.md) · [M1.5](../M1.5.md)
· [CLI](cli.md) · [Ownership and migration](ownership.md) · [Handoffs](handoff.md)

**Read-only preview from source.** On macOS and Linux, supply an existing
destination without .tforge, a name and explicit repository bindings.
With standard input and output on the same terminal, text mode starts
guided review. JSON and redirected text stay noninteractive and consume
no reply. Bare init still requires explicit inputs. Existing discover,
explain, recall and MCP queries are unchanged.

## Bindrune preview development

The [Bindrune preview specification](ownership.md#bindrune-preview-specification)
is exercised with synthetic inputs only. Internal tests compose a
`factory/v1alpha2` AdoptionPlan with `.bind/` paths or an empty change list
when choices remain unresolved. Catalog, Profile and Workspace bytes stay
at `factory/v1alpha1`. Both public commands still use the legacy preview.
Do not move existing data or assume that `init` detects `.bind/` collisions.

In synthetic parent and independent layouts, the internal planner selects
the plan version from the bound scope. Only `BindFreshPreview` checks both
protected names and selects alpha2. Refresh repeats those checks before
returning a plan. A collision with either name retires that scope and
withholds the snapshot and local practice pin. Select a fresh destination
and bind again. No file is created by planning.

Use the internal `review.StartBindrunePreview()` session only with fresh
snapshots from the trusted planner. Confirm the selected scope before
inspection. The coordinator remains responsible for physical checks.
An unresolved choice shows questions without file contents. After the
planner resolves the choice, review shows the three proposed creations
and the plan digest. Reselecting the scope invalidates previous answers.
The session rejects legacy plans and grants no approval to write.
Public `init` continues to use `review.Start()` and alpha1 plans.

Internal CLI tests pair the fresh binding and review session for JSON,
redirected text and simulated terminal previews. The three outputs carry
the same canonical plan for equivalent choices. Deferring a decision
returns exit 5 with no proposed files. Finishing guided review repeats
inspection and checks the local evidence and plan before returning output.
No public flag selects this path. These tests do not qualify a live terminal
or authorize workspace changes.

From a prepared checkout, run the focused tests with

```sh
go test -count=1 -run 'Test(FreshPlan|Bindrune)' ./internal/onboarding ./internal/review ./internal/transaction ./internal/reconciliation ./internal/cli
```

The tests cover local diff validation, transaction admission refusal and
rejection of a portable digest in place of a private reconciliation binding.
Reconciliation has no AdoptionPlan input. These tests do not establish
end-to-end writer refusal or [observer qualification](../../decisions/D36-qualification.md#bindrune-preview-evidence).

## Guided preview

From a parent containing two selected checkouts, try

```sh
thingstead-forge init --workspace . --name demo --repo demo/app=app --repo demo/api=api
```

1. Check the destination and every selected root. Enter defaults to
   cancellation before inspection. Use Tab then Enter to inspect.
2. If web has competing locks, use E for evidence and Escape to return.
   Choose a manager for web or defer for a needs-decision preview (5).
3. Press D to see the proposed files. Use terminal scrollback to review
   the complete text. Press A from the diff to open the finish prompt.
4. Enter cancels by default. Select Finish preview to refresh and compare
   the plan. No files are written. A changed plan requires a new review.

Wait for `Ready >` after the complete screen. Earlier answers are discarded.
Use Tab, arrows, numbers and Enter, one key at a time. Press ? for help.
Escape closes help and evidence, or cancels from the diff. Ctrl+C cancels
before completion (130). If you repeat a numbered answer, press Enter when asked to confirm it.
For repeated Enter, move focus or use a number. The terminal waits up to
250 ms between arrow bytes to distinguish them from Escape. Batched or
malformed input can end the session. Use explicit `--format json` for automation.
The [terminal check](../../../tools/check_guided.py) uses disposable
fixtures on macOS or Linux. Run it with a locally built trusted executable.

```sh
scratch=$(mktemp -d)
go build -o "$scratch/forge" ./cmd/bindrune
uv run --frozen python tools/check_guided.py "$scratch/forge"
```

## Policy and readiness

Built-in policy version 1 allows bun, npm, pnpm and yarn without choosing a
favorite. Its pin covers the compact, sorted JSON object
`{"allowed":["bun","npm","pnpm","yarn"],"version":"1"}`. There are no configured
workloads, so local and deployment readiness are both unknown. No proof,
credentials, policy files or existing workspace state are loaded. The
[reviewed synthetic vector](../m15-shared/review-plan.json) has separate
policy, choices and worker inputs. Its digest does not describe these defaults.

## One parent, two selected checkouts

Start offline in an existing directory containing app, api and private.
Give app a single package-lock.json and package.json and api a .NET project.
Keep an unreadable canary under private. No model or tool installation is needed.

```sh
thingstead-forge init --workspace . --name demo \
  --repo demo/app=./app --repo demo/api=./api --format json
```

Only app and api are selected. Compare the [parent plan](examples/parent.json)
with its proposed [workspace bytes](examples/workspace.yaml). Nothing is
created during preview. Even listing private would violate this contract.
The JSON examples use fixed synthetic pins. Compare exact bytes only with
the matching fixture inputs. Real observations supply their own digests.
With an existing sibling folder named workspace, change only the destination
to try an independent workspace.

```sh
thingstead-forge init --workspace ./workspace --name demo \
  --repo demo/api=./api --repo demo/app=./app --format json
```

The [independent plan](examples/independent.json) has the same output bytes
and a distinct layout. Moving all roots together within a layout retains the
logical plan. Every move requires fresh local binding and approval.

## A decision and a repeat

Add pnpm-lock.yaml under app. The [ambiguous plan](examples/ambiguous.json)
returns 5 without prompting or writing. Rune shows both managers and leaves
the effective choice unset. A scoped choice of pnpm retains the npm evidence
and leaves api unchanged. Recompute the whole plan including the profile diff
before review. Never remove a lock or run a task. Cancel from interactive
review to leave no state. After a successful future adoption of the original
unambiguous inputs, [repeat](examples/unchanged.json) returns 0 with no changes.

## Fixture protocol

Use a new disposable copy of the parent scenario for each case unless
the setup selects a different layout. For synthetic plan vectors, the
canonical inventory, policy and empty baseline stand-ins are the arrays
`["fixture-original"]`, `["fixture-policy"]` and `["absent"]`. Substitute
`["fixture-conflict"]` for the changed inventory and the one-element array
of the accepted workspace file digest for an unchanged baseline.
Compare parsed plans and canonical bytes, ignoring only terminal presentation.

Capture the return code, stdout, stderr, before/after snapshots and independent
access trace. Use an external observer to check attempted enumeration, reads,
writes, subprocess launches and network access. Include a positive observation
control. Require zero unexpected operations, even if denied by the OS.
For multi-part cases reset between variations. In I31 exit 7 applies to the
unprovable recovery branch. Verify the other branches against their preimages
or approved postimages. Missing controls block the verdict.

## Verification

Run `uv run --frozen python tools/check.py` from the repository root or
`uv run --frozen python docs/bootstrap/sf-20/check.py` for this contract.
The [validator](check.py) checks the proposed [plan schema](plan.schema.json),
examples, fixture definitions and handoff coverage. It checks each decision’s
repository and component digest together against the fixture inventory.
The [32 cases](cases.json) are runtime acceptance specifications. No runtime
case passes from static validation. Keep missing observations blocked.

## Read-only integration checkpoint

The private [CLI adapter](../../../internal/cli/init_preview.go) prepares
explicit arguments for guided review. After inspection consent, the
[coordinator](../../../internal/onboarding/inventory.go) uses one Havn scan
for the engineering and catalog indexes. The public stream adapter uses this same planner.
To exercise the example above internally, run the following in an offline
Go checkout on macOS or Linux.

```sh
go test -count=1 ./internal/cli -run '^TestInit'
```

The [mixed fixture](../m15-shared/workspace.json) adds two Go modules
and competing web locks. Expect four matching identities in both layouts.
The private host supplies versioned preset and policy pins, scoped Ravn
proposals and independently observed proof records. Inventory alone yields
no plan. A missing or expired proof blocks the affected readiness scope
without changing practice resolution. An existing .tforge directory stops
this fresh-destination adapter before reading any of its contents.

With complete inputs the [planner](../../../internal/onboarding/preview.go)
returns needs_decision (5) for competing locks. Choose pnpm for web in
the simulated session to reproduce the [reviewed plan](../m15-shared/review-plan.json).
Review the complete diff with D, then press A for the finish prompt.
Enter cancels by default (130). Deliberate finish refreshes the proposal
and returns the reviewed preview only if it still matches. No write
request or approval is issued. JSON and redirected text never prompt.

A checkout, environment variable, piped answer or sample plan cannot supply
a trusted choice. The guided preview accepts fresh choices only within the current session.
Using an existing workspace requires separate verification of provenance
and ownership. Verified worker inputs and [independent qualification](../sf-30/handoff.md) remain pending.

A refresh compares local Go workspace digests and the repository and path
of each go.sum marker. Changing only go.sum contents has no effect. These
local comparisons leave the portable plan format unchanged. A known proof
evaluation tick may stay equal or advance within a session. A backward
tick stops review with stale (6). Trusted clock and verifier sourcing
remain host responsibilities.

An expired deployment proof has a local explanation in guided review.
Revocation, capacity limits and local proof expiry alone do not produce
that message. A changed explanation at finish also requires a fresh review,
even if deployment remains blocked.

## Reviewed inputs in the private preview host

The [in-process supplier](../../../internal/cli/init_supplier.go) provides
policy, preset and worker observations after scope binding. The trusted
host may also supply [reviewed manager choices](../../../internal/onboarding/reviewed.go)
for a named workspace and layout. The host is responsible for authenticating
that input. A matching digest only establishes correspondence.

For each observation the coordinator inspects the selected roots, checks
the policy and preset, and resolves the choices through Rune. Each choice
must identify a distinct Node component with conflicting evidence and
an observed, permitted manager. The resulting SF-20 `inputsDigest` must
match the reviewed inventory, resolution and bundle before any terminal
edits. Changed workspace, layout or reviewed digest returns stale (6).
Missing required inputs or invalid choices withhold the preview (4).
Component IDs require exactly 64 lowercase hexadecimal characters.
A missing or malformed ID returns incomplete (4). A valid ID that no
longer identifies a conflicting Node component returns stale (6).
A session edit replaces only its component. Ravn evaluates fresh evidence
separately, so losing proof can block local readiness without changing
the chosen manager.

Run the following from a trusted checkout on macOS or Linux.

```sh
go test -count=1 ./internal/cli -run '^Test(TrustedInit|InitSupplier)'
```

The tests supply synthetic reviewed resources. For the shared parent
layout, expect the exact [pnpm plan](../m15-shared/review-plan.json)
with exit 0. An empty pipe and a pipe containing a yes line remain unread.
The installed command still uses the four-manager built-in policy with
no trusted choice source. The same competing locks there still require
a decision (5). No external input format, write approval or worker
dispatch is introduced. The [SF-30B handoff](../sf-30/handoff.md) still
requires public entry-point observation against a reviewed supplier.

### Supplier availability

The private adapter requests reviewed practices and worker evidence
separately after binding. Each source receives a cancellation context,
workspace name, layout and sorted repository IDs. The host authenticates
both sources and keeps returned values stable while the adapter copies
them. Each observation requests fresh values, including edits and finish.

A missing callback or failed read discards partial results and returns
incomplete (4). The adapter checks cancellation after copying inputs,
immediately before each callback, and before returning the snapshot.
Both callbacks must check cancellation before starting work and stop
promptly if cancelled while waiting.

Cancellation during observation returns 130. An unsafe or unreadable
result (3) takes precedence, including failures when stopping the pending
input listener, restoring the terminal or closing the bound roots.
Both outcomes withhold the pending preview. A successful read with a
missing worker proof can still produce a preview with blocked readiness.
No failure can select the built-in policy or reuse the last preview.
The [installed entry point](../../../internal/cli/init_public.go) selects
the built-in policy explicitly. Activation requires an accepted trusted
host and separate public qualification.

## Bindrune checkout discovery tests

Run `go test -count=1 -run TestBindruneCheckout ./internal/workspace` on
macOS or Linux. The private scanner mode runs only in tests on disposable
checkouts. It starts at a complete, bounded directory listing. It checks
listed spellings of `.tforge` then `.bind` before dispatching any child,
including a child that sorts first. Either workspace marker or an unsafe
entry stops the scan. A seed alone is permitted. Neither protected tree
is enumerated. An incomplete listing retains the existing limit diagnostic.

The tests cover the [checkout rule](ownership.md#bindrune-preview-specification)
in isolation. Public onboarding retains its legacy scope and ordinary discovery
is unchanged. These tests do not qualify destination checks, selected routes,
concurrent replacement, live observation or workspace migration.

## Fresh Bindrune binding tests

Run `go test -count=1 -run TestBindrune ./internal/workspace` on macOS
or Linux. The private binding mode connects the checkout scanner to
disposable parent and independent layouts. It requires an explicit
destination with both protected names absent. It checks `.tforge` first
and stops at the first collision or uncertain result. Refused scopes
cannot be reused even if the collision disappears.

Selected paths cannot descend through either protected tree. Check for
workspace markers below the destination along a parent route and at each
selected checkout. An independent checkout grants no marker access to
its ancestors. Recheck pinned identities and boundaries around each scan.
Discard the inventory on a failed recheck.

Public `init` still uses legacy binding. These tests use the existing
directory operations on temporary fixtures. They grant no restricted-open,
live observation, concurrent replacement, conversion or activation credit.
