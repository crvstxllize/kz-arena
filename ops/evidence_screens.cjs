const { chromium } = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fs = require('node:fs/promises');
const path = require('node:path');
const evidence = path.resolve(process.argv[2]);
const escape = text => text.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
(async () => {
  const browser = await chromium.launch({ channel: 'chrome', headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 850 } });
  try {
    const read = name => fs.readFile(path.join(evidence, name), 'utf8');
    const take = async (name, title, material) => {
      await page.setContent('<meta charset="utf-8"><style>body{background:#f5f5f5;color:#182433;font:20px system-ui;margin:42px;}pre{white-space:pre-wrap;overflow-wrap:anywhere;background:white;border:1px solid #ddd;padding:22px;font:17px/1.4 monospace}</style><h1>'+escape(title)+'</h1><pre>'+escape(material.trim())+'</pre>');
      await page.locator('body').screenshot({ path: path.join(evidence, name+'.png') });
    };
    const ps = await read('compose-ps.txt');
    const compose = ps.split('\n').slice(1).filter(Boolean).map(line => {
      const name = line.trim().split(/\s+/)[0];
      const state = line.match(/(?:Exited|Up|Created)[^\n]*/)?.[0] || line;
      return name.padEnd(32) + state.trim();
    });
    await take('compose', 'Compose на macOS', '$ docker compose --profile ops ps -a\n\n'+compose.join('\n')+'\n\n'+await read('clean-seed.log'));
    const tests = (await read('tests.log')).split('\n').filter(line => /Found 17|System check|SRS|test_all_92_contracts|Ran 17|^OK|^test_search_changes|^test_staff_admin|^test_result_rolls/.test(line));
    await take('tests', 'Интеграционные тесты PostgreSQL', '$ docker compose exec -T -e SECURE_SSL_REDIRECT=0 web python manage.py test --noinput -v 2\n\n'+tests.join('\n'));
    await take('api-results', 'HTTPS и согласованная запись счёта', await read('api-tls.txt'));
    const report = JSON.parse(await read('final-search.json'));
    const plan = (await read('explain.txt')).split('\n').filter(line => /Bitmap|Execution Time|CREATE INDEX/.test(line));
    await take('search', 'PostgreSQL FTS и нагрузка поиска', (await read('load-seed.txt')).trim()+'\n'+
      'Запросов: '+report.requests+' · HTTP 200: '+report.codes['200']+' · p95: '+report.response_ms['95']+' мс\n\n'+plan.join('\n'));
    await take('restore', 'Восстановление отдельной PostgreSQL', (await read('backup.txt'))+'\n'+await read('restore.txt'));
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
