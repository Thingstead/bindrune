# SF-08A · Private preview assembly

[Contract](../../docs/bootstrap/sf-08/README.md) · [Cases](../../docs/bootstrap/sf-08/cases.json) · [Handoff](../../docs/bootstrap/sf-08/handoff.md)

For new Bindrune rehearsals, start with [v1alpha2 packaging](#bindrune-v1alpha2-rehearsals).
The historical assembly and acceptance commands below use v1alpha1.
Keep their outputs under the original policy.

Use a trusted clean checkout, a prepared [Go module cache](../../CONTRIBUTING.md)
and the locked Python environment. Keep the runtime externally offline during
assembly. No command here reserves a tag, authorizes promotion or publishes.

## Rehearse one target

Use Linux x64 with `CGO_ENABLED=0` or native macOS ARM64 with `CGO_ENABLED=1`.
Use a fresh private output directory outside the checkout. The target named
on the command line must be an unused alpha tag in the local tag snapshot.

```sh
export GOWORK=off GOTOOLCHAIN=local GOPROXY=off GONOPROXY=none
export CGO_ENABLED=0  # Linux x64
uv run --frozen python -m unittest -v tools.sf08.test_candidate
work=$(mktemp -d)
sha=$(git rev-parse HEAD)
uv run --frozen python -m tools.sf08.candidate rehearse "$sha" v0.1.0-alpha.1 "$work/linux"
(cd "$work/linux/assets" && sha256sum --check --strict SHA256SUMS)
```

On macOS use `shasum -a 256 -c SHA256SUMS`. The rehearsal runs two independent
local full clones, checks native headers and clean Go stamps, verifies modules,
vendors outside the clones and compares both generations. Git blobs and modes
supply ordinary source. Only the generated vendor tree extends offline source.
Sorted regular members use POSIX PAX for long paths. Directory prefixes are
implicit. Native notices embed the complete license, patent and notice texts
under their relative path headings. Review redistribution terms before release.

Inspect `build.json` for the recipe, both generations and the distinction
between the single-file D22 archive hash and the four-file distribution hash.
The sample manifest in `assets/` points to **simulated** qualification evidence.
Its checksums demonstrate consistency only. Never promote this demonstration.

## Assemble reviewed inputs

Refresh the trusted main and tag snapshots separately. For each eligible
target use a private copy of its rehearsal directory. Replace the synthetic
`qualification.json` in the copy with the independent D22 decision from the
maintainer. Keep the original copy. The reviewed JSON must be UTF-8 with sorted
keys, compact separators, JSON ASCII escapes and one LF. It contains these fields.

- `target`, `revision`, `cliSHA256`, `archiveSHA256` and `prerequisites` match the build exactly.
- `mode=standalone`, `event=push`, `evidence=native`, `status=qualified`, `cleanup=ok`.
- `reviewed`, `control` and `observer` are true. `gates` maps Q01 through Q12 to `pass`.

Obtain the digest of the following review file from the independent reviewer
over a trusted channel. Placeholder values below deliberately fail validation.
The reviewer pins the entire build record including the tool recipe and both
generations. `usedTags` includes existing releases and reservations. The
review must precede freeze. Never derive authority from candidate files.

```json
{
  "main": "<full main SHA>",
  "tag": "v0.1.0-alpha.1",
  "frozen": false,
  "usedTags": [],
  "targets": {
    "linux/amd64": {
      "qualification": "<SHA-256 of reviewed qualification.json>",
      "build": "<SHA-256 of build.json>",
      "cli": "<independent executable SHA-256>",
      "archive": "<independent D22 archive SHA-256>"
    }
  }
}
```

```sh
uv run --frozen python -m tools.sf08.candidate assemble "$sha" v0.1.0-alpha.1 \
  "$work/candidate" --pins "$review_file" --sha256 "$trusted_digest" --input "$reviewed_linux"
```

For two targets add the reviewed `darwin/arm64` pin set and a second `--input`.
Use identical source compression environments. Conflicting source archives
block assembly. The input snapshots must remain immutable throughout the run.
Retain the independent pins and pass `recipe.json`, target records, both
generation results and `assets/` to SF-08B. B must independently inspect the
bytes, rerun the demos and verify the live authority before freeze. A failed
run or a stale review invalidates the entire output. Discard it and restart
in a new directory. To reverse this tooling change, revert the PR and discard
private rehearsals. No repository, tag or publishing state requires migration.

## SF-08B · Independent offline acceptance

Use the trusted verifier checkout at the intended revision. The current
backend supports the Linux x64 standalone subset. An empty set, extra target,
transformation, missing proof or changed bytes block this path. A reviewed
SF-17C row requires a new provisional inventory and native distribution
verification before inclusion. Leave macOS and Windows excluded for now.

Run the unit controls with the prepared cache and the same tool versions as
A. The runner-only rehearsal consumes the private output of the example above.

```sh
uv run --offline --frozen python -m unittest -v tools.sf08.test_verify tools.sf08.test_demos
uv run --offline --frozen python -m tools.sf08.verify "$sha" "$work/linux" --rehearse
```

Rehearsal uses an untrusted snapshot of the synthetic files for consistency
and exercises the controls on a disposable GitHub-hosted Linux x64 runner.
It cannot produce accepted evidence. Use a separate clean runner for actual
acceptance. The verifier requires Docker, a static C compiler setup and the
pinned Go toolchain. It never executes candidate scripts on the host.

- **S05 and V01** check every digest, revision, recipe, ELF header and member
  before staging. Reconcile ordinary source with Git and the offline copy
  with the ordinary tree plus vendor. Check the module and license inventory.
- **S06–S08** mount the staged source and Go tree read-only into a scratch
  image. Each build or test gets a new temporary filesystem and empty caches.
  Require the missing SDK control to fail specifically under vendor mode,
  then build and run uncached tests with the complete tree. Require one fresh
  pass per package in the reviewed `PACKAGES` inventory. When adding a tested
  package, update that inventory in the same change. The unit controls compare
  it with the trusted checkout’s Linux x64 test packages. Replay the demos
  on the resulting executable in the toolchain-free runtime.
- **V02–V07** use the [SF-09E guard](../../spikes/sf09e/linux/guard.c)
  in independent network-disabled scratch containers. Require socket and
  connect probes to die with SIGSYS under the inherited syscall policy.
  Recheck help, discovery, explanation, both MCP protocols and relocated
  recall with and without hook files. Fixture mounts and binaries are
  read-only. Require clean exits, no hook markers, no surviving children
  and unchanged inputs. Preserve the report and hosted job log together.
- **V08** compares final files to external pins and both generation records.
  The unsigned recipe is the only supported path. Changed or signed bytes
  require fresh evidence and a separately reviewed transformation path.

### Protected handoff

Obtain an independently reviewed JSON object mapping every candidate-relative
file path to its lowercase SHA-256, including the complete assets directory,
recipe, build record and reviewed qualification. Obtain its exact byte digest
from the protected reviewer channel. Never compute the trusted value from
the candidate delivery. Verify an up-to-date main checkout and run

```sh
uv run --offline --frozen python -m tools.sf08.verify "$sha" "$candidate" \
  --pins "$pins" --sha256 "$pins_digest" > "$work/observation.json"
```

Stop for independent review of the observation, controls, evidence origin
and current authority. Only after explicit acceptance, supply the reviewed
observation digest from the protected channel. The reviewer owns these pins.
The verifier does not authenticate the reviewer or grant publication rights.

```sh
uv run --offline --frozen python -m tools.sf08.verify "$sha" "$candidate" \
  --pins "$pins" --sha256 "$pins_digest" --freeze-report "$work/observation.json" \
  --accepted-sha256 "$accepted_digest" > "$work/frozen.json"
```

Retain the frozen record, exact input files and accepted report together for
C. If any check fails, withdraw the candidate, preserve sanitized diagnostics
and repeat from a fresh directory. Revert the B tools and CI calls together
to remove the verifier. No release or tag needs to be reversed.

## Candidate review

Use the [Linux freeze checklist](FREEZE.md) to move from a disposable run
to independently reviewed files. The [SF-08C rehearsal](REHEARSAL.md)
exercises approval and reservation with synthetic inputs only.

## Bindrune v1alpha2 rehearsals

All paths here stop before qualification. The [native comparison](NATIVE.md)
checks two clean generations. The [manual Linux workflow](PACKAGE-WORKFLOW.md)
uses package-only mode and uploads no artifacts. The [synthetic handoff](HANDOFF.md)
tests the producer and reader separately from any GitHub transport.

The [contributor harness](CONTRIBUTOR.md) requires an external boundary
for real execution. The [Linux design](LINUX-CONTROLLER.md),
[checkpoint prototype](OPERATIONAL-EVIDENCE.md) and
[reservation tests](RESERVATION-RECOVERY.md) model controls with synthetic
evidence. Run the full suite on a prepared macOS or Linux checkout with
Go 1.26.12, cached modules, Bash and OpenSSL with Ed25519 support.

    GOTOOLCHAIN=local GOPROXY=off GONOPROXY=none uv run --offline --frozen python -m unittest tools/sf08/test_*.py

The [offline directory comparison](OFFLINE-VERIFY.md) exercises separately pinned
Linux v1alpha2 fixtures and the SF-16 recovery examples without launching a binary.

### Distribution helpers

[Distribution helpers](distribution.py) exercise the
[Bindrune contract](../../docs/bootstrap/sf-08/README.md) separately from
the historical commands above. Run the [offline tests](test_distribution.py)
from the repository root in the prepared environment.

```sh
uv run --offline --frozen python -m unittest tools.sf08.test_distribution
```

1. Supply an independent `Profile` with `Policy.BINDRUNE`, the ordered target
   tuple, version, source revision, recipe digest and per-target D22 and
   executable digests. The Linux-first example uses `("linux/amd64",)`.
   Keep trusted selection outside the submitted inventory. Historical
   v1alpha1 bytes remain readable under their original policy only.
2. `build` consumes already prepared binary, release guide, notice, source
   and vendor snapshots. It returns only in-memory bytes. The three Linux
   archives plus canonical manifest and checksum list form five managed
   files. A second target adds one archive. Require a unique module path
   and matching version in both the Go vendor inventory and the reviewed
   notices table. Reject unsupported headers including replacements.
   Use the existing SF-09E
   single-file format only for qualification. Supply the independently
   pinned executable itself to the distribution builder.
3. Pin the Python and zlib versions in the reviewed recipe. Use sorted
   ASCII relative paths, PAX path records for long names, zero owner IDs
   and timestamps, empty owner names, regular files, implicit directories
   and gzip level 9 with no filename. Paths allow letters, digits, dot,
   underscore, plus and hyphen in components. Reject aliases and unsafe
   components. Local bounds are 64 components, 255 bytes each and 1,024
   bytes per relative path. Preserve source executable modes. Run twice
   from independently supplied inputs and compare every managed byte.
4. Before `extract`, supply independent `pins` mapping each managed basename
   to (size, SHA-256), and `members` keyed by target, `source` and
   `source-offline`, mapping relative filenames to (mode, size, SHA-256).
   Supply positive inclusive `Limits` for aggregate stored bytes, aggregate
   expanded tar bytes including padding, total files and individual member
   bytes. These are caller policy inputs. Never derive them from downloads.
   The synthetic fixtures recalculate selected pins to test deeper checks.
5. Use `extract` as a context manager with one selected target or source
   and a resolved, absolute, caller-owned private parent (0700) under
   exclusive control. All managed files and all trees must verify first.
   The reader derives exact PAX headers and bounded decompression sizes
   from the independent inventory. No archive-supplied path is followed.
   The returned tree exists only inside a fresh 0700 staging directory.
   The helper rechecks files and modes before yielding and removes that
   attempt on exit, including failure. Preserve original evidence outside
   staging. Retry only with fresh verified inputs.

The tests use inert header bytes, simulated pins and synthetic license
text. They establish neither executable validity nor permission to run.
Inputs must already fit memory. Limits constrain the supplied inventory
and expansion, not total process memory. Source export, reviewed license
completeness, toolchain verification, authenticating the independent
channel and native qualification remain separate. On withdrawal remove
the dependent rehearsal workflow and tests with the integration. Preserve
the historical commands and evidence.
