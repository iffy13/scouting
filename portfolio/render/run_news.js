const { chromium } = require('playwright'); const fs = require('fs');
(async () => { const specs = JSON.parse(fs.readFileSync('news_specs.json'));
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-webgl', '--ignore-gpu-blocklist'] }); const errs = [];
  for (const s of specs) { const p = await b.newPage({ viewport: { width: 1280, height: 720 } }); p.on('pageerror', e => errs.push(e.message));
    await p.goto('http://localhost:8765/thumb3.html'); await p.waitForFunction('window.READY === true');
    const url = await p.evaluate(sp => window.renderSpec(sp), s.spec); fs.mkdirSync('out5', { recursive: true });
    fs.writeFileSync(`out5/${s.name}.jpg`, Buffer.from(url.split(',')[1], 'base64')); await p.close(); console.log('rendered', s.name); }
  console.log('errors', errs); await b.close(); })();
