# SF-16 · Install, move and recover a Bindrune preview

**Walkthrough draft for [#16](https://github.com/Thingstead/bindrune/issues/16). All release checks are pending.** No preview download is offered here. To try the source build today, use [the contributor example](../../../CONTRIBUTING.md#run-the-offline-go-slice). It cannot satisfy this walkthrough.

You will answer a question after moving two repositories. Does the Homebrew formula still point to the Git Shelf archive that someone reviewed? Keep the decision separate from the files it describes. Bindrune can explain what was recorded even if neither repository is available.

## 1. Verify before installing

Stop here until an actual release, tested offline instructions and a separately trusted verifier are available for your native target. Use a clean, nonprivileged account. Do not install over another command, change PATH or use an Actions rehearsal, source archive or single-executable qualification archive.

1. Before going offline, obtain the reviewed release notes, trusted tool versions, independently authenticated [SF-08 inventory](../sf-08/README.md#artifact-contract), matching files and the synthetic examples below at the same revision. Check the exact repository, tag, revision, target and approved target list. An example name such as `bindrune_0.1.0-alpha.1_linux_amd64.tar.gz` is illustrative. Never infer platform support from it.
2. Disconnect. From the download directory, use the trusted digest tool specified for the target. For example, on Linux with GNU coreutils the following prints SHA-256 values for comparison. Set `archive` to the independently approved local archive filename first.

```sh
sha256sum -- release-manifest.json SHA256SUMS "${archive:?approved archive name required}"
```

3. Compare sizes and hashes to the independent record. An adjacent checksum list alone cannot prove origin. Follow the release-specific verifier procedure for the full inventory, strict v1alpha2 manifest and checksums, member and expansion limits, native format and safe extraction of the same verified bytes. Refuse extra entries, duplicates, links, wrong modes or escaping paths before writing any member. Never run an archive script or substitute a generic unpack command.
4. Install by extracting into fresh private storage with no overwrites. Require only `bindrune/` with `bindrune` (0755), `LICENSE`, `THIRD_PARTY_NOTICES.md` and `README.md` (0644). Recheck the executable digest, native header, modes and exact members. Record this installation's identity for removal. On mismatch stop before launch, preserve the failure record and isolate only this attempt's output.

From the verified `bindrune/` directory, expect **Bindrune by Thingstead** and usage on standard output.

```sh
exe="$PWD/bindrune"
./bindrune --help
```

## 2. Discover and explain

Use a fresh private directory outside the installation. Set `examples` to the absolute path of the reviewed offline copy of `docs/bootstrap`. Keep these variables in the same shell. Run blocks in order and stop on errors. Only the setup commands below write synthetic files. Never execute the formula or fetch its URL.

```sh
: "${examples:?reviewed offline examples required}"
demo=$(mktemp -d) || exit 1
mkdir -p "$demo/app/web" "$demo/tap/Formula"
printf '{}' > "$demo/app/web/package.json"
touch "$demo/app/web/package-lock.json" "$demo/app/web/pnpm-lock.yaml"
cat > "$demo/tap/Formula/git-shelf.rb" <<'FORMULA'
class GitShelf < Formula
  url "https://github.com/Thingstead/git-shelf/releases/download/v1.0.0/git-shelf.tar.gz"
end
FORMULA
"$exe" discover --repo "demo/app=$demo/app" --repo "homebrew-tap=$demo/tap"
"$exe" discover --repo "demo/app=$demo/app" \
  --profile "$examples/sf-05/reviewed.json" --format json
"$exe" explain git-shelf --repo "git-shelf=$demo/app" \
  --repo "homebrew-tap=$demo/tap" --source Thingstead/git-shelf --format json
```

Two lockfiles make the manager ambiguous. The [reviewed profile](../sf-05/reviewed.json) selects pnpm for the synthetic discovery ID `demo/app` and [keeps both observations](../sf-05/resolved.json). The explanation uses the Git Shelf decision's IDs for the same directories. Compare [the reference](../sf-04/matched.json). A literal URL confirms a relationship. Installation and publication remain unknown.

## 3. Restore only reviewed knowledge, then rebind

Transfer just [D-001](../sf-07/knowledge/decisions/D-001/decision.yaml) and its [rationale](../sf-07/knowledge/decisions/D-001/rationale.md) in the original directory layout into a fresh knowledge root. For the synthetic example, copy the reviewed knowledge tree. Do not transfer caches, permissions or checkout bindings.

```sh
mkdir "$demo/recovery"
cp -R "$examples/sf-07/knowledge" "$demo/recovery/knowledge"
knowledge="$demo/recovery/knowledge"
"$exe" recall D-001 --knowledge "$knowledge" --format json
```

Expect [unavailable, unbound](../sf-07/unbound.json). The rationale remains readable as untrusted text. No grant is restored. Now relocate the disposable checkouts and explicitly select both new roots. Keep all three roots disjoint.

```sh
mv "$demo/app" "$demo/recovery/producer"
mv "$demo/tap" "$demo/recovery/distributor"
recall_tap() {
  "$exe" recall D-001 --knowledge "$knowledge" \
    --repo "git-shelf=$demo/recovery/producer" --repo "homebrew-tap=$1" \
    --source Thingstead/git-shelf --format json
}
recall_tap "$demo/recovery/distributor"
```

Expect [confirmed, identical](../sf-07/confirmed.json). If a root is inaccessible, stop and review the binding. Never search siblings or grant broader access to recover a match.

## 4. Recognize stale evidence

```sh
cp -R "$demo/recovery/distributor" "$demo/changed"
printf '# review\n' >> "$demo/changed/Formula/git-shelf.rb"
recall_tap "$demo/changed"
mkdir "$demo/missing"
recall_tap "$demo/missing"
recall_tap "$demo/never-created"
```

The extra comment changes the digest. Expect `stale` with `content_changed` even though the reference remains confirmed. The intact empty tap gives `stale` with `missing`. The last command selects a nonexistent checkout inside this private example. Expect `unavailable` with `unreadable` because the root cannot be bound. On each approved target also repeat with a separately prepared access-denied synthetic checkout under a nonprivileged account. Require independent evidence of denial and the same unavailable result. Never alter permissions on a real checkout. Preserve the rationale and review the changed input before updating knowledge. A completed recall can exit zero in all these cases. Read the verification fields. See [recovery outcomes](../sf-07/README.md#one-observation).

## 5. Uninstall without losing work

Leave the installation directory. Match its identity and contents to the installation record again. Stop on an unknown file, replacement or link. Remove only those four verified files and their now-empty private distribution directory using the reviewed target instructions. Confirm the recorded executable path is gone. Leave other commands, shell bindings, workspaces, checkouts and knowledge intact. Retain the decision and compare its bytes with the originals. To reinstall, repeat verification in new private storage.

## Verification matrix

Every row needs an independent observation on the **actual released bytes** for each supported target. All rows start **pending**. Record the target, clean environment, release and tool pins, exact commands, exit codes, redacted outputs, before/after inventories and assessor. Keep private paths and raw evidence out of public reports.

| Check | Required observation | Stop or investigate |
|---|---|---|
| V1 · Trust | Independent metadata, archive and executable pins match | Missing trust record, wrong target or mixed profile |
| V2 · Containment | Malformed synthetic controls rejected before extraction, valid four-file install isolated | Any partial write, alias or overwrite |
| V3 · Launch | Native help works offline without a developer toolchain | Wrong command or network dependency |
| V4 · Discovery | Both roots scanned read-only, ambiguity and reviewed selection preserved | Silent selection, execution or checkout mutation |
| V5 · Reference | Formula location, digest, tag and archive match | Inferred installation or publication |
| V6 · Restore | Only reviewed knowledge needed, unbound, no grants or leaked original path | Implicit binding or lost rationale |
| V7 · Relocation | Both new roots explicitly selected, historical evidence confirmed | Old location or derived cache required |
| V8 · Drift | Changed and absent inputs distinguished from unreadable roots | Success inferred from exit code alone |
| V9 · Removal | Only this installation removed, knowledge and unrelated files unchanged | Unknown ownership or collateral change |

Before publication replace the illustrative filename and supply the tested verifier invocation, tool versions and removal steps for each target. [SF-08](../sf-08/README.md) and the [M1 exit demonstration](../M1.md#proposed-acceptance-demo) remain separate obligations.
