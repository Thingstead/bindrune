# Bindrune handbook preview

Build from this folder in a trusted checkout containing the reviewed handbook
edits. This local prototype targets the proposed bindrune.thingstead.io origin.
It leaves the existing website, workflows, DNS and release controls alone.

## Run locally

Use Node 24.22.3 and npm 11.19.1. The first dependency install requires the
public registry or a prepared cache. Lifecycle scripts are disabled. Browser
tests use the Chromium revision paired with Playwright 1.59.1. If it is
missing, prepare it separately with `npx playwright install chromium`.

```sh
export ASTRO_TELEMETRY_DISABLED=1
npm ci
npm run build
npm test
npm run preview
```

Open [the handbook](http://127.0.0.1:4325/docs/) or [the interactive
demo](http://127.0.0.1:4325/). Stop with Ctrl-C. The server holds a static
snapshot in memory. A local manifest outside the served tree binds the reviewed inputs and generated file hashes. It detects drift and extra files at startup, without authenticating a malicious builder. Stop it before editing inputs, rebuild and restart.
Use one writer and a clean, trusted output directory. Never put private
files under the generated output. This server is for loopback only.

## What the build checks

The [page map](generate.mjs) selects passages for the overview, source
example, workspace preview, verification, architecture and roadmap. The
[allowlist](sources.json) pins the complete source documents and static demo
assets by SHA-256. The reader rejects changes, symlinks and missing inputs.
The generated pages are plain Markdown. Keep executable components in the
reviewed theme. No repository crawl or remote content fetch is required.

When a pin fails, inspect the changed claim and the selected line ranges.
Check every audience against the original source, actual observation and
availability. Update only reviewed ranges and digests. For example, compare
the source command with the simulator parser before updating the workspace
guide. Keep the public base revision and local fingerprints distinct. A pin
change prompts review even if the selected paragraph is unchanged. Pins do
not establish approval. The examples in the handbook are displayed only.

The build places the documentation and Pagefind search under `dist/docs/`
and copies the demo to `dist/` with preview-only navigation. The [tests](test.mjs)
check desktop and mobile rendering, sitemap, navigation, search, keyboard
focus, local links, fragments and refusal controls. External links, live
hosting, certificates and product qualification are outside these checks.
For withdrawal stop the local server and remove the handbook package and
its generated files. Keep the source documentation and website intact.
