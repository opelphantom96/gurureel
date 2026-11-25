// Render book-page HTML files to PNG (book-page photos for the test set).
const { chromium } = require('/home/hatch/workspace/hackathons-des-2026/slay-hacks/panenai/node_modules/playwright-core');
const fs = require('fs'); const path = require('path');
const SHELL = process.env.HOME + '/.cache/ms-playwright/chromium_headless_shell-1193/chrome-linux/headless_shell';
const DIR = __dirname;
(async () => {
  const browser = await chromium.launch({ executablePath: SHELL, headless: true, args: ['--no-sandbox','--disable-gpu'] });
  const page = await browser.newPage({ viewport: { width: 988, height: 1300 } });
  for (const f of fs.readdirSync(DIR).filter(x => x.endsWith('.html'))) {
    const id = f.replace('.html','');
    await page.goto('file://' + path.join(DIR, f), { waitUntil: 'load' });
    await page.waitForTimeout(300);
    await page.screenshot({ path: path.join(DIR, id + '.png') });
    console.log('rendered', id);
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
