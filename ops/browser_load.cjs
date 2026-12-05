const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fs = require('node:fs/promises');
const [origin, output] = process.argv.slice(2);

async function measure(page, path) {
  const response = await page.goto(origin + path, { waitUntil: 'load' });
  if (!response.ok()) throw new Error(path + ': ' + response.status());
  return page.evaluate(async () => {
    const navigation = performance.getEntriesByType('navigation')[0];
    const mainCard = document.querySelector('article.news-detail, #news-grid article');
    const animations = mainCard ? mainCard.getAnimations() : [];
    await Promise.allSettled(animations.map(animation => animation.finished));
    return { path: location.pathname, load: navigation.loadEventEnd,
      response: navigation.responseEnd, cardSettled: performance.now() };
  });
}

(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, ignoreHTTPSErrors: true });
    const records = [];
    for (let i = 0; i < 20; i++) {
      records.push(await measure(page, i % 2 ? '/news/' : '/news/arena-archive-singapore/'));
    }
    const p95 = field => records.map(r => r[field]).sort((a, b) => a - b)[Math.ceil(records.length * .95) - 1];
    await fs.writeFile(output, JSON.stringify({ browser: browser.version(), utc: new Date().toISOString(),
      p95LoadMs: p95('load'), p95CardSettledMs: p95('cardSettled'), records }, null, 2));
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
