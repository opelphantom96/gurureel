// GuruReel frame capture — deterministic: renderAt(t) + screenshot per frame.
// Usage: node render-frames.js <lesson.json> <frames-dir> [fps] [scene.html]
// Requires: playwright-core (PanenAI node_modules), headless_shell chromium.
const { chromium } = require('/home/hatch/workspace/hackathons-des-2026/slay-hacks/panenai/node_modules/playwright-core');
const fs = require('fs');
const path = require('path');

const SHELL = process.env.HOME + '/.cache/ms-playwright/chromium_headless_shell-1193/chrome-linux/headless_shell';
const SCENE = process.argv[5] || path.join(__dirname, 'scene.html');

(async () => {
  const lessonPath = process.argv[2];
  const outDir = process.argv[3];
  const fps = parseInt(process.argv[4] || '10', 10);
  const lesson = JSON.parse(fs.readFileSync(lessonPath, 'utf-8'));
  fs.mkdirSync(outDir, { recursive: true });
  const browser = await chromium.launch({ executablePath: SHELL, headless: true,
    args: ['--no-sandbox', '--disable-gpu', '--force-device-scale-factor=1'] });
  const page = await browser.newPage({ viewport: { width: 1280, height: 720 } });
  await page.goto('file://' + SCENE, { waitUntil: 'load' });
  await page.evaluate((l) => window.build(l), lesson);
  const duration = await page.evaluate(() => window.__duration);
  console.log('duration:', duration, 's; fps:', fps);
  const step = 1 / fps;
  let n = 0;
  for (let t = 0; t < duration; t += step) {
    await page.evaluate((tt) => window.renderAt(tt), t);
    await page.screenshot({ path: path.join(outDir, 'f' + String(n).padStart(5, '0') + '.jpg'),
      type: 'jpeg', quality: 82 });
    n++;
    if (n % 100 === 0) console.log('frame', n, '/', Math.round(duration * fps));
  }
  // final frame at exactly duration- epsilon so last scene is visible
  await page.evaluate((tt) => window.renderAt(tt), duration - 0.05);
  await page.screenshot({ path: path.join(outDir, 'f' + String(n).padStart(5, '0') + '.jpg'),
    type: 'jpeg', quality: 82 });
  n++;
  await browser.close();
  console.log('frames:', n);
  fs.writeFileSync(path.join(outDir, 'meta.json'), JSON.stringify({ duration, fps, frames: n }));
})().catch(e => { console.error(e); process.exit(1); });
