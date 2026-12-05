const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fs = require('node:fs/promises');
const [origin, output, username, password] = process.argv.slice(2);
(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1050 }, ignoreHTTPSErrors: true });
  try {
    await fs.mkdir(output, { recursive: true });
    await page.goto(origin + '/accounts/login/');
    await page.locator('[name=username]').fill(username);
    await page.locator('[name=password]').fill(password);
    await page.locator('form:has([name=password]) button[type=submit]').click();
    await page.waitForURL('**/accounts/profile/');
    for (const theme of ['light', 'dark']) {
      await page.evaluate(value => localStorage.setItem('theme', value), theme);
      for (const [name, path] of Object.entries({
        home: '/', news: '/news/', article: '/news/arena-archive-singapore/',
        profile: '/accounts/profile/', teams: '/teams/', tournaments: '/tournaments/',
        matches: '/matches/', dashboard: '/dashboard/',
      })) {
        const response = await page.goto(origin + path, { waitUntil: 'load' });
        if (!response.ok()) throw new Error(path + ': ' + response.status());
        await page.waitForTimeout(1100);
        await page.screenshot({ path: output + '/' + theme + '-' + name + '.jpg', quality: 85 });
      }
    }
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
