# M1a · Simulated Linux retention

Can a reader detect a substitution even when the outer receipt agrees with
the substituted bytes? Run this [offline test](test_offline_retention.py)
with the prepared bootstrap environment.

    uv run --offline --frozen python -m unittest tools.sf08.test_offline_retention

The [prototype](offline_retention.py) accepts synthetic inputs in memory.
It has no upload, download, extraction to disk, executable launch or release
path. The workflow name in the fixture is hypothetical. The existing
[no-upload comparison](PACKAGE-WORKFLOW.md) and the historical v1alpha1
retention and acceptance workflows are unchanged.

## Follow the bytes

1. Choose a trusted Linux AMD64 [handoff plan](HANDOFF.md) and derive the
   original v1alpha2 reference from separate expected inputs. The test uses
   an inert ELF header. No real candidate or reviewer identity is needed.
2. Build the five managed files from two snapshots. Require equal bytes and
   verify the reference, including archive members, before sealing one set.
   Include the recipe, build and pending qualification records under
   `candidate/` alongside `assets/`. The ninth entry, `observation.json`,
   binds the run, first attempt and build digest. All evidence is simulated.
3. Wrap the inner ZIP as the only regular member of a second stored ZIP,
   named `bindrune-rehearsal-v1.zip`. Both use the deterministic ZIP32
   fixture encoding. Count 22 bytes per envelope plus 76 bytes, twice the
   ASCII name length and the stored length per entry. The outer 128 MiB
   includes all framing. Each sidecar is limited to 1 MiB. The distribution
   retains its 128 MiB stored, 256 MiB expanded, 8192 regular member and
   64 MiB individual member ceilings.
4. Supply trusted artifact and run IDs, creation and expiry seconds, both
   SHA-256 pins, the original reference and an independent time. Require
   creation ≤ now < expiry and at most seven days of lifetime. Compare
   the complete normalized service record, including protected main,
   job success, repository IDs, one artifact and exact workflow name.
5. Verify the outer digest before inspecting bytes. Slice only lengths
   derived from trusted expectations. Regenerate both envelopes to check
   all headers and reject extra, duplicate, unsafe or reordered entries.
   Verify archive contents in memory. The result lists nine sizes and
   hashes with `simulated=True` and `eligible=False`.

## Limits and withdrawal

Tests manufacture service facts and pins, including deliberately resealed
corruptions. They cannot establish independent origin, consent, clock
integrity, single-use authorization or custody. Comparisons are repeatable.
This fixture deliberately rejects alternative ZIP framing. Actual Actions
framing, redirect handling, resource measurements and an inert hosted test
need separate review. No real artifact may enter this path. Preserve
[D23](../../docs/decisions/D23-preview-integrity.md) and all
[48 cases](../../docs/bootstrap/sf-08/cases.json).

To withdraw, remove this guide, the prototype and its tests together.
No workflow, stored object or state migration is involved.
