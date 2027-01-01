# M1a · Local Linux v1alpha2 producer and reader

**Synthetic only. Qualification remains gated.** The [handoff](handoff.py)
connects the [distribution producer](distribution.py), [independent byte
checker](artifact_check.py) and [contributor rehearsal](CONTRIBUTOR.md).
It has no dispatch, retention, launch or publication path. The historical
[acceptance reader](acceptance.py) retains its original contract.

## Run the local example

    uv run --offline --frozen python -m unittest tools.sf08.test_handoff

The [tests](test_handoff.py) use inert Linux AMD64 header bytes, synthetic
source and vendor trees and fake Actions metadata. The contributor example
feeds the verified result and independent final reference into the existing
three-phase simulator. The real missing-controller refusal still applies.

## Trust and inventory

1. Before intake, the reviewer supplies the expected full revision, alpha
   version, executable digest and independently trusted source inputs.
   The expect function derives two sets of archive, member and metadata
   pins, plus the eight final file digests. The policy is fixed to
   Bindrune v1alpha2 and exactly linux/amd64. No archive chooses its profile.
2. The produce function packages two supplied snapshots and compares all
   five managed files. It wraps one matching set plus the recipe, build,
   pending qualification and simulated observation in a nine-entry transport.
   The observation stays outside the eight candidate files. The test recipe
   and pending records cannot represent actual D22 evidence.
3. The reader requires separately supplied artifact ID, run ID, run attempt
   and transport SHA-256. It checks these against the simulated metadata,
   length and bytes. The existing origin checks enforce the successful
   retention dispatch, expected repository and owner IDs, main branch,
   exact revision, artifact name and expiry flag. No API or clock is
   consulted. The fixture cannot prove freshness or protected-main status.
4. The outer ZIP uses sorted ASCII names, stored bytes and deterministic
   ZIP32 framing, bounded to 128 MiB. The reader slices only expected
   lengths, checks every pin and regenerates the envelope byte for byte.
   It reads no untrusted path or offset into the filesystem. This local
   encoding does not claim compatibility with an Actions-generated ZIP.
5. Verify the entire original distribution in memory against independent
   archive and member expectations. Assemble a separate reader inventory
   with a second synthetic pending record. Recompute the manifest and
   checksums while preserving the three archive byte strings. Compare all
   eight final digests, then privately stage and inspect the native and
   both source trees. Require the bindrune basename and exact modes.
   Dispose of staging and return only the five managed files in memory
   and the eight digest references. The transport remains unchanged.

The two snapshots exercise deterministic packaging. Tests cannot establish
independence of their origin, reproducible native builds, reviewer authority
or real custody. All results are simulated and ineligible. A failed check
stops the handoff. Preserve the [D23 distribution policy](../../docs/decisions/D23-preview-integrity.md#bindrune-distribution)
and [48 cases](../../docs/bootstrap/sf-08/cases.json). A separate review
must cover real transport framing, native inputs, execution and custody
before using hosted artifacts. The [manual rehearsal](PACKAGE-WORKFLOW.md)
runs the synthetic tests only for this handoff. To withdraw, remove that
test selection and corresponding workflow assertion with this guide,
the handoff module and its tests. Preserve legacy consumers.
