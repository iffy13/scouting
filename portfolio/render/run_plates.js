// Clean 4K "plates" for the designed compositions:  node run_plates.js [name,name]
// Each plate = scene + camera shift/angle so the subject leaves room for ad copy. Output: out_3d/plates/<name>.jpg (3840x2160)
const { chromium } = require('playwright'); const fs = require('fs');
const PLATES = {
  'serum-ad':     { scene: 'serum',       t: 0.00, shift: -6,  cam: { pos: [5.0, 5.4, 8.6], target: [0, 1.65, 0], fov: 25 } },
  'jar-ad':       { scene: 'jar',         t: 0.02, shift: -6,  cam: { pos: [5.6, 6.2, 8.8], target: [.3, 1.0, 0], fov: 30 } },
  'lamp-ad':      { scene: 'lamp',        t: 0.05, shift: -6,  cam: { pos: [5.0, 4.6, 7.4], target: [.5, 1.7, 0], fov: 30 } },
  'knights-ad':   { scene: 'knight-pair', t: 0.00, shift: 0,   cam: { pos: [0, 4.9, 12.2], target: [0, 2.3, 0], fov: 28 } },
  'streamer-ad':  { scene: 'chibi-pink',  t: 0.05, shift: 7,   cam: { pos: [0, 3.9, 10.6], target: [0, 2.35, 0], fov: 32 } },
  'streamer2-ad': { scene: 'chibi-mint',  t: 0.30, shift: -7,  cam: { pos: [0, 3.9, 10.6], target: [0, 2.35, 0], fov: 32 } },
};
(async () => {
  const names = process.argv[2] ? process.argv[2].split(',') : Object.keys(PLATES);
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader'] }); const errs = [];
  fs.mkdirSync('out_3d/plates', { recursive: true });
  for (const n of names) {
    const c = PLATES[n]; const p = await b.newPage({ viewport: { width: 1280, height: 720 } }); p.on('pageerror', e => errs.push(n + ': ' + e.message));
    await p.goto('http://localhost:8765/studio3d.html'); await p.waitForFunction('window.READY === true'); await p.evaluate(s => window.loadScene(s), c.scene);
    const u = await p.evaluate(a => window.frame(a.t, 3840, 2160, { cam: a.cam, shift: a.shift }), c); fs.writeFileSync(`out_3d/plates/${n}.jpg`, Buffer.from(u.split(',')[1], 'base64')); console.log(n, 'ok'); await p.close();
  }
  console.log('errors', errs); await b.close();
})();
