// Renders the Steam art pack (and optionally the trailer) for fictional concept games.
//   node run_steam.js <game|all> [assets=header,capsule,...|all] [--trailer] [--frames=N]
// Needs the static server:  python3 -m http.server 8765   (from this folder, with node_modules/three installed)
const { chromium } = require('playwright'); const fs = require('fs'); const { execSync } = require('child_process');
(async () => {
  const args = process.argv.slice(2); const flags = args.filter(a => a.startsWith('--')); const pos = args.filter(a => !a.startsWith('--'));
  const ALL = ['hollow-lantern', 'mossglen', 'starfall-drifters', 'neon-overdrive', 'ember-deck', 'pale-corridor', 'skyhop'];
  const games = !pos[0] || pos[0] === 'all' ? ALL : pos[0].split(',');
  const assets = !pos[1] || pos[1] === 'all' ? ['header', 'capsule', 'small', 'vertical', 'library', 'hero', 'logo', 'board', 'shot1', 'shot2', 'shot3'] : pos[1] === 'none' ? [] : pos[1].split(',');
  const trailer = flags.includes('--trailer'); const nf = +(flags.find(f => f.startsWith('--frames=')) || '--frames=384').split('=')[1];
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'] });
  const errs = [];
  for (const id of games) {
    const p = await b.newPage({ viewport: { width: 1280, height: 720 } }); p.on('pageerror', e => errs.push(id + ': ' + e.message)); p.on('console', m => { if (m.type() === 'error') errs.push(id + ' console: ' + m.text()); });
    await p.goto('http://localhost:8765/steam.html'); await p.waitForFunction('window.READY === true', null, { timeout: 120000 });
    const dir = `out_steam/${id}`; fs.mkdirSync(dir, { recursive: true });
    await p.evaluate(g => window.loadGame(g), id);
    for (const a of assets) {
      const t0 = Date.now(); const url = await p.evaluate(n => window.renderAsset(n), a);
      fs.writeFileSync(`${dir}/${a}.${a === 'logo' ? 'png' : 'jpg'}`, Buffer.from(url.split(',')[1], 'base64')); console.log(id, a, ((Date.now() - t0) / 1000).toFixed(1) + 's');
    }
    if (trailer) {
      const fd = `${dir}/frames`; fs.rmSync(fd, { recursive: true, force: true }); fs.mkdirSync(fd, { recursive: true }); const t0 = Date.now();
      for (let f = 0; f < nf; f++) {
        const url = await p.evaluate(n => window.trailerFrame(n), f); fs.writeFileSync(`${fd}/${String(f).padStart(4, '0')}.jpg`, Buffer.from(url.split(',')[1], 'base64'));
        if (f % 48 === 0) console.log(id, 'frame', f, ((Date.now() - t0) / 1000).toFixed(0) + 's');
      }
      execSync(`ffmpeg -y -loglevel error -framerate 24 -i ${fd}/%04d.jpg -c:v libx264 -pix_fmt yuv420p -crf 24 -preset medium -movflags +faststart ${dir}/trailer.mp4`);
      console.log(id, 'trailer done');
    }
    await p.close();
  }
  console.log('errors:', errs); await b.close();
})();
