import { lstatSync, readdirSync } from 'node:fs';

// Only generated trees in a trusted, single-writer checkout may be rebuilt.
export function checkOutput(path) {
  const st = lstatSync(path, { throwIfNoEntry: false });
  if (!st) return;
  if (!st.isDirectory()) throw Error('Unsafe output directory: ' + path);
  for (const entry of readdirSync(path, { withFileTypes: true })) {
    const file = path + '/' + entry.name;
    if (entry.isDirectory()) checkOutput(file);
    else if (!entry.isFile() || lstatSync(file).nlink !== 1) throw Error('Unsafe output file: ' + file);
  }
}
