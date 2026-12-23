// Serves the game for development: node scripts/serve.mjs [port] [folder]
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { extname, resolve, sep } from 'node:path';
import { fileURLToPath } from 'node:url';

const TYPES = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.txt': 'text/plain' };
const project = fileURLToPath(new URL('..', import.meta.url));

export function serve(port = 5173, folder = '.') {
  const root = resolve(project, folder);
  const server = createServer(async (req, res) => {
    const path = decodeURIComponent(new URL(req.url, 'http://x').pathname);
    let file = resolve(root, `.${path.endsWith('/') ? `${path}index.html` : path}`);
    if (folder === '.' && path.startsWith('/vendor/')) file = resolve(project, `node_modules/three/build${path.slice(7)}`);
    try {
      if (file !== root && !file.startsWith(project.endsWith(sep) ? project : project + sep)) throw new Error('outside');
      const body = await readFile(file);
      res.writeHead(200, { 'content-type': TYPES[extname(file)] || 'application/octet-stream', 'cache-control': 'no-store' }).end(body);
    } catch { res.writeHead(404).end('Not found'); }
  });
  return new Promise((done) => server.listen(port, () => done(server)));
}
if (process.argv[1] === fileURLToPath(import.meta.url)) { const s = await serve(+process.argv[2] || 5173, process.argv[3]); console.log(`http://localhost:${s.address().port}`); }
