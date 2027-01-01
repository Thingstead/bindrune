import { mkdirSync, readdirSync, writeFileSync, lstatSync, realpathSync } from 'node:fs';
import { resolve } from 'node:path';
import { base, excerpt, pins } from './sources.mjs';

import { begin } from './snapshot.mjs';
import { checkOutput } from './guard.mjs';

checkOutput('dist');
checkOutput('src');
const folder = 'src/content/docs';
const pages = new Map();
begin();
function page(slug, title, description, audience, parts) {
  if (pages.has(slug)) throw Error('Duplicate route ' + slug);
  const files = new Set();
  const content = parts.map(part => {
    if (typeof part === 'string') return part;
    files.add(part[0]);
    return excerpt(...part).replace(/^4\. Hash the exact/, 'Hash the exact');
  });
  const front = [
    '---', 'title: ' + JSON.stringify(title), 'description: ' + JSON.stringify(description),
    ...(slug === 'index' ? ['template: splash', 'prev: false', 'next: false', 'hero:', '  tagline: ' + JSON.stringify(content.shift())] : []),
    '---',
  ];
  const footer = [...files].map(file =>
    '`' + file + '` · `' + pins[file].slice(0, 12) + '` · [Suggest an edit](https://github.com/Thingstead/bindrune/edit/main/' + file + ')');
  pages.set(slug, front.join('\n') + '\n\n' + [
    ...content, '---', '**' + audience + '** · Local preview based on [309a453](https://github.com/Thingstead/bindrune/tree/' + base + '). Source fingerprints include local edits.',
    ...footer,
  ].join('\n\n') + '\n');
}

const intro = 'CONTRIBUTING.md';
const sf = n => 'docs/bootstrap/sf-' + n + '/README.md';
page('index', 'Bindrune handbook', 'Follow a change from its source to the evidence behind it.', 'All readers', [
  ['docs/README.md', 5, 5],
]);
page('start', 'Trace a dependency', 'Build the CLI and trace a Git Shelf release to a Homebrew formula.', 'Contributors', [
  'Run this example from the root of a trusted [Bindrune checkout](https://github.com/Thingstead/bindrune) in a disposable shell. The example creates one temporary directory (`$out`) containing the CLI and two example directories. [Try the simulation](/) if you prefer to skip the build.',
  '## Prepare the module cache', [intro, 24, 31],
  '## Build and run the example', [intro, 44, 66],
  '## Read the evidence', [sf('04'), 30, 30],
  'Look for `"observation": "matched"` and the path `Formula/git-shelf.rb`. Keep `$out` if you plan to use the workspace guide.',
  '## Check source compatibility', [intro, 35, 42],
  '## Clean up',
  'The optional compatibility check creates a separate directory (`$pair`). Neither directory is removed automatically. After the exercises, check the paths and remove only `$out` and, if created, `$pair`.',
  'Next, [compare the workspace previews](/docs/workspaces/#which-directory-is-active).',
]);
page('workspaces', 'Preview a workspace', 'Inspect a proposed workspace without applying changes.', 'Maintainers', [
  [sf(20), 7, 12], '## Review the proposed files',
  'Use the [source build](/docs/start/) from a parent directory containing `app` and `api`. Replace the executable path below with your own build path.',
  '```sh\n"$out/bindrune" init --workspace . --name demo --repo demo/app=app --repo demo/api=api\n```',
  [sf(20), 66, 78], '## Which directory is active?',
  'Public init still uses `.tforge/`. The checked-in `.bind/` design seed does not migrate user data.',
  [sf(20), 16, 21], '## Command compatibility', ['docs/IDENTITY.md', 10, 10],
]);
page('verification', 'Verify a build', 'Separate Linux build evidence from download and installation claims.', 'Release reviewers', [
  'The Linux rehearsal produced no downloadable package. Use the [source guide](/docs/start/) to try Bindrune.',
  [sf('08'), 11, 19], '## Proposed archive layout', [sf('08'), 82, 97],
  '## Checks still required', [sf('08'), 165, 171],
]);
page('architecture', 'Architecture', 'Explore the application boundaries and who owns each decision.', 'Developers', [
  ['docs/TECHNICAL.md', 9, 17], ['docs/IDENTITY.md', 34, 49],
  '## How a run works', ['docs/TECHNICAL.md', 53, 60],
  '## Read the decisions', ['docs/decisions/README.md', 3, 3],
  '[Browse the decision register](https://github.com/Thingstead/bindrune/blob/' + base + '/docs/decisions/README.md).',
]);
page('roadmap', 'Roadmap and STEAD', 'Follow the milestones and the stages of a reviewed change.', 'Project planners', [
  ['docs/ROADMAP.md', 3, 3], '## Milestones', ['docs/ROADMAP.md', 5, 30],
  '## The STEAD Method', ['docs/METHOD.md', 7, 15],
]);

mkdirSync(folder, { recursive: true });
if (realpathSync(folder) !== resolve(folder)) throw Error('Unsafe content path');
for (const name of readdirSync(folder)) {
  const stat = lstatSync(folder + '/' + name);
  if (!stat.isFile() || stat.nlink !== 1 || ![...pages.keys()].some(key => name === key + '.md'))
    throw Error('Unexpected generated content: ' + name);
}
for (const [key, md] of pages) writeFileSync(folder + '/' + key + '.md', md);
