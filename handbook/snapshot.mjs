import { readFileSync, readdirSync, writeFileSync, lstatSync } from 'node:fs';
import { join } from 'node:path';
import { digest, pins, source } from './sources.mjs';
import { checkOutput } from './guard.mjs';

const receipt = '.preview-manifest.json';
const inputs = [
  '.node-version', '.npmrc', 'package.json', 'package-lock.json', 'astro.config.mjs',
  'generate.mjs', 'sources.json', 'sources.mjs', 'guard.mjs', 'snapshot.mjs',
  'assemble.mjs', 'serve.mjs', 'src/content.config.ts', 'src/Hero.astro', 'src/theme.css',
];

function fingerprint() {
  for (const file of Object.keys(pins)) source(file);
  return digest(JSON.stringify(inputs.map(name => [name, digest(readFileSync(name))])));
}

function snapshot(dir) {
  checkOutput(dir);
  const files = new Map();
  function collect(prefix) {
    for (const name of readdirSync(join(dir, prefix)).sort()) {
      if (name.startsWith('.')) throw Error('Unexpected hidden output');
      const path = prefix + name;
      const file = join(dir, path);
      if (lstatSync(file).isDirectory()) collect(path + '/');
      else files.set(path, readFileSync(file));
    }
  }
  collect('/');
  const outputs = Array.from(files, ([path, bytes]) => [path, digest(bytes)]);
  return { files, manifest: JSON.stringify({ inputs: fingerprint(), outputs }) };
}

export function begin() {
  // Astro rebuilds dist/docs. Never bless unrelated files in the demo root.
  const allowed = new Set(['index.html', 'style.css', 'demo.js', 'bindrune.svg', 'bindrune-app.svg', 'docs']);
  if (lstatSync('dist', { throwIfNoEntry: false }) && readdirSync('dist').some(n => !allowed.has(n)))
    throw Error('Unexpected demo output');
  for (const path of ['public', 'src/pages']) {
    if (lstatSync(path, { throwIfNoEntry: false })) throw Error('Unexpected site inputs: ' + path);
  }
  const stat = lstatSync(receipt, { throwIfNoEntry: false });
  if (stat && (!stat.isFile() || stat.nlink !== 1)) throw Error('Unsafe manifest');
  writeFileSync(receipt, fingerprint());
}

export function finish() {
  const { manifest } = snapshot('dist');
  if (readFileSync(receipt, 'utf8') !== JSON.parse(manifest).inputs) throw Error('Inputs changed');
  writeFileSync(receipt, manifest);
}

export function verifiedFiles(dir = 'dist', record = receipt) {
  const { files, manifest } = snapshot(dir);
  if (readFileSync(record, 'utf8') !== manifest) throw Error('Stale or unexpected output. Rebuild.');
  return files;
}
