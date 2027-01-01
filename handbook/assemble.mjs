import { finish } from './snapshot.mjs';
import { writeFileSync } from 'node:fs';
import { source } from './sources.mjs';

// Change navigation only in this preview. Leave the standalone demo intact.
const demo = source('website/index.html')
  .replace('<head>', '<head>\n    <meta name="robots" content="noindex, nofollow" />')
  .replace(/<a\s+href="https:\/\/github.com\/Thingstead\/thingstead-forge#try-the-project-preview-today"\s*>Quickstart/, '<a href="/docs/">Documentation')
  .replaceAll('https://github.com/Thingstead/thingstead-forge', 'https://github.com/Thingstead/bindrune');
if (!demo.includes('href="/docs/"')) throw Error('Missing demo navigation');
writeFileSync('dist/index.html', demo);
for (const file of ['style.css', 'demo.js', 'bindrune.svg', 'bindrune-app.svg']) {
  writeFileSync('dist/' + file, source('website/' + file));
}
writeFileSync('dist/docs/bindrune-app.svg', source('website/bindrune-app.svg'));
finish();
