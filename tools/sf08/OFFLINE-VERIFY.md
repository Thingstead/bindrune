# SF-08 · Compare a synthetic Bindrune directory offline

The [historical verification command](verify.py) still belongs to its original profile. Use [offline_verify.compare](offline_verify.py) only as an internal rehearsal of the [v1alpha2 distribution contract](../../docs/bootstrap/sf-08/README.md#artifact-contract). There is no new public command, fallback, installation or qualification. The Linux AMD64 example checks bytes on the host without running them.

From a trusted checkout with prepared dependencies run the following.

```sh
uv run --frozen python -m unittest tools.sf08.test_offline_verify tools.sf08.test_distribution tools.sf08.test_manifest
```

The [example](test_offline_verify.py) creates an independent reference from fixed synthetic inputs before preparing a separate directory. Supply a trusted Bindrune profile, exactly one linux/amd64 target, revision, alpha version, recipe, executable and qualification pins. The [reference builder](artifact_check.py) derives the exact five file and three member inventories. Never derive expectations from the directory or the adjacent checksum list. Authentication and review of that independent channel remain external requirements.

- Use two disjoint, resolved, absolute, caller-owned directories (0700) on a trusted local POSIX filesystem. Require exclusive control of both roots, their ancestry and contents throughout. The checks detect ordinary replacement and drift. They do not isolate an active attacker, mount changes or rollback.
- Enumerate only direct children. Require exact names, one link per regular file, pinned sizes and SHA-256. Reject drift before staging. The three archives, release-manifest.json and SHA256SUMS must match. A single-executable qualification archive or an Actions transfer cannot stand in for the distribution.
- Reuse the in-memory reader on the same snapshot. Verify metadata, source/vendor correspondence, notices, native header and bounded members before staging. Recheck the three trees separately and discard each private staging area, including on failure. Keep other scratch contents and all inputs intact.
- The [native ceilings](native_rehearsal.py) are inclusive. At most 128 MiB stored, 256 MiB expanded per complete inventory including tar framing, 8,192 files and 64 MiB per member. Callers may tighten them. The existing reader validates the inventory again for each selection. These limits do not bound total repeated work, memory overhead or wall time.
- Treat any exception as refusal. Investigate cleanup failures before retrying with fresh inputs. A returned comparison is simulated and ineligible. An inert ELF header demonstrates no executable behavior.

## SF-16 coverage

| Walkthrough | Local evidence | Still open |
|---|---|---|
| V1–V2 | Independent synthetic pins, malformed sets, pre-extraction refusal, four-file layout | Authentic release inventory, trusted tools and target isolation |
| V3–V5 | Documentation and fixture consistency, no command launch | Native help, read-only discovery and reference behavior |
| V6–V8 | Copied knowledge, removed derived state, expected digests, stale and unavailable distinctions | Actual CLI outputs, relocated roots and independently confirmed access denial |
| V9 | Temporary staging removed after success or interruption, unrelated file preserved | Verified release-specific uninstall and before/after ownership evidence |

All [walkthrough](../../docs/bootstrap/sf-16/README.md) release rows remain pending. Keep both MCP versions, server identity, public commands and the 48 SF-08 cases unchanged. To withdraw, remove this note, the comparison module, tests and README link together. No persistent migration is involved.
