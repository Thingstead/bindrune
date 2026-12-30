# Stead · Product identity

**Rename preview · [D15](decisions/D15-identity.md#bindrune-specification)**

Introduce **Bindrune by Thingstead** on first contact and **Bindrune** thereafter.
The product was previously called Thingstead Forge. The repository and Go module are now `Thingstead/bindrune` and `github.com/Thingstead/bindrune`, respectively. Public launch and trademark clearance remain separate decisions.

Thingstead is the publisher. **Stead** is the family name for its software engineering tools and practices. **Bindrune** is the open-source, local-first software factory. It implements the **STEAD Method**. Developers use **SteadKit**, the extension SDK, to add providers, blueprints and workflow stages.

Keep the Home Path mark with the Thingstead publisher link. In a shell, `~/` expands to a path. Build `bindrune` from `./cmd/bindrune`. Existing scripts can still build `./cmd/thingstead-forge`. The optional `tforge` shorthand invokes the same executable with identical arguments, configuration, permissions and exit status. Use the full command in scripts and installation examples. Offer the shorthand only by explicit opt-in and check for an existing executable, shell function or alias first. [Datadog also distributes a command named tforge](https://pkg.go.dev/github.com/DataDog/tforge/cmd/tforge). Leave existing commands untouched. The configuration directory name is independent of alias installation.

| Surface | Name |
|---|---|
| Product preview | Bindrune by Thingstead |
| Existing organization Project | Thingstead Forge |
| Public repository | `Thingstead/bindrune` |
| Product website | `forge.thingstead.io` |
| Repository seed and design | `.bind/` |
| Managed workspace preview | `.tforge/` until [migration approval](bootstrap/sf-20/ownership.md) |
| Managed offering | Thingstead Forge Cloud |

The source build supports both command names. Distribution remains separate.

## Names in context

- **Product** — Use Bindrune in the README and landing preview. Preserve existing integration identifiers.
- **Method** — STEAD expands to Specify, Translate, Execute, Assess, Deliver. Use title case for the family name Stead. The method can be documented and adopted independently.
- **Interfaces** — Thingstead Forge Studio covers visual clients. Use Thingstead Forge CLI, Thingstead Forge Server and Thingstead Forge Runner for the corresponding distribution roles.
- **Extension authors** — SteadKit names the SDK and contract tooling. A plugin built with SteadKit still declares its own publisher, compatibility, capabilities and permissions.
- **Component names** — Pair each Nordic name with its function on first use. Search, navigation, help and accessible labels should work with everyday terms such as workspace, agents and verification.

## Component directory

| Name | User-facing function | Responsibility and boundary |
|---|---|---|
| Havn | Workspace | Registers repositories, component roots and local bindings. Resolves membership for the authorized workspace. |
| North | Strategy | Holds objectives, product principles and prioritization criteria. Optional for direct work. |
| Saga | Product planning | Links vision, roadmap, milestones and initiatives. Tracks progress against the objectives in North. |
| Fjord | Software catalog | Maps dependencies, ownership, deployment relationships, provenance and impact across repositories. |
| Rune | Configuration | Resolves profiles, locks, overrides and policy inputs. Enforcement remains with the authorization and execution boundaries. |
| Stave | Design system | Supplies design tokens, themes, components, patterns and approved screen references. |
| Keel | Core runtime | Persists workflow state, schedules tasks, issues leases and coordinates recovery. |
| Ravn | Agent execution | Runs an assigned role through a compatible adapter and returns progress, patches and evidence. |
| Varde | Verification | Connects independent checks and review evidence to acceptance criteria. Protected actions still require valid authorization. |
| Edda | Institutional memory | Preserves decisions, provenance and reviewed lessons. Proposed lessons have no automatic policy authority. |

These are product names inspired by Nordic language and imagery. Their responsibilities are architectural groupings. They do not require ten processes, repositories or separately installed packages.

## Usage example

A maintainer opens **Workspace · Havn**, checks **Impact · Fjord**, and asks Thingstead Forge to prepare a change. A status message might read “Assess · Two checks passed. Mobile review is pending.” The details show evidence from Varde and link to the applicable Edda decision. A first-time user can complete the review without knowing any component name.

## Nidavellir

Nidavellir is the default dark theme for Thingstead Forge. The [design configuration](../.bind/design.yaml) selects the [initial token set](../.bind/nidavellir.yaml). An explicit selection takes precedence. The default leaves light mode and the settings of managed repositories alone.

The proposed palette uses charcoal surfaces, ivory text, muted gold for focus and copper for attention. Communicate status in words as well as color. The theme name is agreed. The exact palette remains provisional. Keep the Thingstead Home Path mark as the publisher identity.

## Bindrune mark

03 pairs a mirrored R with a B on Thingstead’s Home Path slash. The short
R leg follows the upper chevron. Keep the original 96-unit grid and leave
one slash width of space around the symbol.

Keep the B, shared slash and lettering at full contrast. The mirrored R
uses a solid 60% foreground mix with 40% background in sRGB. Use #9B9687
on Forest (#141813) and #6E6C60 on Warm Beige (#F5EAD4).

Use [warm beige](brand/bindrune-beige.svg) on forest and
[forest](brand/bindrune-forest.svg) on light backgrounds. Use the
[outlined signature](../website/bindrune.svg) for the heading and the
[square icon](../website/bindrune-app.svg) for avatars. The signature
uses IBM Plex Sans Bold. Prefer IBM Plex Sans for copy and IBM Plex Mono
for commands. The standalone demo falls back to local system fonts.

## Forge mark

The N3 hammer remains a historical asset for earlier Forge materials.

### Using the name and logo

Use the Bindrune mark to identify Bindrune in documentation, articles and links. Keep the Thingstead publisher mark separate. For a fork, integration or hosted service, use your own name and icon as the primary identity. Describe compatibility in plain language and avoid implying that Thingstead operates or endorses the offering. See [governance](../GOVERNANCE.md) for stewardship and [the license](../LICENSE) for project terms.
