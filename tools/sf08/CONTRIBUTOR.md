# SF-08B · Disposable contributor rehearsal

**Offline harness only. Real execution blocked without an independent
controller.** [D19](../../docs/decisions/D19-hybrid-dependencies.md) and
[SF-08](../../docs/bootstrap/sf-08/README.md) require an externally enforced
network boundary. Restricted shell access, an empty PATH and Go settings
do not demonstrate denial or the absence of attempts.

Run only the [synthetic controls](test_contributor.py) with the existing
frozen environment. They use inert header bytes and a simulated runner.
They never invoke Go, launch a packaged command or contact a registry.

```sh
uv run --offline --frozen python -m unittest tools.sf08.test_contributor
```

## Handoff from A

The [controller](contributor.py) accepts the immutable managed bytes and
independent reference described in the [native rehearsal](NATIVE.md).
Use the in-memory pair before disposal or independently supplied exact
inputs. The previous digest-only summary cannot recover the archives.
Keep the original recipe, D22 observation status, member and artifact
pins together. A pending observation stays pending. Never promote it.

A trusted preparer supplies the revision, single native target, reviewed
recipe digest, native toolchain and prerequisite digest, and complete
target-specific tested package list relative to the module. Verify the
package list independently before use. The historical Linux verifier has
23 tested packages at this revision. Do not infer another platform's list
from that result or accept a list derived from test output.

- **S05** checks raw sizes and SHA-256 for both source archives. At
  `ae3b7ac44f2fc9533f367f5fd8831a68da0c23cf` require the original
  M1a source pins as well. Verify the complete v1alpha2 inventory with
  [independent expectations](artifact_check.py) before any command.
  Use [bounded extraction](distribution.py) into a fresh private tree
  outside Git for every phase. Compare ordinary and offline trees, vendor,
  notices and licenses. Require the current module, toolchain, require
  blocks, vendored versions and go.sum entries to agree. Check each h1
  payload for canonical Base64 encoding of a 32-byte digest. This checks
  syntax and membership. The narrow
  project-specific checks do not regenerate dependencies or substitute
  for A's authenticated source and vendor verification.
- **S07** comes first on an isolated copy. Omit only the vendored MCP SDK
  package. Require exit 1, no binary, no stdout and the exact missing-package
  diagnostic naming the SDK package and vendor mode. An unrelated failure
  does not count. The separate synthetic registry-denial control belongs to
  the external controller. No network probe is provided here.
- **S06** uses independent intact extractions for
  `go build -mod=vendor -o <scratch>/bindrune ./cmd/bindrune` and
  `go test -mod=vendor -count=1 ./...`. Use fresh homes, temporary
  directories and previously absent GOPATH, build and module caches every
  time. Reject changed sources, nonempty module caches, missing or cached
  package results, duplicates and unexpected output. Verify the contributor
  executable header and digest against its own observation and check its
  Go 1.26.12 metadata. A Git-free build has no native checkout stamp.
  Keep both executable digests separately. Equality is not required.

## External adapter contract

No operational adapter is installed. There is no shell fallback, command
line switch, environment variable or submitted receipt that enables a run.
An independently reviewed adapter is trusted code and must establish its
own authority outside the archives. Its observations are a protocol between
trusted components. The harness cannot authenticate a dishonest adapter.

1. Before each invocation, prepare the exact job under a new challenge.
   Independently check host OS and architecture, Go and compiler identity,
   prerequisites, absence of installed Bindrune, unprivileged isolation,
   read-only source and toolchain and private writable scratch. Linux
   AMD64 requires CGO disabled. Darwin ARM64 requires a separately reviewed
   native toolchain with CGO enabled. Deny egress before startup, prove
   detection with a separate controlled synthetic request, and bind the
   observer record to the job. Supply a fresh challenge-bound record
   digest for each invocation, even when sharing observer software.
   Return no guard if proof is unavailable.
2. Execute only the supplied argument vector, working directory and clean
   environment, resolving Go and prerequisites from the pinned toolchain
   without inherited PATH, credentials, caches or downloads. Bound output,
   duration and resources externally. Observe the whole process tree through
   teardown. Report the exact exit and streams, attempts, downloads and
   completeness under the same guard. For a successful build return the
   observed SHA-256 and `go version -m` output for those exact bytes under
   the same protection. Never execute the rebuilt binary here.
3. Preserve the independent control and invocation records, failures and
   cleanup evidence outside disposable trees. Any missed control, drift,
   timeout, incomplete coverage or observed attempt blocks progression.
   Never reuse partial results. The summary contains digest references and
   separate native and contributor identities. It always declares
   `eligible=false`.

S08, runtime demos, Linux harness changes, clean-machine verification,
qualification and freeze remain downstream. To withdraw, stop consuming
the harness and remove only this guide, the contributor module and its
tests. Preserve earlier inputs and evidence.

## Synthetic controller sequence

Run the [in-memory controller tests](test_controller.py) alongside the
contributor fixtures.

    uv run --offline --frozen python -m unittest tools.sf08.test_contributor tools.sf08.test_controller

The simulated Darwin ARM64 fixture binds each job to one preflight receipt,
then links the result and both sets of controls to an ordered phase record.
The test wrapper checks the report and disposal before allowing a simulated
closure. A missed registry denial, a replayed challenge, a changed job or
an abandoned lease stops the sequence. Failed attempts cannot resume.

These fixtures use same-process fingerprints and an 8192-byte test bound.
They model event loss, lease expiry and cleanup using injected values.
They establish no network enforcement, independent custody, durable replay
protection or target readiness. The operational gate remains closed.
Withdraw this section and the test module together to remove the model.
