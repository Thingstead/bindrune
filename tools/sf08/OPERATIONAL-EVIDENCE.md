# SF-08B · Operational evidence contract, draft 1

**Offline prototype only. Qualification remains blocked.** This private
[checkpoint schema](operational-checkpoint.schema.json) wraps the existing
[synthetic records](linux-evidence.schema.json) to test a proposed operational
contract. Only simulated, ineligible inputs are representable. It grants no
authority to admit real evidence, install a controller or retain artifacts.
The [Linux design](LINUX-CONTROLLER.md) and [contributor contract](CONTRIBUTOR.md)
keep their existing scope. S05–S07 remain unqualified.

## Trust and encoding

The maintainer supplies independent input expectations, an assigned attempt,
the trusted operator verification key, policy and previous authenticated
checkpoint. The operator would retain the exact original evidence, including
failures, outside the subject and publish the current head to a separately
controlled reader. No subject-supplied identity, path or checkpoint is trusted.
A production design would require independent provisioning, key rotation,
revocation and rollback-resistant head distribution. These remain open.

The [prototype](operational_fixture.py) uses compact sorted ASCII JSON,
without whitespace, duplicate keys, floats or extra fields. The signed
payload is the ASCII string `SF08B/disposable-checkpoint/draft-1`, one
zero byte and the exact checkpoint JSON. The detached Ed25519 signature
is 64 bytes. The independent key is the exact public PEM byte sequence
from the disposable test identity. The key identifier, record references,
previous link and checkpoint head use lowercase SHA-256 of their respective
bytes. Genesis has a null previous link. The signed document binds the
ordered original digests, attempt, synthetic Linux context, measurements,
policy and status. The checkpoint has an 8192-byte cap independent of
the seven 4096-byte record limits.

For a complete attempt the reader checks the preflight, seal and closure
links using the [prior conformance reader](test_linux_evidence.py). Each
phase must have a separate before and after calibration under the same
policy. The fixture uses symbolic pins for jobs, originals and results.
A signature cannot prove the truth of a measurement. Actual observation
chunks, stream lengths and digests, environment, tool and observer pins,
lease consumption, cleanup and producer accounting must be independently
reconciled before any future operational format can be considered.

## Custody and replay

The test operator appends one authenticated packet in an immediate SQLite
transaction. It checks assigned attempt, context, previous head, record
inventory and byte identities. Every appended attempt and preflight
challenge is consumed before grading, including aborted prefixes, repeated
challenges and over-budget packets. A repeated attempt cannot append.
An attempt using an old challenge is retained as a failure. A forged packet
or mismatched original cannot spend an ID. A real supervisor would need
durable reservation before launch even if no checkpoint ever arrives.
This prototype begins at checkpoint intake.

The test journal rejects updates, deletes and conflicting replacements. Each admission and
read reopens the file. The read-only reader reconstructs the signed history
and spent set, checks the latest independently expected head, then grades
the latest packet. Only that path checks persistent replay. Standalone
signature and record checks cannot establish freshness. The journal and
trusted heads share a test process. This models separation without providing
durable independent custody, tamper-proof storage or real rollback protection.
A missing journal blocks reopening. Only test setup creates one. Tests remove
temporary files on exit. No retention policy is activated.

## Provisional policy 1

All maxima are inclusive. These are synthetic counters, uncalibrated on
Linux. Phase rows must be ordered missing, build, test. No silent truncation
or rounding down is allowed. Reject a missing row, overflow flag, unknown
measurement, exceeded budget or incomplete observation.

| Measure | Proposed cap |
| --- | --- |
| Allocated logical CPUs per phase | 4 |
| Peak memory and scratch per phase | 8 GiB memory and 4 GiB scratch |
| Peak processes and threads combined | 512 |
| Elapsed time by phase | 120000, 600000 and 900000 ms respectively |
| Teardown and drain per phase | 60000 ms |
| Standard streams per phase | 16 MiB each |
| Raw observation per phase including calibration | 512 MiB |
| Whole attempt | 2 GiB |

Charge the exact checkpoint, detached signature and original record bytes,
plus the declared stdout, stderr and observation bytes for all three phases
and otherBytes for remaining evidence. Three full observation and stream
allowances use 1632 MiB and leave 416 MiB for all remaining evidence.
Database storage overhead is outside this logical evidence budget. The tests
exercise arithmetic without allocating the declared volumes. Existing source
and archive limits remain independent. A real backend must meter before
storage exhaustion and reserve capacity for failure and cleanup records.

## Linux observation feasibility

Native Linux AMD64, Go 1.26.12 and CGO disabled remain the proposed first
profile. Evaluate externally managed network isolation and inherited
syscall restrictions with a separate kernel event collector. Treat eBPF
as a candidate for evaluation. No kernel feature, hook ordering or
deployment capability is assumed here.

| Required proof | Unsupported until demonstrated |
| --- | --- |
| Denial precedes the first subject instruction and follows forks and execs | Unverified inheritance, inherited sockets, delegated resolvers, local proxies, raw traffic or unaccounted asynchronous routes |
| Every attempted operation is counted before filtering, including caught and denied calls | A collector that sees only successful calls or runs after a terminating restriction. Exit status or packet silence alone is insufficient. |
| Quiet and positive controls before and after every phase share restrictions and distinct lifetime identities | A socket denial prevents reaching a required connect control, a missed child or a policy change during calibration |
| Independent dispatch witness binds exact inert request, lifetime, token, transport denial and no delivery | A kernel event alone cannot establish registry intent. A printed marker, unrelated denial or opaque dispatch blocks S07. |
| Independent fetch and transient cache-write attribution through teardown | Final empty directories, unobserved short-lived writes, inaccessible helpers or ambiguous delegated work |
| Producer totals reconcile before filtering through quiescence and final drain | Loss, restart, PID reuse without lifetime binding, time gaps, pending work, unbounded queues or survivors |

An unsupported route blocks the profile. Do not relax restrictions to make
a control observable. No live observation or feasibility study ran here.
Before any operational work, resolve backend coverage, custody ownership,
key lifecycle, retention and measured limits under separate authorization.

## Reproduction and reversal

The [tests](test_operational_fixture.py) use an installed OpenSSL with
Ed25519 and raw-message support on a Unix host with /dev/stdin. Each test
generates a disposable private key in memory and passes it via a pipe.
No project key, signing service, network client or dependency install is
used. Missing support fails the test.

    uv run --offline --frozen python -m unittest tools.sf08.test_operational_fixture tools.sf08.test_linux_evidence

Withdraw this document, the checkpoint schema, prototype and its test file
together. The earlier simulation, Linux design and missing-controller
refusal remain unchanged.
