# D15 · Thingstead Forge

**Accepted · 19 December 2026 · [Partly superseded](#bindrune-specification)**

Use **Thingstead Forge** for the product and GitHub Project, **Thingstead Forge Studio** for the visual client and **Thingstead Forge Cloud** for managed operation. The landing page belongs at `forge.thingstead.io`. Retain the Home Path mark, spatial design and interactive terminal.

Use `Thingstead/thingstead-forge`, `cmd/thingstead-forge` and `.tforge/` consistently. The opt-in `tforge` command maps to the same executable. Verify both forms against identical inputs and preserve any conflicting local command. The configuration directory works independently of the shorthand. Package ownership and trademark clearance remain separate launch checks.

This supersedes the product naming portion of [D07](D07-identity.md). Preserve Stead, SteadKit, the STEAD Method, the Nordic components and `factory/v1alpha1`. Keep existing SF issue keys stable across the rename. See the [identity guide](../IDENTITY.md) and [site plan](../LAUNCH.md).

## Skyrune transition

See the [later Bindrune decision](#bindrune-specification) for current guidance.

**28 December 2026 UTC · Lead @jwill824 · Accepted in part**

[Proposal #165](https://github.com/Thingstead/thingstead-forge/issues/165)
· [Lead disposition](https://github.com/Thingstead/thingstead-forge/issues/165#issuecomment-8138230366)
· [Reviewed revision](https://github.com/Thingstead/thingstead-forge/tree/4b440ac3c39c702c328974d8a1496ce8479d1305)

This supersedes the product and Project naming direction and future product
artwork guidance in [original D15](D15-identity.md). Current Forge names,
interfaces and assets remain in use. Preserve the family, method, SDK,
Nordic roles, SF keys, schema and historical attribution.

### Outcomes

1. **Product and GitHub Project — accepted direction.** Use Skyrune, with
   “Skyrune by Thingstead” on first contact. Preserve Project identity,
   history and views. The steward must confirm name control and trademark
   clearance before a separate launch decision.
2. **Artwork — accepted direction.** Select 30A with the full wordmark and
   the wider-gap icon below 24 pixels. Keep 34A, 34B and 34E as alternatives.
   This replaces Home Path and N3 hammer/Nidavellir guidance for future
   product artwork only. Keep Thingstead branding, spatial design and the
   interactive terminal. The steward must verify rights and accessibility
   before publishing artwork, including one accessible home-link name.
3. **Studio and Cloud — retained.** The lead retains Thingstead Forge Studio
   and Thingstead Forge Cloud until their scopes receive separate decisions.
4. **Command and workspace — specification only.** Specify `skyrune`,
   optional `sky` and `.skyrune/`. Before implementation, the lead must review
   consumer inventory, legacy support, shorthand parity and SF-20 ownership.
   Require explicit roots, offline read-only preview, safe conflict guidance,
   unchanged shell bindings, terminal restoration and intact recovery evidence.
   Keep one in-process planner and independent Ravn verification. Review
   migration separately and require fresh consent for changed plans or paths.
5. **Repository, module and site — deferred.** Both Linux preview workflows
   check the current repository name. Before cutover, infrastructure owners
   must prove name control, required job execution, authorization bound to
   owner ID 22893356 and repository ID 1503681681 plus approved names,
   retirement of temporary grants and rollback. Verify TLS and fixed public
   redirects, exclude sensitive routes and drop queries by default. Test
   literal and encoded fragments in browsers, including analytics and logs.
   Only reviewed public anchors may survive.
6. **Distribution — deferred.** Release maintainers must verify package
   ownership, reopen D23 before archive changes and apply [SF-08 selection
   and freeze](../bootstrap/sf-08/README.md#candidate-selection-and-freeze).
   Preserve frozen evidence. No package claim, reservation or release follows.

### Solo review and evidence

Under the [solo-maintainer process](../../GOVERNANCE.md#solo-maintainer-process),
the lead decided early to avoid reworking preview instructions and artifacts.
Keeping Forge avoids migration cost. A display-only rename leaves commands
and documentation split. Staging adds compatibility work but preserves user
files and lets each surface change only after its checks pass.

At decision time GitHub listed only @jwill824 as collaborator (admin),
contributor including anonymous results, and author of all 122 pull requests.
No comments, reactions or dissent appeared on #165 before the disposition.
The published body matched the reviewed text byte for byte, SHA-256
`03e3169a95c57986695e1d22ce1fc9ee93af49c604a7a563655f0bd355a87a2f`.

Four native Codex specialists assessed the supplied draft and final edits.
Architecture confirmed separate outcomes for naming and artwork. QA found
the D36 and SF-08 gates intact. Security confirmed browser fragment checks.
User acceptance review confirmed conflict and cancellation requirements.
The parent verified the final files and pinned references. These document
checks establish no rights clearance, runtime behavior or qualification.

Keep #165 open through at least 4 January 2027 at 03:34 UTC and consider later
feedback. Reopen affected scopes on objections, changed ownership or new
compatibility evidence. Review D26 and D33–D38 reopening triggers before
dependent changes. This decision grants no implementation, migration,
infrastructure, activation or release authority. Withdrawal before cutover
requires only a superseding record and restoration of prior guidance.

## Bindrune specification

> **Rename review update.** The [visual preview](../IDENTITY.md#bindrune-mark) proposes 03 in place of B01 for the README and local website. It keeps the Thingstead publisher link and static artwork. The original disposition below records the prior choice. No CLI, workspace, Project, hosting or release change is included.

**28 December 2026 UTC · Lead @jwill824 · Accepted in part**

[Proposal #167](https://github.com/Thingstead/thingstead-forge/issues/167)
· [Lead disposition](https://github.com/Thingstead/thingstead-forge/issues/167#issuecomment-8164358266)
· [Reviewed revision](https://github.com/Thingstead/thingstead-forge/tree/28683302e340aa10d1ae6ab77fd11307115727c6)

Continue using **Thingstead Forge** and leave `.tforge/` in place. This
replaces the [Skyrune transition](#skyrune-transition) guidance for future
product and Project naming, artwork, command and workspace spelling.
All existing safeguards, family names, historical attribution, security
identities and SF keys remain in force. No intermediate launch is planned.

### Scope of acceptance

1. **Product and Project.** Select Bindrune, introduced as **Bindrune by
   Thingstead**. Preserve Project 5, its history, items and views. Require
   separate decisions for name control, trademark clearance and launch.
   The steward must verify control and clearance, including the conflicts
   identified in #167, before a launch decision.
2. **Artwork.** Select B01 with the full wordmark and two stacked `|>`
   pairs. Use the wider gap below 24 displayed pixels. Retain adapted
   34A, 34B and 34E as alternatives. Keep Thingstead branding, spatial
   design and the interactive terminal. The optional lower mint arrow
   flip (B to R and back) must default to a static B from first paint
   for reduced motion and uncontrolled previews. Provide keyboard pause
   for loops. Verify rights, contrast, small sizes and a single accessible
   home-link name before publication. Current assets stay in use.
3. **Command.** Specify `bindrune` without shorthand. Withdraw proposed
   `skyrune` and `sky`. Never install or shadow `bind`. Preserve existing
   commands, functions, aliases and `tforge` bindings. Keep the Forge build
   target and behavior until separately reviewed retirement.
4. **Workspace.** Study `.bind/` as the sole candidate. Withdraw the
   `.skyrune/` proposal. Keep `.tforge/` authoritative. No new probes,
   writes or automatic fallback. If collisions or ambiguous ownership
   rule out the candidate, bring `.bindrune/` back for a separate decision.
5. **Client and hosting.** Retain Thingstead Forge Studio and Thingstead
   Forge Cloud. Decide each separately. Do not extend Studio to Bindrune.
6. **Repository, module, site and distribution.** Defer all changes. Retain
   the [prior controls](#outcomes), including numeric identity and approved
   name checks, actual workflow execution, safe redirects, D23 reopening
   before archive changes and SF-08 evidence freezes. Prove temporary grant
   revocation after cutover or reversal.

### Compatibility gates

Before implementation, the lead must review a refreshed consumer inventory,
legacy support, supported `tforge` parity, real directory collisions and
SF-20 ownership. Keep explicit roots, one in-process planner, independent
Ravn verification and offline read-only preview.

Stage A compares `thingstead-forge` and `bindrune` against the same Forge
baseline for help, streams, plan bytes, permissions, exit status, cancellation
and terminal restoration. Preserve those expectations. Separately approve
Stage B changes and apply them to both names. Reject an occupied destination
or a selected root at or below either protected directory without traversing
protected data. A checkout seed cannot confer ownership. Stop the entire
preview on uncertainty. Preserve legacy outputs and recovery evidence.

After refusal, only an explicit new destination permits a retry. Recheck
both roots, preview again and require fresh consent for changed plans or
paths. Verify the original data stayed intact. Review installation,
conversion and retirement separately. Record approved help changes per
invocation and stream. Retest both commands and the clean-install quickstart
on the final candidate. Missing commands or unexplained differences block it.

Review D26 and D33–D38 reopening triggers before dependent changes. Preserve
D36 evidence boundaries. Reject mixed, stale or relabeled evidence.

### Lead review and reversal

Under the [solo-maintainer process](../../GOVERNANCE.md#solo-maintainer-process),
the lead decided early to avoid qualifying an intermediate command one
letter away from an unrelated cloud CLI. Keeping Forge costs least and
remains the fallback. A display-only rename splits product and installation
guidance. Staging protects existing workspaces while compatibility is assessed.

GitHub listed only @jwill824 as collaborator (admin), contributor including
anonymous results and author of all 123 PRs. The only comment on #165 was
its lead disposition. No objections or reactions appeared on either issue
before this decision. The published #167 body matched the reviewed SHA-256
`0b2079327113dd3fc3102a84a96a5ce585194406f160ebe4c03251eafff49bae`.

Four independent Codex specialists checked the proposal and supplied plan
excerpts. Code review confirmed separate stage expectations, QA checked
regression and retry criteria, security checked path and evidence boundaries,
and user acceptance review checked installation and accessibility criteria.
The 262 inventoried paths establish local references only. External usage,
rights, runtime parity and platform qualification remain unverified.

Keep both issues open through at least 4 January 2027 at 03:34 UTC for #165
and 21:00 UTC for #167. Consider later feedback. Reopen affected decisions
on objections, new conflicts, loss of name control or changed evidence.
Before cutover, withdraw by recording a superseding decision that
identifies the guidance to restore. No implementation, calibration, migration,
activation, infrastructure change or release is authorized.

## Restricted directory handles

**29 December 2026 UTC · Lead @jwill824 · Accepted for specification only**

[Proposal #171](https://github.com/Thingstead/thingstead-forge/issues/171)
and its [lead disposition](https://github.com/Thingstead/thingstead-forge/issues/171#issuecomment-8199447778)
record the solo review, reviewed revision, alternatives, feedback and
independent assessment. The lead decided early to investigate whether
read-only preview can refuse a replacement before inspecting its contents.

For read-only `thingstead-forge init` and `bindrune init`, the specification
allows one restricted request per inspection, pinned parent and independently
eligible route component. A replacement directory may expose limited identity
metadata. Close the handle immediately on mismatch, before any child lookup.
Keep the handle private and authorize each route before reuse. Preserve
explicit roots and protected exclusions. No retries, fallback or extra discovery.

### Access and evidence

1. Establish local mount safety before contact. If automount, provider or
   remote effects are uncertain, refuse without attempting acquisition.
   Recheck the mount and original identity afterward.
2. The initial handle must prevent enumeration. Reject a readable first
   request even if denied. Prove baseline read and applicable search
   permissions before any descendant attempt. Only an authorized listing
   may derive a separate readable handle from the verified object. Verify
   its identity before enumeration. Require containment throughout use.
3. Under the existing policy, control C12 rejects even a denied replacement
   attempt. Under the proposed RO-D2 policy, a safe refusal in the denial
   control requires independent proof of eligibility, exact permitted flags,
   one attempt, immediate exit 3 and zero descendant attempts. Missing
   evidence blocks credit. A prohibited request fails under either policy.
   Never relabel existing evidence.

### Guided inspection and cancellation

Under D33, show the following disclosure alongside the inspection question
before initial and renewed confirmation. Require the complete scope and
disclosure to be readable before enabling confirmation.

```text
Inspection only. We won’t change files.
If a folder is replaced, we may check
the replacement’s identity. We stop
before looking inside it.
```

When an unsafe result precedes cancellation, the current guided flow can
return 130. The specification requires exit 3 in that case and for a tie
or uncertain order involving an unsafe result. Cancellation strictly first
requires 130. Cleanup or terminal restoration failure overrides either
with 3. Preserve safety evidence and one bounded diagnostic. Document the
change for callers before activation. Streams require explicit arguments,
no prompts and unread stdin. Inspection grants no write permission.

### Scope and feedback

Keep Stage A in force, G07 closed and `.tforge/` authoritative. Revisit
D26 and D38 and reopen D36 before changing observer semantics. Preserve
D34 and D35 guarantees and D37 scope. No platform is qualified. This decision
authorizes no new access, experiments, implementation, migration or release.
Withdraw the exception if proof fails and retain the zero-attempt rule.

Keep #171 open through at least 5 January 2027 at 18:28 UTC. Consider later
feedback and reopen affected decisions for objections or new evidence.

## Bindrune repository and workspace

**30 December 2026 UTC · Lead @jwill824 · Accepted in two parts**

[Proposal #175](https://github.com/Thingstead/thingstead-forge/issues/175)
and its [lead disposition](https://github.com/Thingstead/thingstead-forge/issues/175#issuecomment-8207812663)
record the solo review, evidence, limits and rationale for deciding early.
This supersedes the repository deferral and workspace candidate status above.

1. Rename the existing repository to `Thingstead/bindrune`. Prepare the
   reviewed workflow and infrastructure changes independently of storage.
   Require verified name control, approved forward and reverse plans,
   continuous protections and actual execution of both preview jobs.
   Temporarily allow both names only for owner 22893356 and repository
   1503681681. Remove the unused name after cutover or reversal and prove
   rejection. Resolve SF-08 source identity before cutover. Never relabel
   frozen evidence. Module, distribution, hosting and launch remain separate.
2. Replace `.tforge/` with `.bind/` for new workspaces and plan an explicit,
   reversible migration. Preserve the [current contract](../bootstrap/sf-20/ownership.md)
   until collision refusal, old-writer safety, one authority, versioned plans,
   consent, recovery and rollback are approved. No automatic conversion,
   new probes or changes to #171 follow here.

Keep feedback open through at least 6 January 2027 at 02:46:15 UTC.
Reopen affected decisions for objections or new evidence.

## Bindrune read-only adoption previews

**30 December 2026 UTC · Lead @jwill824 · Accepted for specification only**

[Proposal #180](https://github.com/Thingstead/bindrune/issues/180) and its
[lead disposition](https://github.com/Thingstead/bindrune/issues/180#issuecomment-8231549586)
extend #175 for fresh previews. Both command names and existing opt-in
aliases must use the same [SF-20 preview rules](../bootstrap/sf-20/ownership.md#bindrune-preview-specification).
The current runtime contract remains in force. This decision grants no new
access, implementation, activation, conversion, write or release authority.

### Solo review and evidence

At [reviewed main c98b6fa](https://github.com/Thingstead/bindrune/tree/c98b6fa9503feb0c0bd3e4b1a2b5b896b8a96922),
GitHub showed only @jwill824 as collaborator, administrator, contributor
and pull request author. No objections were present. Under the
[solo-maintainer process](../../GOVERNANCE.md#solo-maintainer-process),
the lead decided early because preview rules can be specified independently
of conversion. Waiting for conversion delays #175. Replacing the legacy
check alone misses old workspaces. Command-specific or first-match selection
can give the same workspace competing owners.

Independent review found no blocker and identified three requirements
incorporated below. In 32 synthetic macOS ARM64 JSON invocations on the
reviewed tree, both commands in both layouts overlooked a lone
`.bind/workspace.yaml` at the destination or in a selected checkout.
They refused the legacy marker. Fixture snapshots matched before and after.
This baseline cannot establish transient access or write behavior, network
isolation, race safety, terminal parity or platform qualification.

### Conditions before activation

1. Version the plan independently of its documents. Verify canonical bytes,
   paths and digests, including the case with unresolved choices.
2. Keep version-specific preview validation and rendering separate from
   SF-28 and SF-29 writer admission. Prove refusal without mutation.
3. Revisit D26 and D38 and reopen [D36](D36-qualification.md) before changing
   observer semantics. Require reviewed changes and passing positive and
   negative controls before activation. Demonstrate exact authorized probes
   and detection of sibling searches, protected traversal, denied unauthorized
   attempts and fallback. Preserve historical evidence, #171 and the closed
   G07 gate. No platform is qualified by this decision.

Keep #180 open for feedback through at least 6 January 2027 at 18:51:49 UTC.
Consider later feedback and reopen affected decisions for objections or
new evidence.
