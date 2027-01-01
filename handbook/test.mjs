import assert from 'node:assert/strict';
import { test } from 'node:test';
import { cpSync, linkSync, mkdtempSync, writeFileSync, symlinkSync, rmSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { once } from 'node:events';
import { chromium } from 'playwright';
import { source, excerpt } from './sources.mjs';
import { verifiedFiles } from './snapshot.mjs';
import { preview } from './serve.mjs';

const routes = ['', 'start', 'workspaces', 'verification', 'architecture', 'roadmap']
  .map(name => '/docs/' + (name ? name + '/' : ''));

test('only approved regular files and reviewed ranges', t => {
  const dir = mkdtempSync(join(tmpdir(), 'handbook-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  assert.throws(() => source('../private.md'), /Unlisted/);
  assert.throws(() => excerpt('CONTRIBUTING.md', 1, 99999), /Invalid excerpt/);
  writeFileSync(join(dir, 'CONTRIBUTING.md'), 'unreviewed');
  assert.throws(() => source('CONTRIBUTING.md', dir), /Review changed/);
  symlinkSync('unused', join(dir, 'docs'));
  assert.throws(() => source('docs/README.md', dir), /Symlink/);
});

test('single docs prefix and six canonical sitemap entries', () => {
  const xml = readFileSync('dist/docs/sitemap-0.xml', 'utf8');
  assert.deepEqual([...xml.matchAll(/<loc>(.*?)<\/loc>/g)].map(m => m[1]).sort(),
    routes.map(path => 'https://bindrune.thingstead.io' + path).sort());
});

test('desktop and mobile, demo, guides, search and missing routes', async t => {
  const server = preview().listen(0, '127.0.0.1');
  await once(server, 'listening');
  t.after(() => server.close());
  const origin = 'http://127.0.0.1:' + server.address().port;
  const browser = await chromium.launch();
  t.after(() => browser.close());
  const errors = [];
  for (const width of [1360, 390]) {
    const page = await browser.newPage({ viewport: { width, height: 900 },
      reducedMotion: 'reduce', colorScheme: width === 390 ? 'light' : 'dark' });
    page.setDefaultTimeout(5000);
    await page.route('**/*', route => {
      if (new URL(route.request().url()).origin === origin) return route.continue();
      errors.push(route.request().url());
      return route.abort();
    });
    page.on('pageerror', err => errors.push(err.message));
    page.on('response', res => {
      if (res.status() >= 400 && !res.url().endsWith('/missing/')) errors.push(res.url());
    });
    await page.goto(origin);
    await page.getByRole('link', { name: 'Documentation' }).click();
    assert.equal(page.url(), origin + '/docs/');
    const ids = new Map();
    const fragments = [];
    for (const path of ['/', ...routes]) {
      await page.goto(origin + path);
      ids.set(path, new Set(await page.locator('[id]').evaluateAll(nodes => nodes.map(n => n.id))));
      if (path === '/') continue;
      const text = await page.locator('main').innerText();
      assert.match(text, /Local preview based on 309a453/);
      assert.match(text, /[0-9a-f]{12}/);
      if (path === '/docs/start/') assert.match(text, /remove only \$out and, if created, \$pair/);
      assert.equal(await page.locator('h1').count(), 1);
      assert.equal(await page.locator('link[rel="canonical"]').getAttribute('href'),
        'https://bindrune.thingstead.io' + path);
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width, path);
      const links = await page.evaluate(() => [...document.links].map(a => a.href));
      for (const href of links) {
        const u = new URL(href);
        if (u.origin !== origin) continue;
        assert.ok([...routes, '/'].includes(u.pathname), href);
        if (u.hash) fragments.push(u);
      }
      if (process.env.SCREEN_DIR && ['/docs/', '/docs/start/'].includes(path))
        await page.screenshot({ path: join(process.env.SCREEN_DIR, width + (path === '/docs/' ? '' : '-start') + '.png'), fullPage: true });
    }
    const valid = link => ids.get(link.pathname).has(decodeURIComponent(link.hash.slice(1)));
    for (const link of fragments) assert.ok(valid(link), link.href);
    assert.ok(fragments.some(u => u.hash === '#which-directory-is-active'));
    assert.equal(valid(new URL('/docs/workspaces/#read-the-evidence', origin)), false);
    await page.goto(origin + '/docs/start/');
    await page.keyboard.press('Tab');
    assert.ok(await page.evaluate(() => document.activeElement.matches('a:focus-visible')));
    if (width === 390) {
      await page.locator('.sl-menu-button').focus();
      await page.keyboard.press('Enter');
      await page.locator('#starlight__sidebar a[href="/docs/workspaces/"]').click();
      assert.equal(new URL(page.url()).pathname, '/docs/workspaces/');
    }
    const search = page.locator('site-search button').first();
    await search.focus();
    await page.keyboard.press('Enter');
    await page.locator('site-search dialog input').waitFor();
    await page.keyboard.press('Escape');
    await page.locator('site-search dialog').waitFor({ state: 'hidden' });
    assert.ok(await search.evaluate(node => node === document.activeElement));
    await page.keyboard.press('Enter');
    await page.locator('site-search dialog input').fill('Dyr');
    await page.locator('dialog a[href*="/roadmap/"]').first().click();
    assert.equal(new URL(page.url()).pathname, '/docs/roadmap/');
    assert.equal((await page.goto(origin + '/docs/missing/')).status(), 404);
    await page.close();
  }
  assert.deepEqual(errors, []);
});

test('unsafe generated files fail before writing', async t => {
  const { checkOutput } = await import('./guard.mjs');
  const dir = mkdtempSync(join(tmpdir(), 'handbook-output-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  symlinkSync('absent', join(dir, 'stale'));
  assert.throws(() => checkOutput(dir), /Unsafe output/);
});

test('only serve an intact build matching the approved inputs', t => {
  const tmp = mkdtempSync(join(tmpdir(), 'handbook-preview-'));
  t.after(() => rmSync(tmp, { recursive: true, force: true }));
  const output = join(tmp, 'build');
  const record = join(tmp, 'manifest');
  cpSync('dist', output, { recursive: true });
  const original = readFileSync('.preview-manifest.json', 'utf8');
  const read = () => verifiedFiles(output, record);
  writeFileSync(record, original);
  assert.ok(read().has('/docs/index.html'));
  writeFileSync(record, JSON.stringify({ ...JSON.parse(original), inputs: 'changed' }));
  assert.throws(read, /Stale/);
  writeFileSync(record, original);
  const extra = join(output, 'docs/unlisted.txt');
  const home = join(output, 'docs/index.html');
  writeFileSync(extra, 'unexpected');
  assert.throws(read, /Stale/);
  rmSync(extra);
  writeFileSync(home, 'changed');
  assert.throws(read, /Stale/);
  linkSync(home, extra);
  assert.throws(read, /Unsafe output/);
  rmSync(extra);
  rmSync(home);
  assert.throws(read, /Stale/);
});
