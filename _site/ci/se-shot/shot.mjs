// A pixel check for the search-engines screen, without touching the app.
//
// What it renders: the index.html of the commit under review (pinned by SE_SHA), served the way the
// app serves it, at phone size, on the route «se». The bridge is stubbed and answers nothing, which is
// the honest state for this screen: it reads the reading bundled inside index.html, not the server.
//
// What it proves: the shape, the counts and the wording on that screen. What it does not prove: that
// the screen works on his phone - that needs the APK on his device, and it is reported that way.
import { chromium } from 'playwright';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';

const REPO = 'msalah3003-blip/msalah3003-blip.github.io';
const SHA = process.env.SE_SHA || 'HEAD';
const ROOT = 'android/app/src/main/assets';
const OUT = 'ci/se-shot/out';
const SRC = '/tmp/se-index.html';
const ROUTE = 'se';

const MIME = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8',
  '.png': 'image/png', '.webp': 'image/webp', '.svg': 'image/svg+xml',
  '.ttf': 'font/ttf', '.woff2': 'font/woff2', '.webmanifest': 'application/manifest+json',
};

const rawUrl = 'https://raw.githubusercontent.com/' + REPO + '/' + SHA + '/android/app/src/main/assets/index.html';
const got = await fetch(rawUrl);
if (!got.ok) {
  console.log('SE_SHOT=FAIL could not read ' + rawUrl + ' (status ' + got.status + ')');
  process.exit(1);
}
const html = await got.text();
fs.writeFileSync(SRC, html);
if (!/VIEWS\.se=/.test(html) || !html.includes('"search-engines":')) {
  console.log('SE_SHOT=FAIL ' + SHA + ' does not carry the search-engines screen - a shot of it would prove the old screen');
  process.exit(1);
}
console.log('source=' + rawUrl);
console.log('bytes=' + html.length);

const srv = http.createServer((req, res) => {
  const url = decodeURIComponent((req.url || '/').split('?')[0]);
  const file = (url === '/' || url === '/index.html') ? SRC : path.join(ROOT, url);
  if (file !== SRC && (!file.startsWith(ROOT) || !fs.existsSync(file) || fs.statSync(file).isDirectory())) {
    res.writeHead(404); res.end('not found'); return;
  }
  res.writeHead(200, { 'content-type': MIME[path.extname(file)] || 'application/octet-stream' });
  fs.createReadStream(file).pipe(res);
});

await new Promise((r) => srv.listen(8099, r));
fs.mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });

// No server behind this screen, and nothing to import: the bridge answers empty and the screen must
// still draw from the reading it carries.
await page.addInitScript(() => {
  const real = {
    req(id, method, p) { setTimeout(() => window.__r(id, 200, JSON.stringify({ ok: true })), 0); },
    base: () => 'http://localhost:8099',
    lockState: () => JSON.stringify({ on: false, hasPin: false, until: 0 }),
    vaultHasHost: () => '',
    getCfg: () => JSON.stringify({ profile: '', remote: '', local: '', unlockUntil: 0 }),
    bootMs: () => '0|0',
    appCode: () => 0,
    chatToken: () => '',
  };
  window.Android = new Proxy(real, { get: (t, k) => (k in t ? t[k] : () => '') });
});

await page.goto('http://localhost:8099/index.html', { waitUntil: 'load' });
await page.evaluate((route) => { try { go(route); } catch (e) { window.__goErr = String(e); } }, ROUTE);

let settled = true;
try {
  await page.waitForFunction(() => {
    const sc = document.querySelector('#sc');
    return !!sc && !sc.querySelector('.sk') && sc.innerText.length > 400;
  }, null, { timeout: 30000 });
} catch (e) { settled = false; }

const info = await page.evaluate(() => {
  const sc = document.querySelector('#sc') || document.body;
  return { text: sc.innerText, body: document.body.innerText, goErr: window.__goErr || '',
           title: (typeof TITLE !== 'undefined' && TITLE.se) || '' };
});

await page.screenshot({ path: path.join(OUT, 'se-full.png'), fullPage: true });

const robotsCard = page.locator('#sc .card', { hasText: 'مفيش روبوت مهم مقفول' }).first();
if (await robotsCard.count()) await robotsCard.screenshot({ path: path.join(OUT, 'se-robots.png') });
const engineCard = page.locator('#sc .card', { hasText: 'IndexNow' }).first();
if (await engineCard.count()) await engineCard.screenshot({ path: path.join(OUT, 'se-engine-indexnow.png') });
const sitesTop = page.locator('#sc h2', { hasText: 'المواقع' }).first();
if (await sitesTop.count()) {
  await sitesTop.scrollIntoViewIfNeeded();
  await page.screenshot({ path: path.join(OUT, 'se-sites.png') });
}

console.log('route=' + ROUTE + ' settled=' + settled);
if (info.goErr) console.log('go error: ' + info.goErr);
console.log('--- visible text ---');
console.log(info.text.slice(0, 5000));

const problems = [];
if (!settled) problems.push('the screen never finished drawing');
if (!info.body.includes('محركات البحث والزحف')) problems.push('the screen title is missing from the app bar');
if (info.title !== 'محركات البحث والزحف') problems.push('TITLE.se is not the screen title: ' + info.title);
if (!info.text.includes('آخر قراءة كاملة')) problems.push('the reading header card is missing');
if (!info.text.includes('جوجل')) problems.push('the Google row is missing');
if (!info.text.includes('IndexNow')) problems.push('the IndexNow row is missing');
if (!info.text.includes('مفيش روبوت مهم مقفول')) problems.push('the robots verdict card is missing');
if (!info.text.includes('غير متاح')) problems.push('no «غير متاح» anywhere - the screen is claiming numbers it did not read');
if (!info.text.includes('المعروفة')) problems.push('the per-site known/declared line is missing');
if (!info.text.includes('سجل الزحف')) problems.push('the crawl log section is missing');
if (!/1,026/.test(info.text)) problems.push('the main site page count is not printed as 1,026');
if (/undefined|NaN|\[object Object\]/.test(info.text)) problems.push('a raw JS value leaked onto the screen');
if (!/\d{4}/.test(info.text)) problems.push('no reading timestamp on the screen');

await browser.close();
srv.close();

if (problems.length) {
  console.log('SE_SHOT=FAIL ' + problems.join(' | '));
  process.exit(1);
}
console.log('SE_SHOT=PASS');
