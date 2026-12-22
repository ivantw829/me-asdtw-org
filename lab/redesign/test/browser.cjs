/* 測試共用：直接從磁碟提供檔案（不開伺服器、不連外），並限制同時開的分頁數。
   需要 playwright-core 與 axe-core：NODE_PATH=<某個 node_modules> node a11y.cjs */
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright-core');
const ROOT = path.resolve(__dirname, '../../..'), LAB = path.resolve(__dirname, '..');
const MIME = { '.html': 'text/html; charset=utf-8', '.css': 'text/css; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.svg': 'image/svg+xml', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.woff2': 'font/woff2', '.ico': 'image/x-icon' };
const VERSIONS = ['gazette'];
const pages = (v) => [...fs.readdirSync(path.join(LAB, v)).filter((f) => f.endsWith('.html')), ...fs.readdirSync(path.join(LAB, v, 'articles')).map((f) => 'articles/' + f)].map((f) => v + '/' + f);
const ALL = VERSIONS.flatMap(pages);
/* 每種版型各一頁 */
const KEY = VERSIONS.flatMap((v) => ['index', 'about', 'articles', 'advocacy', 'events', 'timeline', 'projects', 'press', 'sponsor', 'join', '404', 'articles/npp-member-rights-guide', 'articles/autism-youth-identity-essay'].map((p) => `${v}/${p}.html`));

/* o.host='localhost' 會被瀏覽器當成安全來源，剪貼簿才能用；一樣直接讀磁碟，沒有真的伺服器 */
async function open(b, url, o = {}) {
  const host = o.host || 'lab.test';
  const ctx = await b.newContext({ viewport: { width: o.w || 1366, height: o.h || 800 }, colorScheme: o.dark ? 'dark' : 'light', reducedMotion: o.motion ? 'no-preference' : 'reduce', forcedColors: o.forced ? 'active' : 'none', contrast: o.contrast ? 'more' : 'no-preference', javaScriptEnabled: !o.nojs, deviceScaleFactor: 1, ...(o.mobile ? { isMobile: true, hasTouch: true } : {}) });
  const bad = [];
  await ctx.route('**/*', (r) => {
    const u = new URL(r.request().url());
    if (u.host !== host) { bad.push('外部請求 ' + u.href); return r.abort(); }
    let f = path.join(ROOT, decodeURIComponent(u.pathname));
    if (!fs.existsSync(f)) { bad.push('404 ' + u.pathname); return r.fulfill({ status: 404, body: '' }); }
    return r.fulfill({ status: 200, contentType: MIME[path.extname(f)] || 'application/octet-stream', body: fs.readFileSync(f), headers: { 'access-control-allow-origin': '*' } });
  });
  const v = url.split('/')[0];
  if (o.prefs) await ctx.addInitScript(([k, s]) => localStorage.setItem(k, s), ['lab-' + v, JSON.stringify(o.prefs)]);
  const p = await ctx.newPage();
  p.on('pageerror', (e) => bad.push('JS 錯誤 ' + e.message));
  await p.goto(`http://${host}/lab/redesign/` + url, { waitUntil: 'load' });
  if (!o.nojs) await p.evaluate(() => document.fonts.ready.then(() => 1));
  if (o.unfold) await p.evaluate(() => document.querySelectorAll('details.fold').forEach((d) => { d.open = true; }));   // 收合的細節也要檢查
  return { p, bad, close: () => ctx.close() };
}

async function pool(jobs, n, fn) {
  let i = 0;
  await Promise.all(Array.from({ length: Math.min(n, jobs.length) }, async () => { while (i < jobs.length) { const j = jobs[i++]; await fn(j); } }));
}
module.exports = { chromium, fs, path, LAB, ROOT, VERSIONS, ALL, KEY, open, pool };
