import { createServer } from 'node:http';
import { extname } from 'node:path';
import { verifiedFiles } from './snapshot.mjs';

const types = {
  '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript',
  '.svg': 'image/svg+xml', '.xml': 'application/xml', '.wasm': 'application/wasm',
  '.json': 'application/json', '.woff2': 'font/woff2',
};

export function preview() {
  const files = verifiedFiles();
  return createServer((req, res) => {
    const path = req.url.split('?')[0];
    if (!['GET', 'HEAD'].includes(req.method) || req.headers.host !== '127.0.0.1:' + req.socket.localPort) {
      res.writeHead(403).end();
      return;
    }
    if (files.has(path + '/index.html') && /^\/docs(\/[a-z]+)?$/.test(path)) {
      res.writeHead(302, { Location: path + '/' }).end();
      return;
    }
    const key = path.endsWith('/') ? path + 'index.html' : path;
    const found = files.has(key);
    const file = found ? key : '/docs/404.html';
    res.writeHead(found ? 200 : 404, {
      'Content-Type': types[extname(file)] || 'application/octet-stream',
      'Cache-Control': 'no-store',
      'X-Robots-Tag': 'noindex',
    });
    res.end(files.get(file));
  });
}

if (import.meta.main) preview().listen(4325, '127.0.0.1', () =>
  console.log('Bindrune preview http://127.0.0.1:4325/docs/'));
