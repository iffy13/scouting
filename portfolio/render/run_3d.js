// Renders the 3D samples:  node run_3d.js <scene[,scene]|all> [stills|video|both]
const { chromium } = require('playwright'); const fs = require('fs'); const { execSync } = require('child_process');
(async () => {
  const ALL = ['serum', 'jar', 'lamp', 'knight-pair', 'knight-solo', 'chibi-pink', 'chibi-mint'];
  const ids = !process.argv[2] || process.argv[2] === 'all' ? ALL : process.argv[2].split(','); const mode = process.argv[3] || 'stills';
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'] }); const errs = [];
  for (const id of ids) {
    const p = await b.newPage({ viewport: { width: 1280, height: 720 } }); p.on('pageerror', e => errs.push(id + ': ' + e.message)); p.on('console', m => { if (m.type() === 'error') errs.push(id + ' console: ' + m.text()); });
    await p.goto('http://localhost:8765/studio3d.html'); await p.waitForFunction('window.READY === true', null, { timeout: 120000 });
    const dir = `out_3d/${id}`; fs.mkdirSync(dir, { recursive: true }); await p.evaluate(s => window.loadScene(s), id);
    if (mode === 'stills' || mode === 'both') {
      const shots = [['hero', 1920, 1080, 0.0], ['square', 1080, 1080, 0.0], ['hero2', 1920, 1080, 0.18], ['hero3', 1920, 1080, 0.55]];
      for (const [n, w, h, t] of shots) { const t0 = Date.now(); const u = await p.evaluate(a => window.frame(a[0], a[1], a[2], a[3] ? { cam: a[3] } : {}), [t, w, h, n === 'square' ? { fov: 34 } : null]); fs.writeFileSync(`${dir}/${n}.jpg`, Buffer.from(u.split(',')[1], 'base64')); console.log(id, n, ((Date.now() - t0) / 1000).toFixed(1) + 's'); }
    }
    if (mode === 'video' || mode === 'both') {
      const F = 120, fd = `${dir}/frames`; fs.mkdirSync(fd, { recursive: true });
      for (let f = 0; f < F; f++) { const u = await p.evaluate(t => window.frame(t, 1280, 720), f / F); fs.writeFileSync(`${fd}/${String(f).padStart(4, '0')}.jpg`, Buffer.from(u.split(',')[1], 'base64')); }
      execSync(`ffmpeg -y -loglevel error -framerate 24 -i ${fd}/%04d.jpg -c:v libx264 -pix_fmt yuv420p -crf 25 -preset medium -movflags +faststart ${dir}/turntable.mp4`); console.log(id, 'turntable done');
    }
    await p.close();
  }
  console.log('errors:', errs); await b.close();
})();
