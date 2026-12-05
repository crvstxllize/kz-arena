const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fs = require('node:fs/promises');
const [origin, output, credentials] = process.argv.slice(2);
(async () => {
  const accounts = JSON.parse(await fs.readFile(credentials, 'utf8'));
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  await fs.mkdir(output, { recursive: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1050 }, ignoreHTTPSErrors: true });
  async function go(path) {
    let response = await page.goto(origin + path);
    if (!response.ok()) throw new Error(response.status() + ' ' + path);
  }
  async function shot(name) {
    await page.waitForTimeout(850);
    await page.screenshot({ path: output + '/' + name + '.jpg', quality: 86 });
  }
  async function login(username) {
    await page.context().clearCookies();
    await go('/accounts/login/');
    await page.locator('[name=username]').fill(username);
    await page.locator('[name=password]').fill(accounts[username]);
    await page.locator('form:has([name=password]) button[type=submit]').click();
    await page.waitForURL('**/accounts/profile/');
  }
  try {
    await login('ali_tablo');
    await go('/teams/Kairat/');
    const subscribe = page.locator('button[name=subscribed]');
    if (await subscribe.getAttribute('value') === '1') {
      await subscribe.click();
      await page.waitForLoadState('load');
    }
    await go('/accounts/feed/');
    if (await page.locator('.news-card').count() < 1) throw new Error('Personal feed is empty.');
    await shot('reader-feed');
    await go('/news/arena-archive-singapore/');
    await page.locator('button[data-type=like]').click();
    await page.locator('button[data-type=dislike]').click();
    if (await page.locator('button[data-type=dislike]').getAttribute('aria-pressed') !== 'true') {
      await page.waitForSelector('button[data-type=dislike][aria-pressed=true]');
    }
    await page.locator('button[data-type=dislike]').scrollIntoViewIfNeeded();
    await shot('reader-reaction');
    await login('aida_kort');
    await go('/dashboard/articles/create/');
    await page.locator('#id_title').fill('Проверка СРС №2');
    await page.locator('#id_content').fill('Черновик для проверки прав редактора.');
    await page.locator('#id_kind').selectOption('sport');
    await page.locator('input[name=teams]').nth(0).check();
    await page.locator('input[name=teams]').nth(1).check();
    await page.locator('form.dashboard-article-form button[type=submit]').click();
    await page.waitForURL('**/edit/');
    await shot('editor-draft');
    await login('saule_desk');
    await go('/dashboard/users/');
    await shot('admin-users');
    await go('/admin/taxonomy/discipline/');
    await shot('admin-discipline');
    console.log('Chrome', browser.version(), 'User feed + reaction; Editor draft; Admin users and disciplines');
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
