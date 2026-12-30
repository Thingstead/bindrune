# Workspace ownership and migration

[SF-20](README.md) · [M1.5](../M1.5.md)

[D15](../../decisions/D15-identity.md#bindrune-repository-and-workspace) selects
`.bind/` to replace `.tforge/`. The following contract governs existing
workspaces and previews until the replacement is approved for use.
Do not probe, create or convert a second directory under this decision.
The [Bindrune preview specification](#bindrune-preview-specification)
below does not change these runtime rules.

## Read scope and write scope

Let W denote the destination directory, C its direct .tforge child, and R the
explicit repository roots. Check actual filesystem identities and ancestry
under trusted directory handles. Reject links, redirected or aliased paths,
special files, case collisions and ambiguous identities. Fail closed on a
platform that cannot enforce containment. Never depend on string prefixes.

| Layout | Rule |
| --- | --- |
| Independent | W and every R are disjoint. |
| Parent | W is a strict ancestor of every R. C is disjoint from every R. |
| Refused | Mixed layouts, W equal to or inside an R, overlapping or duplicate roots, roots under C, or nested workspace authorities on selected paths. |

Follow only explicitly named path components. Check known ownership markers
on the selected routes without listing W, intervening folders or siblings.
Do not probe arbitrary ancestors. Enforce one writer through the trusted
workspace authority. An identified nested workspace blocks adoption. A
checkout-local .tforge/project.yaml or theme alone is not a workspace marker.
Exclude checkout-local .tforge trees from onboarding discovery except the
exact workspace marker existence check. Preserve existing SF-05 query behavior.
Budget and reject unsafe inputs under the [SF-05 rules](../sf-05/README.md).

Preview creates no config, locks, caches or temporary files in the workspace.
Only the approved coordinator may create C and owned configuration files.
Use the fixed paths in the [schema](plan.schema.json). Profile and catalog
names are logical references. Never derive a write path from an input ID.
Keep local bindings and recovery state in protected coordinator storage.
Do not change repository files, environment state, credentials or services.

## Existing data and versions

| Input | Decision |
| --- | --- |
| Empty destination | Propose the minimum factory/v1alpha1 Workspace. |
| Compatible managed files | Validate and preserve explicit choices. An identical repeat makes no writes. |
| Valid but unowned destination file | Require separate adoption review. Never infer ownership from its name or contents. |
| Existing project seed, theme or unrelated file | Preserve byte for byte. Reject collisions with a proposed target. |
| Recognized older format | Offer a separate reversible migration diff after a reviewed converter exists. Otherwise refuse. |
| Unknown version, invalid document or duplicate keys | Reject before mutation. Never silently upgrade. |
| Unfinished transaction | Hold adoption pending recovery. |

D17 JSON inputs keep their existing meaning. Imported preferences, reviewed
history and knowledge are never current grants. A relocated workspace needs
explicit bindings and fresh approval even if portable output is unchanged.

## Commit and recovery obligations for SF-28 and SF-29

Bind the decision to actor, scope, local identities, exact bytes, plan digest,
input and destination snapshots, policy version and one-use authorization.
Under the exclusive writer, revalidate these and ownership immediately before
commit. Prevent concurrent replacement at each open and publish. Reject
hard-linked targets. Stage private bytes, preserve preimages and absence
records, and persist recovery intent before the first visible change.
After publication reload and verify all outputs before recording completion.
Resolve any interruption against durable evidence. Restore a known state or
block further writes if ambiguous. Do not retry blindly.

Reconcile last accepted baseline, current settings and new evidence. Retain
human edits. Missing evidence never implies removal. Rollback is a separately
reviewed inverse diff limited to unchanged owned outputs. Stop on later edits,
never recursively delete C and never rewrite unrelated files.

## Bindrune preview specification

[Decision #180](../../decisions/D15-identity.md#bindrune-read-only-adoption-previews)
applies to future read-only `init` previews. Activation requires separate
review and the D15 evidence above. Preserve explicit roots, pinned parents,
containment, case and alias protections, existing budgets and offline operation.

| Fresh destination | Required preview behavior |
| --- | --- |
| Both `.tforge/` and `.bind/` proven absent | Eligible for planning after the remaining checks pass. |
| Either exists, even empty or containing only a seed | Refuse and preserve it. Direct legacy owners to separate review. |
| Both exist | Refuse without selecting, merging or retrying. |
| Unsafe or indeterminate boundary | Refuse with exit 3. |

Limit additional checks to the corresponding exact `.bind` checks wherever
onboarding checks `.tforge`. Never list the destination or search siblings.
Reject selected roots at or below either protected tree. On authorized routes
and in selected repositories, check only the corresponding ownership markers.
Reject nested markers and unsafe or uncertain results. In an already permitted
listing, check authority before dispatching any child and exclude both trees
from onboarding discovery. A checkout seed or theme alone is allowed.
Preserve ordinary discovery. Repeat the checks on refresh and require a new
explicit destination after collision refusal.

Use `factory/v1alpha2` for AdoptionPlan alone, including decision-only plans
with no changes. Keep Catalog, Profile and Workspace at `factory/v1alpha1`.
The only planned creation paths are `.bind/catalog.yaml`,
`.bind/profiles/engineering.yaml` and `.bind/workspace.yaml`. Bind the plan
version and exact paths into the canonical digest. Verify document bytes and
versions independently. Require equivalent plans across both command names,
text, JSON and guided review. Preserve historical plans and evidence unchanged.

Validate and render by version. Reject mixed paths, relabeled legacy plans,
unknown versions and stale approvals. Test SF-28 and SF-29 independently
with otherwise valid new previews. Both must refuse without mutation.

Preview reversal moves no data and restores the legacy blind spot.
Conversion requires separate approval, exclusion of old writers for the
converted workspace's lifetime, one protected authority across both names,
verified ownership and target absence. A new lock cannot constrain an
independent old writer. Require the consent, recovery and inverse review
above. Never use an older executable to recover a converted workspace.
