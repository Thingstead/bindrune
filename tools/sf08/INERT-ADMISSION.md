# SF-08 · Can we independently attribute one inert upload?

**Offline simulation only. Hosted trial blocked.** The [disabled template and reader](INERT-TRANSFER.md) stay unchanged. The question is whether an independent reader could connect the approved source, first attempt, upload job and exact artifact even after interruption. No action runs here.

## Disposable exercise

Run `uv run --frozen python -m unittest tools.sf08.test_inert_admission tools.sf08.test_inert_transfer` with a prepared offline environment. The [tests](test_inert_admission.py) create synthetic records, wire bytes and temporary SQLite databases. The [model](inert_admission.py) has no GitHub connection or workflow entry point.

One journal represents exactly one fictitious approval for the public Bindrune inert-v1 fixture, manual dispatch, protected main, a maximum 65,536-byte transport and one-day lifetime. Times use UTC nanoseconds. Approval opens inclusively and expires exclusively for the transfer. Later readback must satisfy artifact freshness independently. No data in a ZIP authorizes a run.

1. Prepare a unique serial with independent SHA, workflow ID and file digest, distinct operator, approver and verifier. Allocate a run and job. Reserve once before producer activity. Check exact repository, owner, branch, event, attempt 1, approved operator and source, protection, no bypass, no pre-existing artifact and exclusive access.
2. Recheck the same binding and fresh tip immediately before hypothetical upload. Reject time reversal, reruns and drift. Keep the slot pending until assessed. Each claim first commits quarantine and the available run, attempt, job, artifact and digest hints in one SQLite transaction. Preserve conflicting receipt and service identities separately as unverified leads. Never authorize from these fields. An interruption between writes leaves the slot unusable. Cancelled, failed and uncertain attempts cannot be retried.
3. Compare an independently supplied step receipt with the approved serial and verifier, attempt-specific run and job, transfer step, artifact ID and raw digest. Cross-check the separate upload tuple and both service snapshots through the existing reader. Require creation within the approved job window, bounded readback, cleanup and confirmed expiry or removal. Never infer removal from a 404. Success only closes the simulation with `eligible=False`.
4. An unresolved attempt remains blocked. Preserve its identifiers, alert the owner and reconcile under separate authority. No deletion, retry or replacement. Reopening the same journal preserves consumption. Copying, deleting or rolling back a database defeats that local assumption. Separate simulated databases do not provide global exclusion.

## What the platform documents

| Question | Available evidence | Still required before any hosted trial |
|---|---|---|
| Which source and attempt? | [Actions contexts](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts) expose run, attempt, workflow revision and ref protection. [Attempt jobs](https://docs.github.com/en/rest/actions/workflow-jobs#list-jobs-for-a-workflow-run-attempt) can identify job and step results. | Independently authenticate workflow bytes, actor, current tip and complete attempt history. A protected flag alone cannot establish policy or exclude another dispatch. |
| Who approved? | [Environment protections](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments) describe reviewers, self-review prevention and bypass settings. | Verify actual availability and effective administrators. Require independent one-use authorization without deployment effects. No environment is selected or configured here. |
| Which bytes? | [Artifact metadata](https://docs.github.com/en/rest/actions/artifacts) supplies run linkage, ID, size, digest and expiry. [Upload action](https://github.com/actions/upload-artifact) outputs are visible to the producing workflow. | The documented run listing alone does not bind a specific job step to the resulting ID and digest. Require a separately authenticated receipt and complete listing. Stop if that link cannot be supplied. |
| What happens after interruption? | The [artifact API](https://docs.github.com/en/rest/actions/artifacts#download-an-artifact) describes redirected download. | Review exact destinations and credential isolation, resource enforcement, independent time, disclosure handling, retention and withdrawal. Verify disposition separately with known working access. |

**Decision for review.** Keep hosted transfer disabled until evidence for every gap exists. If independent binding cannot be demonstrated, retain the no-upload comparison. The synthetic booleans stand in for external judgments. There is no authentication, deadline enforcement on real operations, independent custody or platform observation here. Withdraw the model, its tests and this note together. No workflow, D23 policy, release inventory or qualification changes follow.

## Isolated finalization receipt example

Run `uv run --frozen python -m unittest tools.sf08.test_receipt_reader`
with local OpenSSL supporting Ed25519. This [example](test_receipt_reader.py)
adds one test-only signed vector to the simulation. A 64-byte signature
precedes canonical JSON. The combined limit is 16 KiB. The reader compares
exact bytes against a separately fixed context and verifies the domain-prefixed
message with a disposable pinned public key. The 302-byte outer ZIP pin is
separate from the 154-byte inner fixture and 38-byte probe.

Commit quarantine before reading the envelope. Continue the existing admission
checks only after signature and binding verification. Interruptions, replay,
wrong steps, swapped downloads and expired snapshots cannot earn closure.
The fixed transaction, step isolation, grant, journal predecessor and issuer
are synthetic assumptions. There is no provider witness, real clock, key
lifecycle, rollback protection or cross-journal exclusion. A trusted signer
lying about the same bytes remains indistinguishable. No hosted upload or
qualification follows. Withdraw the test, internal continuation split and
this section together.
