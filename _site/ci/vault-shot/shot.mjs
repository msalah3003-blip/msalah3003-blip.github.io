// A pixel check for the vault chips and the locked-vault card, without touching the app.
//
// What it renders: the index.html of the commit under review (pinned by SHA below - the head of the
// vault change), served the way the app serves it, at phone size. The bridge is answered with a
// four-row imported register and a LOCKED vault, which is the state his point was about: the chips
// used to read «غير مقروء» for a count the bundled vault file already knows.
//
// What it proves: the shape and the counts on that screen. What it does not prove: that the screen
// works on his phone - that still needs the APK on his device.
import { chromium } from 'playwright';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';

const REPO = 'msalah3003-blip/msalah3003-blip.github.io';
const SHA = process.env.VAULT_SHA || '7057cd8dba05a9bf6186f66c37b9afe8f89ccf9d';
const ROOT = 'android/app/src/main/assets';
const OUT = 'ci/vault-shot/out';
const SRC = '/tmp/vault-index.html';
const ROUTE = process.env.VAULT_ROUTE || 'gy';

// Four rows as his phone holds them after importing the register file. Names and sites only:
// no username, no email, no token, no password. Three of the names are also in the bundled vault
// file, so a locked vault can still count them; the fourth is the one it cannot name.
const ROWS = [
  { name: 'AdSense',            url: 'https://adsense.google.com', plat: 'adsense',  state: 'في خط' },
  { name: 'Adsterra publisher', url: 'https://adsterra.com',       plat: 'adsterra', state: 'في خط' },
  { name: 'Payhip login',       url: 'https://payhip.com',         plat: 'payhip',   state: 'في خط' },
  { name: 'Noon Affiliate',     url: 'https://noon.com',           plat: 'noon',     state: 'في خط' },
];

const MIME = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8',
  '.png': 'image/png', '.webp': 'image/webp', '.svg': 'image/svg+xml',
  '.ttf': 'font/ttf', '.woff2': 'font/woff2', '.webmanifest': 'application/manifest+json',
};

// The screen under review is the branch's index.html, not whatever main happens to carry.
const rawUrl = 'https://raw.githubusercontent.com/' + REPO + '/' + SHA + '/android/app/src/main/assets/index.html';
const got = await fetch(rawUrl);
if (!got.ok) {
  console.log('VAULT_SHOT=FAIL could not read ' + rawUrl + ' (status ' + got.status + ')');
  process.exit(1);
}
const html = await got.text();
fs.writeFileSync(SRC, html);
if (!/lgChipCount/.test(html) || !html.includes('صف عليهم باسورد في ملف الخزنة')) {
  console.log('VAULT_SHOT=FAIL ' + SHA + ' does not carry the vault change - a shot of it would prove the old screen');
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

await new Promise((r) => srv.listen(8098, r));
fs.mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });

// The register rows live where the app keeps an imported file (localStorage, phone only), and the
// vault answers "locked" for every host - the state the chips used to lie about.
await page.addInitScript(({ rows }) => {
  try {
    localStorage.setItem('reg_import', JSON.stringify({
      at: '2026-12-15T13:00:00+02:00',
      d: { generated_at: '2026-12-15T13:00:00+02:00', rows },
    }));
  } catch (e) { window.__lsErr = String(e); }
  const real = {
    req(id, method, p, body) {
      (window.__stubbed = window.__stubbed || []).push(String(p));
      const out = String(p).indexOf('/api/ctl/registry') === 0 ? { accounts: [] } : { ok: true };
      setTimeout(() => window.__r(id, 200, JSON.stringify(out)), 0);
    },
    base: () => 'http://localhost:8098',
    lockState: () => JSON.stringify({ on: true, hasPin: true, until: 0 }),
    vaultHasHost: () => 'L',
    getCfg: () => JSON.stringify({ profile: '', remote: '', local: '', unlockUntil: 0 }),
    bootMs: () => '0|0',
    appCode: () => 0,
    chatToken: () => '',
  };
  window.Android = new Proxy(real, { get: (t, k) => (k in t ? t[k] : () => '') });
}, { rows: ROWS });

await page.goto('http://localhost:8098/index.html', { waitUntil: 'load' });
await page.evaluate((route) => { try { go(route); } catch (e) { window.__goErr = String(e); } }, ROUTE);

// Wait for the screen to finish drawing, not for a fixed number of milliseconds: the tab paints
// skeleton cards first and fills them when its reads come back.
let settled = true;
try {
  await page.waitForFunction(() => {
    const sc = document.querySelector('#sc');
    return !!sc && !sc.querySelector('.sk');
  }, null, { timeout: 30000 });
} catch (e) { settled = false; }

const info = await page.evaluate(() => {
  const sc = document.querySelector('#sc') || document.body;
  const allBtn = Array.from(sc.querySelectorAll('button')).find((b) => b.textContent.trim().startsWith('الكل'));
  const chipsCard = allBtn ? allBtn.closest('.card') : null;
  return {
    chips: chipsCard ? chipsCard.innerText : '',
    text: sc.innerText,
    goErr: window.__goErr || '',
    lsErr: window.__lsErr || '',
    stubbed: window.__stubbed || [],
  };
});

// Two readable crops of the same screen - the chips row and the locked-vault card - plus the whole
// page, so nothing is cropped away.
const chipsCard = page.locator('#sc .card', { has: page.locator('button', { hasText: 'الكل' }) }).first();
if (await chipsCard.count()) await chipsCard.screenshot({ path: path.join(OUT, 'vault-chips.png') });
const vaultCard = page.locator('#sc .card', { hasText: 'صف عليهم باسورد في ملف الخزنة' }).first();
if (await vaultCard.count()) await vaultCard.screenshot({ path: path.join(OUT, 'vault-card.png') });
await page.screenshot({ path: path.join(OUT, 'vault-screen-full.png'), fullPage: true });

console.log('route=' + ROUTE + ' settled=' + settled);
console.log('--- chips row ---');
console.log(info.chips);
console.log('--- bridge paths the page asked for ---');
console.log(JSON.stringify(info.stubbed));
if (info.goErr) console.log('go error: ' + info.goErr);
if (info.lsErr) console.log('localStorage error: ' + info.lsErr);
console.log('--- visible text ---');
console.log(info.text.slice(0, 4000));

const problems = [];
if (!settled) problems.push('the screen never finished drawing (skeleton still on it)');
if (!info.chips) problems.push('no chips row on the screen');
if (info.chips && !info.chips.includes('في الخزنة')) problems.push('the password chip does not say «في الخزنة»');
if (info.chips && !info.chips.includes('مش معروف')) problems.push('the other chips do not say «مش معروف»');
if (info.chips && info.chips.includes('غير مقروء')) problems.push('a chip still reads «غير مقروء»');
if (!info.text.includes('صف عليهم باسورد في ملف الخزنة')) problems.push('the locked-vault card is missing');

await browser.close();
srv.close();

if (problems.length) {
  console.log('VAULT_SHOT=FAIL ' + problems.join(' | '));
  process.exit(1);
}
console.log('VAULT_SHOT=PASS');
