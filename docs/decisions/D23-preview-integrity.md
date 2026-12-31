# D23 · Bindrune preview packaging and release integrity

**Accepted for specification · 20 December 2026 · Project maintainers**

[Proposal on #8](https://github.com/Thingstead/bindrune/issues/8#issuecomment-7891488328) · [Contract](../bootstrap/sf-08/README.md) · [Tooling](../bootstrap/sf-08/tooling.md)

The [Bindrune revision](#bindrune-distribution) supersedes the original
distribution identity and manifest version for new candidates.

## Problem and options

A disconnected user must verify the same bytes a maintainer reviewed. A
contributor must be able to rebuild without a registry. [D19](D19-hybrid-dependencies.md)
settles source delivery and [D22](D22-native-preview.md) settles runtime
eligibility. Neither authorizes publishing a particular set of files.

| Path | Identity across approval | Offline use and cost |
|---|---|---|
| Rebuild from a tag during publication | Source alone cannot identify the reviewed archive | Simple pipeline, second build and validation required |
| Publish binaries with ordinary source only | Binary pins can match | Leaves contributors dependent on registry access |
| Promote one immutable inventory including offline source | Reviewer and publisher compare every digest | Extra archive, retention and independent verification |

Choose the third path. Separate read-only build, independent verification
and a protected publisher. Validate reproducibility using independent test
generations, then select one byte set for promotion. Never rebuild in the
publisher. Keep the trusted release policy outside candidate control.

## Scope and consequences

The first alpha accepts only independently qualified standalone targets.
Linux x64 is the starting candidate. [D24](D24-macos-qualification.md)
defines an optional macOS input. Freeze the verified target set before
SF-08C. A missing optional row cannot delay a verified target. An empty set
blocks release. Windows, third-party plugins and automatic updates are out.

Adopt the experimental v1alpha1 manifest, separate checksums and a detached
maintainer decision. Treat signing as a byte-changing operation before final
verification. Never copy unsigned approval to signed bytes. Re-download and
retest the published set. A failed observation requires a public warning and
a new version for changed bytes. Retain failed evidence.

## Validation and review

Require [48 cases](../bootstrap/sf-08/cases.json) and [four handoffs](../bootstrap/sf-08/handoff.md).
Reopen on format, trust, target, toolchain, signing or publication changes.
Withdraw a candidate by invalidating its acceptance record. Supersede the
format explicitly for incompatible changes. There is no existing manifest
to migrate. The CLI and SDK are unchanged.

The [governance](../../GOVERNANCE.md) feedback window remains open for seven
days by default. The lead records the outcome, independent checks and any
dissent before public adoption. No release rights are granted here.

## Bindrune distribution

**Accepted for specification only · 31 December 2026 UTC · @jwill824**

[Proposal #191](https://github.com/Thingstead/bindrune/issues/191) ·
[Lead disposition](https://github.com/Thingstead/bindrune/issues/191#issuecomment-8257806449) ·
[SF-08 distribution contract](../bootstrap/sf-08/README.md#bindrune-distribution)

For new candidates supersede the original archive identity and release
manifest version. Specify one native `bindrune` per eligible target, matching
source archives and a strict v1alpha2 release manifest. Retain v1alpha1
only for historical verification under its original policy. Preserve the
immutable inventory, independent verification and detached decision above.

### Solo review and evidence

At [reviewed main d18f412](https://github.com/Thingstead/bindrune/tree/d18f412e08bda24a01e55dbfb1fa8f972bac1551),
the repository and Go module used Bindrune. Independent inspection confirmed
both command entry points and legacy names in packaging, the schema and the
Linux harness. Frozen checks, backlog preview and 65 SF-08 tests passed on
that baseline. They establish no eligibility for renamed bytes.

GitHub showed only @jwill824 as collaborator, contributor and PR author.
There were no objections on #191. Under the [solo-maintainer process](../../GOVERNANCE.md#solo-maintainer-process)
the lead decided early so SF-08 and the [clean-machine walkthrough](https://github.com/Thingstead/bindrune/issues/16)
can share one contract independently of workspace migration. Keeping legacy
archives would disagree with the documented command. Dual names duplicate
installation paths. Strict version selection prevents mixed inventories.
Consumers must update filename, extraction and manifest checks before use.

Keep feedback open through the end of 7 January 2027 UTC. Consider later
comments and reopen for objections or new evidence. Implementation needs
separate review and acceptance. No version reservation, retention, signing,
workflow dispatch, workspace change or publication is authorized.
