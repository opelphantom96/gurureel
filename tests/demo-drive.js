// GuruReel demo driver — drives the REAL app in headless Chromium through
// the full flow with a sample page (no mocks): pick sample -> extract (real
// vision) -> lesson+quiz (real text model) -> render (real video) -> quiz.
// Usage: node demo-drive.js [sampleIndex]  (default 2 = Pecahan Senilai)
const { chromium } = require('/home/hatch/workspace/hackathons-des-2026/slay-hacks/panenai/node_modules/playwright-core');
const fs = require('fs');
const path = require('path');

const OUT = path.join(__dirname, '..', 'demo', 'screenshots');
const BASE = 'http://127.0.0.1:8124/';
const SHELL = process.env.HOME + '/.cache/ms-playwright/chromium_headless_shell-1193/chrome-linux/headless_shell';
const sampleIndex = parseInt(process.argv[2] || '2', 10);

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const browser = await chromium.launch({ executablePath: SHELL, headless: true,
    args: ['--no-sandbox', '--disable-gpu'] });
  const page = await browser.newPage({ viewport: { width: 390, height: 844 } });
  page.on('console', m => { if (m.type() === 'error') console.log('[console]', m.text()); });
  await page.goto(BASE, { waitUntil: 'networkidle' });
  await page.waitForTimeout(1000);
  await page.screenshot({ path: path.join(OUT, '01-home.png') });

  // pick a sample page
  const samples = await page.$$('.sample');
  console.log('samples found:', samples.length);
  await samples[sampleIndex].click();
  await page.waitForTimeout(600);
  await page.screenshot({ path: path.join(OUT, '02-sample-chosen.png') });

  // extract (real vision call)
  await page.click('#extract-btn');
  await page.waitForSelector('#step2:not([hidden])', { timeout: 300000 });
  await page.waitForTimeout(600);
  const matText = await page.textContent('#material');
  console.log('MATERIAL:', matText.replace(/\s+/g, ' ').slice(0, 300));
  await page.evaluate(() => document.querySelector('#step2').scrollIntoView());
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(OUT, '03-material.png') });

  // lesson + quiz (real text model call)
  await page.click('#lesson-btn');
  await page.waitForSelector('#step3:not([hidden])', { timeout: 300000 });
  await page.waitForTimeout(600);
  const lesText = await page.textContent('#lesson-view');
  console.log('LESSON:', lesText.replace(/\s+/g, ' ').slice(0, 300));
  const warn = await page.textContent('#lesson-warn').catch(() => '');
  console.log('WARN:', warn);
  await page.evaluate(() => document.querySelector('#step3').scrollIntoView());
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(OUT, '04-lesson.png') });

  // render video (background job, ~1-2 min)
  await page.click('#render-btn');
  await page.waitForSelector('#player:not([hidden])', { timeout: 900000 });
  await page.waitForTimeout(800);
  const src = await page.getAttribute('#player', 'src');
  console.log('VIDEO:', src);
  await page.evaluate(() => document.querySelector('#step4').scrollIntoView());
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(OUT, '05-video.png') });

  // quiz: answer all 5 (pick option 1 each time), screenshot the score
  for (let i = 0; i < 5; i++) {
    await page.waitForSelector('.opt', { timeout: 10000 });
    const opts = await page.$$('.opt');
    await opts[1].click();
    await page.waitForTimeout(400);
    if (i === 0) await page.screenshot({ path: path.join(OUT, '06-quiz.png') });
    const next = await page.$('#quiz .primary');
    if (next) { await next.click(); await page.waitForTimeout(500); }
  }
  await page.waitForTimeout(500);
  const score = await page.textContent('#quiz');
  console.log('QUIZ RESULT:', score.replace(/\s+/g, ' ').slice(0, 200));
  await page.evaluate(() => document.querySelector('#quiz-box').scrollIntoView());
  await page.waitForTimeout(400);
  await page.screenshot({ path: path.join(OUT, '07-quiz-score.png') });

  await browser.close();
  console.log('done');
})().catch(e => { console.error(e); process.exit(1); });
