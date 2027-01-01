# SF-08 · Verify and package the offline Bindrune preview

[Issue #8](https://github.com/Thingstead/bindrune/issues/8) · [D23](../../decisions/D23-preview-integrity.md) · [Tooling](tooling.md) · [48 cases](cases.json) · [STEAD handoffs](handoff.md) · [Parallel macOS work](../sf-17/README.md)

**Specification only.** A user can verify and unpack Bindrune without an account,
model, package manager or developer toolchain. A contributor with the pinned
Go toolchain can build and test the offline source without registry access.
The proposed first preview is `v0.1.0-alpha.1`. No tag or release exists by
virtue of this document.

## What the Linux rehearsal demonstrated

[PR #194](https://github.com/Thingstead/bindrune/pull/194) added the v1alpha2
packaging and verification path. At [309a453](https://github.com/Thingstead/bindrune/commit/309a453d5325c9356b5856627c4c77ae79a2865d),
[the hosted comparison](https://github.com/Thingstead/bindrune/actions/runs/53086227014)
matched two native Linux AMD64 builds. The [package-only workflow](../../../tools/sf08/PACKAGE-WORKFLOW.md)
skipped executable launch, uploaded no artifacts and reported `eligible=false`.
The legacy retention and acceptance workflows remain separate. Independent
offline rebuilding, clean-machine verification and release approval remain open.

## Bindrune distribution

[D23 revision](../../decisions/D23-preview-integrity.md#bindrune-distribution)
defines the next distribution. The checked-in v1alpha1 schema, examples,
fixtures and tooling still describe the earlier rehearsal. Keep them and all
historical evidence under their original policy. Never promote that output
as Bindrune. Block new candidates until a separately reviewed implementation
aligns the schema, examples, recipe, packager, extractor, Linux harness,
verification, rehearsal, approval policy and installation guide.

The [v1alpha2 schema](release-manifest.v1alpha2.schema.json) and synthetic
[Linux](examples/v1alpha2/linux.json) and [Linux plus macOS](examples/v1alpha2/linux-macos.json)
examples exercise the new contract offline. Run `mise run check` and
`uv run --frozen python -m unittest tools.sf08.test_manifest` to check
both profiles and their rejection cases. The [manifest validator](../../../tools/sf08/manifest.py)
requires an independently selected historical or Bindrune profile and
an exact ordered target tuple. A Linux-only selection requires
`("linux/amd64",)`. A macOS-only inventory cannot satisfy it or a
two-target selection. The schema permits a nonempty supported subset,
but the submitted inventory cannot select that subset for the caller.
The validator checks structure, wire format, targets and filenames.
It cannot authenticate a pin, qualify a target or
authorize promotion. A packaging comparison does not authorize candidate assembly or release.

Use `Thingstead/bindrune`, module `github.com/Thingstead/bindrune` and
`cmd/bindrune`. Preserve the legacy source target, user-managed `tforge`
bindings and MCP identity. Public init uses `.tforge` at the reviewed
revision. Recheck and document actual behavior on the candidate. No
`.bind` activation, workspace conversion or alias installation follows.

Verify distribution name control and affected consumers. Check tags,
releases and reservations under both `Thingstead/thingstead-forge` and
`Thingstead/bindrune`. Require fresh protected-main inputs with separately
authorized retention. Match the run and head repository to owner 22893356
and repository 1503681681. Check both repository IDs on the artifact and
the exact new source name in the manifest. Stop on incomplete evidence or
conflicts. A redirect conveys no approval.

## Candidate selection and freeze

1. Select a full clean main commit, a previously unused alpha version and a
   reviewed recipe. Require the Go build stamp to name the selected commit
   and report an unmodified tree. Preserve the Git directory during native
   builds. Reject an unprovable revision, dirty source or version collision.
2. Start from the [Linux handoff](https://github.com/Thingstead/bindrune/issues/8#issuecomment-7890950097).
   It identifies a tested baseline, not reusable release hashes. Reconfirm
   the [D22 gates](../sf-09e/README.md#acceptance-gates) on the exact revision.
   Pin independent qualification evidence per target, including the CLI and
   qualification archive hashes, prerequisites and reviewed Q11/Q12 result.
3. SF-08A prepares a provisional inventory. SF-08B verifies every final archive
   and the [M1 demo](../M1.md#proposed-acceptance-demo). A reviewed SF-17 row
   can enter before freeze. Regenerate the inventory and rerun affected
   checks on the same revision. If the revision changes, begin again.
4. Freeze exactly the verified nonempty subset at B → C. Missing macOS
   evidence leaves Linux eligible. Exclude unqualified targets before
   creating the inventory. Reject any unauthorized entry in a submitted
   inventory. After freeze defer additions or explicitly discard the
   candidate and repeat selection and review. Never silently shrink the set.

## Artifact contract

Use version `X.Y.Z-alpha.N` without the tag's leading v. X, Y and Z are
nonnegative decimal integers without leading zeros and N starts at 1.
No build suffixes or stable versions in this profile. Prefix every archive
with `bindrune_<version>_` and append the exact suffix below.

| Suffix | Required contents |
|---|---|
| `linux_amd64.tar.gz` or `darwin_arm64.tar.gz` | Exactly one `bindrune/` root containing the executable `bindrune`, `LICENSE`, `THIRD_PARTY_NOTICES.md` and a reviewed release-specific `README.md` |
| `source.tar.gz` | Committed export under `bindrune-source/`, no generated vendor or Git metadata |
| `source-offline.tar.gz` | Same export under `bindrune-offline-source/` plus verified vendor, module inventory, licenses and notices per [D19](../../decisions/D19-hybrid-dependencies.md) |

For example, `bindrune_0.1.0-alpha.1_linux_amd64.tar.gz` contains
`bindrune/bindrune` (0755) and three data files (0644). The example
reserves no tag. Supply reviewed instructions outside the archive in the
release notes, available offline before extraction. Include tested tool
versions and commands, prerequisites, demos, limitations and removal.

Before disconnecting, obtain the expected names, sizes, SHA-256 pins
(including both metadata files and the executable) and member limits from
the independently authenticated maintainer-controlled SF-08 record for
this repository, revision, tag, target and policy. Require a trusted digest
utility such as `sha256sum` and a separately provisioned offline verifier
for strict inventory, bounded inspection, safe extraction and native checks.
Stop if instructions, tools or pins are missing. Adjacent checksums alone
cannot authenticate a download.

Build unsigned outputs twice from clean independent clones. Sort POSIX paths
by UTF-8 bytes. Normalize uid, gid and timestamps to zero, owner names to
empty, directories and executables to 0755 and data to 0644. Preserve
committed executable intent in source. Use deterministic tar headers, fixed
gzip implementation and level, no stored filename and zero gzip time.
Document long-path encoding and pin all tools in the reviewed recipe.
Compare source trees after removing their distinct root names. Require
identical independent archive hashes under the same recipe.

Compare all raw bytes against independent pins. Validate the manifest
and checksums. Inspect without writing members. Bound counts and expanded
sizes. Reject unexpected names, types, modes, aliases, absolute or traversing
paths, duplicates, links and devices before extraction. Extract those same
verified bytes only into fresh private storage with containment and no
overwrites. Recheck the inventory, native header, mode and executable digest
before running `./bindrune --help` from the extracted `bindrune/` directory.
The single-member SF-09E extractor cannot validate this distribution.
Never run extraction scripts. On failure preserve evidence, remove only
this attempt's staged artifacts and retry with freshly verified inputs in
a new private directory. Uninstall only the staged distribution. Preserve
user commands, bindings and workspaces. A version command would require
separate public contract review.

## Manifest and checksum rules

Trusted policy must select strict release manifest `v1alpha2`, product
`bindrune` and channel `alpha` for new candidates. Reject mixed versions,
products, archive names and roots. No automatic fallback. The historical
[schema](release-manifest.schema.json), [Linux example](examples/linux.json)
and [two-target example](examples/linux-macos.json) remain v1alpha1 only.
Their synthetic pins grant no eligibility. Require schema and semantic
validation under the selected policy.
The release format is independent of AdoptionPlan and MCP versions.

- Emit UTF-8 JSON with unique keys, no BOM and one final LF. Use sorted object
  keys and compact separators for generated bytes. The examples are formatted
  for reading. Hash actual bytes without parsing and reserializing at promotion.
- Require the exact schema version, repository, product, Go version and channel.
  Treat file sizes as positive whole bytes. Use lowercase hexadecimal hashes.
  Check the version embedded in every filename against the top-level version.
  Order selected binaries Linux then macOS, followed by ordinary and offline
  source exactly once each. Reject unknown fields, partial sets and extra assets.
- `recipeSha256` identifies the exact reviewed build recipe record including
  tool versions, flags, archive rules and any transformation. Each binary's
  `qualificationSha256` identifies the immutable reviewed D22 evidence record
  for its target and revision. Resolve both against independent records.
  Bind the executable to that evidence or a separately reviewed transformation
  from the qualified input to the verified final output.
- The manifest inventories archives only. Generate `SHA256SUMS` over those
  archives and `release-manifest.json`, sorted by basename in ASCII order.
  Each line contains 64 lowercase hex digits, two spaces, one basename and LF.
  The list excludes itself. Reject missing, repeated and unlisted managed files.
  Host-generated source links are outside the managed inventory and never
  substitute for either source bundle.

## Verification and authority

Use an independent verifier with read-only artifact access. Compare all
files against the protected expected inventory before use. Check native
execution on each actual platform without developer tools. Run the
[offline source procedure](../ENGINEERING.md#offline-source-bundle) separately
with the pinned compiler, empty caches and independently denied networking.
Record both outputs, control results and failures. Self-reported offline
flags alone cannot establish network denial.

Signing and notarization require separate authorization. Retain the unsigned
reproducibility evidence and bind any transformed output to the exact input,
tooling and identity. Recheck the distributed archive, executable and normal
download launch path after the last transformation. Only those final bytes
enter the candidate manifest.

The detached approval binds repository, revision, tag, target set, recipe,
complete asset names, sizes and hashes including the manifest and checksum
list, evidence and release-note digests, policy revision, named maintainer
and decision identity. Require a current, unrevoked decision under trusted
policy with single-use publication authority. No manifest, issue, example
or candidate workflow can approve itself. Any mismatch invalidates approval.

## Publication and recovery

Use a local recorder through C. D requires explicit release authorization.
Reserve the unused version, stage a draft, compare staged bytes and tag
target to the approved tuple, then publish the same bytes. Serialize
publication per repository and version. After an ambiguous response, read
back state before retrying. Resume only the same authorized operation with
matching evidence. Stop on conflict. Never overwrite a tag or released asset.

Download every managed asset from the advertised location into fresh storage.
Check against independent pins, then repeat native and source acceptance.
Record observation separately from publication. A failed download check
requires a warning, evidence preservation, a recommendation to use the last
verified release if available and a new version for corrected bytes.

## Regression and withdrawal

Retain all [48 cases](cases.json) across the [four handoffs](handoff.md).
Preserve historical fixtures. Exercise the same obligations on the new
profile, including wrong schema, mixed names in both directions, extra
executables, unsafe members, duplicate checksums, wrong modes, stale recipe
or D22 evidence and changed bytes. Require zero extraction on bad pins or
unsafe members and zero launches on failed verification. Verify clean retry
preserves user state. Historical verification must never permit promotion.

On withdrawal suspend promotion and invalidate the candidate and decision.
Preserve withdrawal and consumption history across policy restoration.
During C use the recorder to replay the identical withdrawn tuple after
rollback, then repeat with a consumed decision. Require refusal and zero
publisher writes in both cases. Block if history is unavailable. Repeat
selection and verification for a replacement. Never relabel frozen assets.
