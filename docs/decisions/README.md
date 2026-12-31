# Architecture decision register

Status applies to the decision, not to an implemented feature. The agreed principles are recorded in the [configuration guide](../factory-spec/README.md). Validation and implementation choices are tracked separately.

| ID | Status | Decision and consequence |
|---|---|---|
| D01 | Agreed | Local-first with optional shared operation. Keep core user journeys independent of a hosted account. |
| D02 | Agreed | Native replaceable SDLC and optional product planning. Every replacement must still supply required evidence. |
| D03 | Agreed | Provider-independent clients and execution. MCP is an early interface and Hermes is an example client. |
| D04 | Agreed | Portable human-readable knowledge. Users can inspect their engineering history after uninstalling Thingstead Forge. |
| [D05](D05-state.md) | Accepted | Separate authored knowledge, active state and reconstructible indexes. |
| [D06](D06-execution.md) | Accepted | One active coordinator per workspace with lease-based workers and brokered side effects. |
| [D07](D07-identity.md) | Accepted | Stead, Thingstead Forge, SteadKit, the STEAD Method and the Nordic component directory. |
| [D08](D08-language.md) | Accepted | Go for the shared runtime |
| [D09](D09-keel.md) | Accepted | Embedded workflow execution |
| [D10](D10-plugins.md) | Accepted | SteadKit process protocol |
| [D11](D11-repositories.md) | Accepted | Product repository and private operations |
| [D12](D12-aspire.md) | Accepted | Optional Aspire environment for distributed development |
| [D13](D13-open.md) | Accepted | Complete open-source and independently self-hostable factory |
| [D14](D14-stewardship.md) | Accepted | Apache-2.0, Thingstead stewardship, DCO, decentralized extensions, Thingstead Forge Cloud and GitHub tracking |
| [D15](D15-identity.md#bindrune-repository-and-workspace) | Accepted in part | Rename the repository to Bindrune. [Read-only adoption previews](D15-identity.md#bindrune-read-only-adoption-previews) targeting `.bind/` and [restricted directory handles](D15-identity.md#restricted-directory-handles) remain specification only. |
| [D16](D16-explain.md) | Accepted | Stateless Go explanation query, explicit roots and a built-in literal reader |
| [D17](D17-discovery.md) | Accepted | Bounded discovery and observed, configured and effective practices |
| [D18](D18-mcp-query-parity.md) | Accepted | One scoped dependency query for CLI and read-only MCP |
| [D19](D19-hybrid-dependencies.md) | Accepted | Verified module preparation and offline source bundles |
| [D20](D20-recovery.md) | Accepted for specification | Portable decision recovery and evidence revalidation |
| [D21](D21-qualification.md) | Accepted for specification | Native runtime and SteadKit qualification |
| [D22](D22-native-preview.md) | Accepted | Native preview support, qualification and packaging policy |
| [D23](D23-preview-integrity.md#bindrune-distribution) | Accepted for specification | Bindrune preview distribution, release manifest v1alpha2 and immutable promotion ([#191](https://github.com/Thingstead/bindrune/issues/191)) |
| [D24](D24-macos-qualification.md) | Accepted for specification | macOS ARM64 standalone qualification |
| [D25](D25-approval-store.md) | Proposed | Protected approval store and individual and organization release policies |
| [D26](D26-workspace-adoption.md) | Accepted for specification | Reviewable workspace adoption in separate and parent directories |
| [D27](D27-passive-discovery.md) | Accepted for specification | Bounded discovery for mixed repositories |
| [D28](D28-resolution.md) | Accepted for specification | Deterministic configuration resolution with provenance |
| [D29](D29-readiness.md) | Accepted for specification | Portable execution readiness |
| [D30](D30-practices.md) | Accepted for specification | Adaptive engineering profile inference |
| [D31](D31-catalog.md) | Accepted for specification | Portable workspace catalog and relationships |
| [D32](D32-presets.md) | Accepted for specification | Built-in profiles and progressive configuration |
| [D33](D33-review.md) | Accepted for specification | Guided review and persistent workspace dashboard |
| [D34](D34-transactions.md) | Accepted for specification | Approval-bound workspace transactions and recovery |
| [D35](D35-reconciliation.md) | Accepted for specification | Evidence-based workspace reconciliation |
| [D36](D36-qualification.md) | Accepted for specification | Independent workspace qualification and portable acceptance evidence |
| [D37](D37-self-adoption.md) | Accepted for specification | Public self-adoption and reproducible factory bootstrap |
| [D38](D38-go-boundaries.md) | Accepted for specification | M1.5 Go application architecture and capability boundaries |

## M1.5 solo review

On 23 December 2026, @jwill824 chose early specification acceptance for
D26–D38 under the [solo-maintainer process](../../GOVERNANCE.md).
This disposition takes effect only after the policy is in force and these
records land on main. With one maintainer and no other contributors,
the lead chose to record the design now while keeping each original
December 29 feedback invitation open.

**Solo review and dissent.** The lead directed this disposition. At the
December 23 check, issues [#73](https://github.com/Thingstead/thingstead-forge/issues/73)
through [#84](https://github.com/Thingstead/thingstead-forge/issues/84)
each contained only the proposal comment. [#91](https://github.com/Thingstead/thingstead-forge/issues/91)
had no replies. No dissent was recorded. Reassess new objections, record the
response and reopen affected decisions when warranted.

**Scope and rationale.** Each linked decision retains its alternatives,
compatibility constraints and review triggers. D26 establishes explicit
selection in either layout. D27–D29 separate observation, policy and
readiness. D30 builds on D27 and D28, D31 on D27 and D26, and D32 on D28
and D26. D33–D35 keep review, mutation and reconciliation separate so
that a preview cannot authorize writes. D36 and D37 require independent
qualification and reproducible public adoption. D38 keeps local authority
out of shared Go values while allowing the three capabilities to evolve
independently.

**Specification checks.** Codex checked the design against
[main c463764](https://github.com/Thingstead/thingstead-forge/tree/c46376484e043ca1d2ed51036b0f186a50c775f7).
Run `uv run --offline --frozen python tools/check.py` and
`uv run --offline --frozen python tools/preview.py` to repeat the
bootstrap and preview checks. Both passed. The results below describe
static checks and separate synthetic probes.

| Decisions | Evidence and result |
| --- | --- |
| D26 | [#98](https://github.com/Thingstead/thingstead-forge/pull/98) corrected component identity validation. Four plans and 18 rejection checks passed across 32 case definitions. |
| D27–D29 | [#99](https://github.com/Thingstead/thingstead-forge/pull/99) bound the 112 discovery, resolution and readiness outcomes to case IDs. Both proof scope substitutions failed as expected. |
| D30–D32 | [#100](https://github.com/Thingstead/thingstead-forge/pull/100) covered 96 practice, catalog and preset definitions. Conflicting evidence and numeric policy flags failed. Multiple web frameworks were preserved. |
| D33–D35 | [#101](https://github.com/Thingstead/thingstead-forge/pull/101) covered 128 review, transaction and reconciliation definitions. All 1,859 incorrect outcome swaps failed, as did Boolean counts and empty principles. |
| D36–D37 | [#102](https://github.com/Thingstead/thingstead-forge/pull/102) covered 48 integration and 24 adoption definitions. All 1,197 incorrect swaps failed. Run and record samples passed at 65,536 bytes and failed at 65,537. |
| D38 | Compared [#92](https://github.com/Thingstead/thingstead-forge/pull/92) with [D16](D16-explain.md) and the [parallel plan](../bootstrap/m15-shared/parallel.md). The single module, inward dependencies and Havn, Rune and Ravn ownership agree. Import and authority checks still require implementation evidence. |

**Remaining gates.** This review covers 440 case definitions and 51
handoffs. No runtime qualification, separate reviewer approval, release
authority or issue closure follows. Assess SF-20 separately before starting
SF-21A, SF-24A or SF-26A. Preserve all predecessor and independent
assessment requirements. Specify exact proof issuance binding before a
proof-dependent operation. Keep the SF-31 fresh-maintainer trial pending
until someone independent can reproduce it.

## D26 and D38 offline handoff

**Architectural direction accepted for specification · 27 December 2026 · @jwill824**

[Proposal #161](https://github.com/Thingstead/thingstead-forge/issues/161)
· [Lead disposition](https://github.com/Thingstead/thingstead-forge/issues/161#issuecomment-8109846431)
· [Reviewed main revision](https://github.com/Thingstead/thingstead-forge/tree/64b8a692e34e05c7fa1e2af2b71e13bcedcabaa1)

This supplements the original decisions. **Implementation and production
activation remain deferred.** No new file access, trust source, public
option, format, host or runtime permission is approved.

- [D26](D26-workspace-adoption.md) · Specify explicit, authenticated
  offline inputs for read-only preview. Bind the selected roots anew and
  preserve inspection consent. Distinguish an intentionally fresh choice
  from a required review. Never replace a failed review with a prompt,
  cached preview or built-in defaults.
- [D38](D38-go-boundaries.md) · Keep authentication at the CLI edge and
  one Go planner in process. Rune resolves practices. Ravn evaluates
  independently verified evidence for each workload. Neither a review nor
  readiness grants permission to write or execute.

**Solo review and rationale.** The lead used the
[solo-maintainer process](../../GOVERNANCE.md#solo-maintainer-process)
after publication. Repository records showed one maintainer and no other
contributors. No objections were recorded. The built-in source cannot
carry a prior review into a fresh invocation. No existing host demonstrated
both authorities. A live service would require connectivity and additional
permissions. Explicit offline selection preserves local operation but
requires independent provisioning and freshness checks. Existing callers
need no migration.

**Independent assessment.** Native Codex code, security, QA and user
acceptance advisors reviewed the proposal and baseline evidence. All
supported the direction and identified unresolved requirements. Separate
synthetic probes on the reviewed revision found equal pnpm plans from
different prompt sequences in both layouts. Empty required choices
returned incomplete (4). Advancing the clock one tick without refreshing
revocation evidence blocked local readiness while preserving practice
inputs. The proposed selector was rejected as unknown (2). These checks
cover existing behavior only. No production issuer or independently
observed public handoff was qualified.

**Deferred requirements.** Before implementing the affected contract,
resolve and independently review all of the following.

1. Define the bounded read set, input format, authorized locations and
   identity checks. Specify how a fresh process obtains independent trust
   anchors, current time, revocation status and rollback protection.
2. Distinguish failure to obtain a required source from a valid report of
   missing worker proof. Keep [D29](D29-readiness.md) offline and synthetic.
   Reopen before live checks, enrollment or routing changes.
3. Specify pre-read disclosure, authenticated intent, mismatch refusal and
   redacted error precedence. Reopen [D33](D33-review.md) for changed
   consent semantics, new clients or unattended commands.
4. Account for every additional read through teardown. Reopen
   [D36](D36-qualification.md) before changing observer semantics, evidence
   version or target. Keep [SF-30B](../bootstrap/sf-30/handoff.md) cases
   15–17 and 20 pending. SF-30C remains gated except for the conditional
   [isolated recovery work](#d36-sf-30b-checkpoint) specified below.
   Production activation requires separate approval.

Keep #161 open for feedback through at least 3 January 2027 at 02:26:23 UTC
and consider later feedback. The original December invitations remain
in force. Reopen on new evidence, especially if authority, freshness or
isolation cannot be established. Withdrawal at this stage requires no
runtime change.

## D36 SF-30B checkpoint

**Accepted for specification · 27 December 2026 · @jwill824**

[Proposal #163](https://github.com/Thingstead/thingstead-forge/issues/163)
· [Lead disposition](https://github.com/Thingstead/thingstead-forge/issues/163#issuecomment-8123861253)
· [Reviewed revision](https://github.com/Thingstead/thingstead-forge/tree/15c942c33168deec693d29ce18c8c6e434617ac0)
· [D36 requirements](D36-qualification.md#limited-sf-30c-entry)

Under the [solo-maintainer process](../../GOVERNANCE.md#solo-maintainer-process),
the lead found one maintainer, no other contributors and no objections.
Waiting for a production input source delays isolated recovery work.
Introducing one expands the trust boundary. Separate claims preserve the
public interface and let reviewers distinguish installed behavior from
private supplier coverage. No user or evidence migration is required.

Notch Reviewer independently supported specification with three conditions
incorporated in D36. The baseline passed 63 harness tests and 52 targeted
CLI and Ravn tests. No four-run checkpoint or native qualification was
demonstrated. **SF-30C remains gated.** Only the limited exception in D36
may change that sequence. The D26/D38 production restrictions still apply.

Keep #163 open for feedback through at least 3 January 2027 at 15:19:27 UTC.
Honor prior invitations and consider later evidence. Reopen on material
objections or evidence that the claims cannot be separated.

## Bindrune qualification review

**Accepted for specification only · 30 December 2026 UTC · @jwill824**

[Proposal #182](https://github.com/Thingstead/bindrune/issues/182)
· [Lead disposition](https://github.com/Thingstead/bindrune/issues/182#issuecomment-8233674854)
· [Reviewed main cd59dc9](https://github.com/Thingstead/bindrune/tree/cd59dc96665b38ff3b202695ff90ca59f46b277c)

Reopen only [D36 preview evidence](D36-qualification.md#bindrune-preview-evidence)
and [D37 checkout preservation](D37-self-adoption.md#bindrune-checkout-preservation)
for the [D15 preview specification](D15-identity.md#bindrune-read-only-adoption-previews).
Under the [solo-maintainer process](../../GOVERNANCE.md#solo-maintainer-process),
GitHub showed only @jwill824 as administrator, collaborator, contributor
and pull request author. No objections were present. The lead decided early
because evidence requirements can be settled before conversion. Replacing
the legacy check risks missing old workspaces. Allowing both names while
recording only the parent can hide a missing check.

Independent review found no specification blocker. D36 incorporates both
clarifications on refusal sequences and negative compatibility tests.
All 63 existing SF-30 tests passed. Synthetic traces showed that the current
checker credited duplicate and reordered legacy probes. All 13 historical
SF-31 pins matched their original revision. On reviewed main, three protected
paths were absent, two SVGs differed and three input manifests differed.
These checks establish neither platform safety nor qualification.

Preserve #171, the closed G07 gate, explicit roots and one in-process
coordinator. No implementation, new access, live qualification, migration,
activation or release is authorized. Withhold activation if proof fails.
This leaves the legacy blind spot in place and moves no data.

Keep #182 open through at least 6 January 2027 at 19:39:47 UTC and honor
#180 through at least 6 January 2027 at 18:51:49 UTC. Consider later feedback
and reopen affected decisions for objections or material new evidence.

## Still open

Confirm the preferred SQLite candidate before production adoption. Evaluate isolation backends and the scheduler through the [two spikes](../SPIKES.md). Decide how to authenticate a shared installation, what role mappings to support, and which worker isolation guarantees are available on each OS. Determine recovery targets, retention periods and public package boundaries. Keep these choices provisional until evaluated.

## Template for new decisions

Record ID, date, status, owners, problem, options considered against the same criteria, decision, downside, validation, review trigger and links to affected requirements. Include a supersedes link for replacements.
