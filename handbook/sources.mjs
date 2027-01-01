import { createHash } from 'node:crypto';
import { lstatSync, readFileSync } from 'node:fs';
import { join, posix } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
export const base = '309a453d5325c9356b5856627c4c77ae79a2865d';
const project = 'https://github.com/Thingstead/bindrune';
export const pins = JSON.parse(readFileSync(new URL('./sources.json', import.meta.url)));
export const digest = bytes => createHash('sha256').update(bytes).digest('hex');

export function source(file, dir = root) {
  if (!Object.hasOwn(pins, file)) throw Error('Unlisted source ' + file);
  let path = dir;
  for (const part of file.split('/')) {
    if (!part || part === '..' || part === '.') throw Error('Invalid source path');
    path = join(path, part);
    if (lstatSync(path).isSymbolicLink()) throw Error('Symlink source ' + file);
  }
  if (!lstatSync(path).isFile()) throw Error('Expected regular file');
  const bytes = readFileSync(path);
  if (digest(bytes) !== pins[file]) throw Error('Review changed source and update pins: ' + file);
  return bytes.toString('utf8');
}

const mapped = {
  'CONTRIBUTING.md#run-the-offline-go-slice': 'start/',
  'docs/bootstrap/sf-20/README.md#bindrune-preview-development': 'workspaces/',
  'docs/bootstrap/sf-08/README.md': 'verification/',
  'docs/ROADMAP.md': 'roadmap/',
  'docs/TECHNICAL.md': 'architecture/',
};

export function excerpt(file, first, last) {
  const lines = source(file).split('\n');
  if (first < 1 || last < first || last > lines.length) throw Error('Invalid excerpt');
  const body = lines.slice(first - 1, last).join('\n');
  // Only reviewed plain Markdown. No embedded HTML, executable MDX or relative imports.
  if (/<\/?[A-Za-z!]|!\[|^---$/m.test(body.replaceAll("`bindrune_<version>_`", ""))) throw Error('Unsupported markup ' + file);
  return body.replace(/\]\(([^)]+)\)/g, (_, link) => {
    if (link.startsWith('https://github.com/')) return '](' + link + ')';
    if (!/^[.\w/#-]+$/.test(link)) throw Error('Unexpected link ' + link);
    const target = posix.join(posix.dirname(file), link);
    if (target.startsWith('../') || target.startsWith('/')) throw Error('Outside repository');
    const href = Object.hasOwn(mapped, target) ? '/docs/' + mapped[target] : project + '/blob/' + base + '/' + target;
    return '](' + href + ')';
  });
}
