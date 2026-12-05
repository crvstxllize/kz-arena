const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const [origin, output] = process.argv.slice(2);

(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1050 }, ignoreHTTPSErrors: true });
  try {
    await page.goto(origin + '/news/?kind=sport&ordering=popular');
    const next = page.locator('.pagination a').filter({ hasText: 'Вперед' });
    await next.click();
    await page.waitForURL('**/*page=2*');
    let params = new URL(page.url()).searchParams;
    if (params.get('kind') !== 'sport' || params.get('ordering') !== 'popular') throw new Error('Lost pagination filters.');
    await page.locator('a').filter({ hasText: /^Сбросить$/ }).click();
    await page.waitForURL('**/news/?kind=sport');
    await page.locator('select[name=discipline]').selectOption('tennis');
    await page.locator('form:has(select[name=discipline]) button[type=submit]').click();
    await page.waitForURL('**/*discipline=tennis*');
    const disciplines = await page.locator('main article[data-discipline]').evaluateAll(rows => rows.map(row => row.dataset.discipline));
    if (!disciplines.length || !disciplines.every(value => value === 'tennis')) throw new Error('Unexpected filtered articles.');
    await page.waitForTimeout(950);
    await page.screenshot({ path: output + '/sport-filter.jpg', quality: 86 });
    console.log('Спорт/tennis, пагинация, сброс:', disciplines.length, 'публикации.');
    for (const path of ['/news/', '/teams/', '/tournaments/', '/matches/']) {
      await page.goto(origin + path);
      const animations = await page.evaluate(async () => {
        const cards = [...document.querySelectorAll('main [data-card-reveal]')];
        const delays = document.getAnimations().filter(a => a.id === 'card-reveal').map(a => a.effect.getTiming().delay);
        for (const card of cards) {
          card.scrollIntoView({ block: 'center', behavior: 'instant' });
          await new Promise(resolve => setTimeout(resolve, 40));
        }
        await new Promise(resolve => setTimeout(resolve, 1100));
        return { shown: cards.filter(card => +getComputedStyle(card).opacity === 1).length, total: cards.length, delays };
      });
      if (animations.shown !== animations.total) throw new Error(JSON.stringify(animations));
      console.log(path, JSON.stringify(animations));
    }
    await page.goto(origin + '/news/');
    await page.evaluate(() => scrollTo({ top: 400, behavior: 'instant' }));
    const original = await page.evaluate(() => scrollY);
    for (const result of ['dark', 'light']) {
      // Click through the same handler without a browser scrolling the header into view.
      await page.evaluate(() => document.getElementById('theme-toggle').click());
      await page.waitForFunction(theme => document.documentElement.dataset.theme === theme, result);
      const wave = await page.evaluate(() => document.getAnimations({ subtree: true }).some(a => a.animationName?.includes('theme')));
      await page.waitForTimeout(650);
      if (Math.abs(await page.evaluate(() => scrollY) - original) > 2) throw new Error('Theme moved the viewport.');
      await page.reload();
      if (await page.locator('html').getAttribute('data-theme') !== result) throw new Error('Theme was not persisted.');
      console.log('Тема', result, 'позиция', original, 'CSS-анимация наблюдалась:', wave);
    }
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
