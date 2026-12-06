// Renders the character-model stills and loops for the 3D page.
//   MODELS=/path/to/glb/folder node run.js            (the .glb files live in the iffy-portfolio repo, site/assets/models)
// Output: ../out_3d/<slug>/hero.jpg and turntable.mp4 (needs ffmpeg). Models are drawn as they are, in their own materials.
const { chromium } = require('playwright'), http = require('http'), fs = require('fs'), path = require('path'), { execFileSync } = require('child_process');
const MODELS = process.env.MODELS || path.join(__dirname, 'glb');
const OUT = path.join(__dirname, '..', 'out_3d');
// slug, file, hero angle, options, loop kind
const PIECES = [
  ['model-knight', 'knight', 0.55, { height: 2.75 }, 'spin'],
  ['model-anime', 'anime', 0.35, { height: 2.6 }, 'spin'],
  ['model-harpy', 'harpy', 0.4, { height: 2.7 }, 'spin'],
  ['model-runner', 'runner', 0.5, { height: 2.6, clip: 'Run' }, 'clip'],
];
const only = process.argv.slice(2);
const FPS = 24, SECS = 5;
const srv = http.createServer((q, s) => {
  let p = decodeURIComponent(q.url.split('?')[0]);
  const f = p.startsWith('/models/') ? path.join(MODELS, p.slice(8)) : path.join(__dirname, p === '/' ? 'view.html' : p);
  fs.readFile(f, (e, d) => { if (e) { s.writeHead(404); s.end(); } else { s.writeHead(200, { 'Content-Type': f.endsWith('.js') ? 'text/javascript' : f.endsWith('.html') ? 'text/html' : 'application/octet-stream' }); s.end(d); } });
}).listen(0);
(async () => {
  const port = srv.address().port;
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader'] });
  const p = await b.newPage({ viewport: { width: 1280, height: 720 } });
  p.on('pageerror', e => console.log('pageerror', e.message));
  await p.goto(`http://localhost:${port}/`);
  for (const [slug, file, ang, opts, kind] of PIECES) {
    if (only.length && !only.includes(slug)) continue;
    const dir = path.join(OUT, slug), fr = path.join(dir, 'frames'); fs.mkdirSync(fr, { recursive: true });
    const info = await p.evaluate(([f, o]) => load(f, o), [file, opts]);
    if (info.error) { console.log(slug, 'ERROR', info.error); continue; }
    await p.evaluate(([a]) => frame(a, 0), [ang]);
    await p.locator('canvas').screenshot({ path: path.join(dir, 'hero.png') });
    let n = FPS * SECS, secs = SECS;
    if (kind === 'clip') { const per = Math.round(info.dur * FPS); n = per * Math.max(1, Math.round(SECS / info.dur)); }
    for (let i = 0; i < n; i++) {
      const a = kind === 'spin' ? ang + (i / n) * Math.PI * 2 : ang, t = kind === 'clip' ? (i / FPS) % info.dur : 0;
      await p.evaluate(([a, t]) => frame(a, t), [a, t]);
      await p.locator('canvas').screenshot({ path: path.join(fr, String(i).padStart(4, '0') + '.png') });
    }
    execFileSync('ffmpeg', ['-y', '-loglevel', 'error', '-framerate', String(FPS), '-i', path.join(fr, '%04d.png'), '-c:v', 'libx264', '-crf', '22', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', path.join(dir, 'turntable.mp4')]);
    fs.rmSync(fr, { recursive: true });
    console.log(slug, 'done', n, 'frames');
  }
  await b.close(); srv.close();
})();
