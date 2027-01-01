# SF-08 · Inert transfer exercise

Local synthetic tests only. [D23](../../docs/decisions/D23-preview-integrity.md), all 48 cases and the existing no-upload comparison remain unchanged. No release or qualification credit. This exercise is separate from [nine-entry retention](OFFLINE-RETENTION.md).

Run from the repository root in a trusted offline environment.

```sh
uv run --frozen python -m unittest tools.sf08.test_inert_transfer
actionlint tools/sf08/inert-transfer.yml
```

The [manual template](inert-transfer.yml) lives outside the workflow directory and has a constant false job condition. Do not activate it. It stages only a 154-byte stored ZIP with one 38-byte probe, asks for one day and removes scratch. The [producer](inert_probe.py) compares two builds and published fixture pins. The [reader](inert_reader.py) uses a separate fixed vector. Never feed either reader a candidate or real transfer.

The [test example](test_inert_transfer.py) supplies trusted synthetic facts, including a separately pinned workflow ID and digest, run, first attempt, job, artifact, time and raw digest. Compare the complete single-object listing and independent snapshots before and after retrieval. Reject digest drift before parsing. Require one exact member, contiguous ZIP32 spans, Unix creator 3 version 20, regular mode 0600 or 0644, stored or raw deflate, optionally a signed descriptor. No extraction. Return only simulated, ineligible framing observations. Reject other profiles pending review.

The simulated path admits direct success or one redirect to an exact reserved test endpoint. It models header sizes, full identity responses, 30 seconds and a 65,536-byte body. It cannot authenticate a redirect, establish confidentiality, enforce a real clock or memory bound, or prove cleanup. Snapshot flags and disposal strings model external assertions. No service access or network adapter is present.

## Before any separately authorized hosted attempt

1. Approve audience, exposure of public metadata and copies, retention and incident handling. Name maintainer, operator, independent approver, separate read-only verifier and cleanup owner. Review pinned actions, image and transitive access including action logging. Record the workflow and protected revision independently.
2. Require external one-use admission bound to those facts and a fresh protected tip, first run and attempt, no prior artifact, no concurrent attempt, no bypass and no self-approval. Consume even on failure. Recheck tip and staging immediately before upload. Require independent authenticated upload-step receipt including ID and digest. Neither branch conditions nor action outputs establish these assurances.
3. Separately design and review bounded raw HTTPS retrieval by ID, exact host and address authorization, separate credential-free redirect session, no logs of signed locations, no automatic retries, no ambiguous framing and a measured 16 MiB working limit. Authenticate all pages, actor and job history, clocks and snapshots independently. Stop on any unknown.
4. Quarantine any uncertain attempt by ID or run. Alert the owner. No rerun, automatic removal or overwrite. Confirm expiry or separately authorized removal with working access and an independent listing. A lone 404 is insufficient. Track logs and other copies separately.

Withdraw by removing these five inert files together. No hosted configuration, candidate, retained object or migration is created.
