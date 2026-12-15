// A pixel check for the vault chips, without touching the app.
//
// The register screen gets its rows from the server (ctl('registry') over the native bridge), so the
// debug APK built in CI has nothing to show there - a screenshot from the emulator would be an empty
// screen. This harness renders the SAME index.html, with the same JS and CSS, at phone size, and
// answers the bridge with a fixture of four rows. The fixture lives here and nowhere else: it cannot
// reach the APK, because the APK is built from android/ and this file is not in it.
//
// What this proves: the shape and the counts of the chips and the locked-vault card.
// What it does not prove: that the screen works on his phone. That still needs an APK on his device.
import { chromium } from 'playwright';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';

const ROOT = 'android/app/src/main/assets';
const OUT = 'ci/vault-shot/out';
const FIXTURE = JSON.parse(fs.readFileSync('ci/vault-shot/fixture.json', 'utf8'));
const ROUTE = process.env.VAULT_ROUTE || 'gy';

const MIME = {
  '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8', '.json': 'application/json; charset=utf-8',
  '.png': 'image/png', '.webp': 'image/webp', '.svg': 'image/svg+xml',
  '.ttf': 'font/ttf', '.woff2': 'font/woff2', '.webmanifest': 'application/manifest+json',
};

const srv = http.createServer((req, res) => {
  const url = decodeURIComponent((req.url || '/').split('?')[0]);
  const file = path.join(ROOT, url === '/' ? '/index.html' : url);
  if (!file.startsWith(ROOT) || !fs.existsSync(file) || fs.statSync(file).isDirectory()) {
    res.writeHead(404); res.end('not found'); return;
  }
  res.writeHead(200, { 'content-type': MIME[path.extname(file)] || 'application/octet-stream' });
  fs.createReadStream(file).pipe(res);
});

await new Promise((r) => srv.listen(8098, r));
fs.mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2 });

// The app talks to the native side through window.Android.req(...) and gets its answer back through
// window.__r(id, status, text). Anything else the app asks of Android answers with an empty string,
// so a missing method cannot make the page throw before it draws.
await page.addInitScript(({ fixture }) => {
  const real = {
    req(id, method, p, body) {
      (window.__stubbed = window.__stubbed || []).push(String(p));
      let out = { ok: true };
      if (String(p).indexOf('/api/ctl/registry') === 0) out = fixture.registry;
      else if (String(p).indexOf('/api/ctl/accounts') === 0) out = { accounts: [] };
      setTimeout(() => window.__r(id, 200, JSON.stringify(out)), 0);
    },
    base: () => 'http://app.local',
    getCfg: () => JSON.stringify({ profile: '', remote: '', local: '', unlockUntil: 0 }),
    bootMs: () => '0|0',
    appCode: () => 0,
    chatToken: () => '',
  };
  window.Android = new Proxy(real, { get: (t, k) => (k in t ? t[k] : () => '') });
}, { fixture: FIXTURE });

await page.goto('http://localhost:8098/index.html', { waitUntil: 'load' });
await page.waitForTimeout(800);
await page.evaluate((route) => { try { go(route); } catch (e) { window.__goErr = String(e); } }, ROUTE);
await page.waitForTimeout(2500);

const shot = path.join(OUT, 'vault-chips.png');
await page.screenshot({ path: shot });
const text = await page.evaluate(() => (document.querySelector('#sc') || document.body).innerText.slice(0, 3000));
console.log('route=' + ROUTE);
console.log('shot=' + shot);
console.log('--- bridge paths the page asked for ---');
console.log(JSON.stringify(await page.evaluate(() => window.__stubbed || [])));
console.log('--- visible text ---');
console.log(text);
if (!/مش معروف|في الخزنة|باسورد/.test(text)) {
  console.log('VAULT_SHOT=FAIL the chips did not render');
  await browser.close(); srv.close(); process.exit(1);
}
console.log('VAULT_SHOT=PASS');
await browser.close();
srv.close();
