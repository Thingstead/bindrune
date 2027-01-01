# Bindrune by Thingstead · Product and architecture handbook

**Source preview · Early development**

Bindrune is a local-first, self-hostable software factory. Suppose you rename a Git Shelf release archive. Which other repository expects the old filename? Bindrune can trace that dependency to a Homebrew formula and show the evidence. A matching reference leaves installation unverified.

| What you want to do | Where to start |
|---|---|
| Try it from source | [Build the CLI and explain the Git Shelf example](../CONTRIBUTING.md#run-the-offline-go-slice). The [original SF-04 specification](bootstrap/sf-04/README.md) explains why you supply both repository roots. |
| Check what has been demonstrated | [Linux packaging status](bootstrap/sf-08/README.md) separates a reproducible build from a qualified download. |
| Plan installation and recovery | [Walkthrough draft](bootstrap/sf-16/README.md) with pending release checks. |
| See what comes next | Compare the [proposed M1 demo](bootstrap/M1.md) with [current issues](https://github.com/Thingstead/bindrune/issues) and the [roadmap](ROADMAP.md). |
| Understand the design | Follow the [STEAD Method](METHOD.md) from intent to evidence. The [component directory](IDENTITY.md) explains who does what. |

## Start here

1. [Product requirements](PRD.md) defines the audience, outcomes, boundaries and acceptance tests.
2. [System architecture](ARCHITECTURE.md) explains the components, deployment modes, trust boundaries and delivery sequence.
3. [State and institutional memory](STATE.md) assigns authority, defines export and recovery, and works through a concrete example.
4. [Decision register](decisions/README.md) distinguishes settled principles from proposed implementation choices.
5. [Roadmap and acceptance](ROADMAP.md) turns the design into testable milestones.
6. [Configuration reference](factory-spec/README.md) and [security model](factory-spec/SECURITY.md) contain the earlier alpha contracts and examples. Examples are independent fixtures, not deployment settings.

## Open source and operations

The [self-hosting commitment](decisions/D13-open.md) is accepted. Review the [licensing, governance and services model](ECOSYSTEM.md), [tracking model](bootstrap/TRACKING.md) and [seed backlog](bootstrap/BACKLOG.csv).

## First implementation milestone

Review the [bootstrap strategy](bootstrap/README.md), [engineering conventions](bootstrap/ENGINEERING.md), [M1 demo](bootstrap/M1.md) and [first handoff](bootstrap/handoff.md). These are proposals for review.

## Engineering review

Read the [technical architecture](TECHNICAL.md) for the runtime, execution protocol and Git Shelf pilot. The [repository map](REPOSITORIES.md) defines initial ownership and when to split packages. Consult the [decision register](decisions/README.md) for accepted scope and later amendments. The [two technical spikes](SPIKES.md) describe the Aspire development environment, open implementation choices and required evidence.

## How to maintain this set

Keep one canonical copy of each fact. Product behavior belongs in the PRD. System boundaries belong in architecture. Consequential choices and alternatives belong in decision records. A schema owns its field types. An example illustrates usage. A roadmap may change without changing the product contract.

When behavior changes, check every audience that follows the affected instruction. For each passage, link the governing decision, the observed behavior at a specific revision and the version readers can actually use. Flag conflicts for review. Use these examples to decide what to revisit.

| When this changes | Check these instructions | Evidence to keep separate |
|---|---|---|
| CLI spelling or help | [Source build](../CONTRIBUTING.md#run-the-offline-go-slice), [identity](IDENTITY.md) and [landing demo](LAUNCH.md) | Actual CLI output and the simulator’s accepted inputs |
| Archive name or format | [Packaging](bootstrap/sf-08/README.md), consumer examples and installation guidance | Matching builds, a retained download and a clean installation |
| Workspace defaults | [Onboarding](bootstrap/sf-20/README.md) and [technical architecture](TECHNICAL.md) | Repository seed, internal preview and the behavior of public init |

For each material change, link a requirement, amend the affected design section, record the decision if consequential, and attach acceptance evidence. Supersede an accepted decision with a new record. Keep user-specific settings, provider credentials, private product maps and real incident reports outside the public handbook. A public release can include this documentation after review of the bundled examples and links.

[Landing page copy and documentation release plan](LAUNCH.md) · [Project provisioning blueprint](../blueprints/open-source-product/README.md)
