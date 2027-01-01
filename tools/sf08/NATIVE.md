# SF-08 · Offline native build and artifact comparison

[Distribution contract](../../docs/bootstrap/sf-08/README.md) ·
[Local packager](README.md) · [Rehearsal](native_rehearsal.py) ·
[Independent byte expectations](artifact_check.py) · [Controls](test_native_rehearsal.py)

**Rehearsal only.** The [manual Linux workflow](PACKAGE-WORKFLOW.md) uses
`--package-only` to skip the help launch and emit a limited digest report.
The local example below retains the help check.

Use the reviewed tools in a trusted checkout,
a prepared Go 1.26.12 cache and the frozen Python environment. Supply a
reviewed full commit matching local HEAD. Both clean clones contain the
committed revision only. Uncommitted integration code stays in the
controller checkout. Its helper and schema digests appear in the recipe.
Never use this process to select, retain, approve or publish a candidate.

## Repeat on an authorized native host

For the local macOS ARM64 example, start with the pinned Go toolchain on
PATH and the existing project virtual environment. The last command
compiles the checked-out command twice and runs only the verified
distribution's top-level help. The example SHA belongs to the D23
specification branch. It has no protected-main or release standing.

```sh
export PATH="$(dirname "$(mise which go)"):$PATH"
export GOTOOLCHAIN=local GOENV=off GOWORK=off GOPROXY=off GONOPROXY=none
uv run --offline --frozen python -m unittest tools.sf08.test_native_rehearsal
env -i HOME="$HOME" PATH="$PATH" GOMODCACHE="$(go env GOMODCACHE)" \
  GOTOOLCHAIN=local GOENV=off GOWORK=off GOPROXY=off GONOPROXY=none \
  GOVCS='*:off' GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null \
  GIT_ALLOW_PROTOCOL=file GIT_TERMINAL_PROMPT=0 CGO_ENABLED=1 \
  .venv/bin/python -B -m tools.sf08.native_rehearsal \
  ae3b7ac44f2fc9533f367f5fd8831a68da0c23cf darwin/arm64
```

Linux AMD64 requires an actual Linux AMD64 host, `CGO_ENABLED=0` and
`linux/amd64`. Cross-builds cannot stand in for native results. The
illustrative version reserves nothing. A missing cache file, unsupported
dependency layout, failed check or toolchain mismatch stops the comparison.

## What the result means

- Two private local Git clones have separate object copies, detached
  checkouts, homes, build caches and module caches seeded from the prepared
  lowercase dependencies in go.sum. Verify the modules, clean status and
  Go build stamp. The build uses `-trimpath -mod=readonly -buildvcs=true`
  and `./cmd/bindrune`. Record the single-file SF-09E digest separately.
- Before receiving the distribution, the reference pass checks checkout
  bytes against Git blobs. It independently computes member pins and
  reconstructs the expected compressed bytes, manifest and checksum list
  without calling the distribution builder. The producer exports Git
  objects and builds five managed files in memory. Both executable and
  single-member hashes must agree across generations.
- The reader compares all five raw sizes and digests against the reference
  before extracting. It verifies the four-file native tree and both source
  trees, including staged file modes and bytes. Apply local inclusive
  bounds of 128 MiB stored, 256 MiB expanded, 8,192 logical members and
  64 MiB per member. These bound the supplied inventory, not total memory.
  Recheck the staged executable stamp and digest before invoking
  `./bindrune --help` with an empty PATH. Check exit, identity, usage lines
  and empty diagnostics. No downloaded code or user-supplied archive runs.
- The JSON summary contains only rehearsal identities and measurements.
  The manifest qualification field binds a pending, unreviewed local
  observation. It provides no D22 evidence. No signing, retention, tag
  operation, assembly workflow, external service or publisher is involved.

Both passes share the host, user, trusted code, dependency seed, guide,
notice generation, archive libraries and toolchain. This checks bytes
independently of producer output. It supplies no independent custody,
external authentication, monitored network denial, clean-machine launch,
offline source rebuild or Q11/Q12 disposition. Keep every qualification
gate in place. No result transfers to a different revision or platform.

On failure preserve the diagnostic and any comparison record separately.
Temporary clones, caches, archives and extracted trees are discarded on
normal return and exceptions. Before removing the helper and verifier,
withdraw the dependent workflow and account for the contributor harness
and handoff tests. Preserve earlier evidence and historical commands.
