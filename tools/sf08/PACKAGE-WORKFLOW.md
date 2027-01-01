# SF-08 · Read-only hosted packaging rehearsal

**Prepared for review only. No dispatch or artifact retention authorized.**
The [manual workflow](../../.github/workflows/rehearse-bindrune-linux.yml)
is separate from retention and acceptance. It needs the reviewed v1alpha2
implementation, local handoff and tests in the same protected main revision.
Uncommitted changes in a development worktree are invisible to the runner.

## Admission and scope

Only a first manual attempt on protected main in Thingstead/bindrune with
the expected owner and repository IDs can enter the job. The sole input
is the full lowercase commit SHA. The job compares it to the event SHA,
checkout and fetched main tip. A failed job condition skips the job. A
skipped job supplies no evidence. The fetched tip represents checkout time.
There is no claim of continuing freshness or unused version status.

The job requests contents read only. It pins the existing checkout, Go and
uv actions by full commit, disables credential persistence and action caches,
and uses ubuntu-24.04 x64. The 45-minute job timeout is provisional. Python
and Go preparation require connectivity. Only the preparation step enables
the public Go proxy and checksum service. Review the locked inputs and
toolchain separately before any hosted use.

## Expected output

The [synthetic handoff](HANDOFF.md) runs as a test. The separate native
comparison uses the [rehearsal helper](native_rehearsal.py) with
`--package-only`. It builds cmd/bindrune twice from clean local clones at
the same revision with Go 1.26.12 and CGO disabled. Each generation uses
private caches seeded from the prepared inputs. The reference pass derives
archive and member expectations independently of the producer. Compare
the CLI and single-file archive digests and verify the five managed files
and their extracted trees. A mismatch fails the job.

The helper skips the executable launch and reports the revision, target,
recipe and executable hashes, five file sizes and hashes, and eligible=false.
The existing [local rehearsal](NATIVE.md) retains its help check by default.
The illustrative alpha version is unreserved. Only normal Actions logs
remain visible, including tool versions, image identity and diagnostics.
The job exports no artifact, cache, signing request, tag or release. No
producer output is handed to another job.

This is a shared-runner build comparison. Go download settings establish
no external network boundary. A successful comparison provides no independent
custody, S05–S08 rebuild evidence, clean runtime, hosted ZIP compatibility,
D22 qualification, freeze or authority to publish. Require separate approval
before dispatch and before changing any of those boundaries.

## Local checks and withdrawal

    actionlint .github/workflows/rehearse-bindrune-linux.yml
    uv run --offline --frozen python -m unittest tools.sf08.test_package_workflow

The [tests](test_package_workflow.py) inspect the workflow and use synthetic
generations without a build. Withdraw the new workflow, guide and test
module together and revert only the package-only option in the helper.
Leave all prior artifacts, controls and historical workflows in place.
