/* Safari 引擎的版面檢查：每一頁四種寬度，加上特大字級兩種寬度。需要 macOS 與 Xcode（或 Command Line Tools）。
   node webkit.cjs [版本]；加上 --shot 資料夾 會另外拍首頁 */
const { execFileSync, execFile } = require('child_process'), http = require('http'), os = require('os');
const { fs, path, ALL, ROOT, VERSIONS } = require('./browser.cjs');
const { spill, targets } = require('./checks.cjs');
const only = process.argv[2] && !process.argv[2].startsWith('--') ? process.argv[2] : '', at = process.argv.indexOf('--shot'), shot = at > 0 ? path.resolve(process.argv[at + 1]) : '';
const TYPE = { '.html': 'text/html; charset=utf-8', '.css': 'text/css', '.js': 'text/javascript', '.svg': 'image/svg+xml', '.webp': 'image/webp', '.png': 'image/png', '.jpg': 'image/jpeg', '.woff2': 'font/woff2' };
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'lab-webkit-')), bin = path.join(tmp, 'webkit');
const srv = http.createServer((q, r) => {
  const f = path.join(ROOT, path.normalize(decodeURIComponent(new URL(q.url, 'http://x').pathname)));
  if (!f.startsWith(ROOT) || !fs.existsSync(f) || !fs.statSync(f).isFile()) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { 'content-type': TYPE[path.extname(f)] || 'application/octet-stream', 'cache-control': 'max-age=600' }); fs.createReadStream(f).pipe(r);
});
srv.listen(0, '127.0.0.1', () => {
  const base = `http://127.0.0.1:${srv.address().port}/lab/redesign/`, h = 800;
  const js = `document.querySelectorAll('details.fold').forEach((d) => { d.open = true; }); const spill = ${spill}, targets = ${targets}; const o = spill().concat(targets().filter((x) => /24/.test(x[0]) || innerWidth > 340).map((x) => '點擊範圍' + x.join(' '))); const f = [...document.fonts].filter((x) => x.status === 'error').map((x) => x.family); if (f.length) o.push('字型載入失敗 ' + f.join()); return o.slice(0, 5).join('；');`;
  const jobs = ALL.filter((u) => u.startsWith(only)).flatMap((u) => {
    const v = u.split('/')[0], one = (w, size) => ({ url: base + u, w, h, js, initJS: size ? `localStorage.setItem('lab-${v}', '{"size":"xl"}')` : 'localStorage.clear()' });
    return [320, 390, 820, 1366].map((w) => one(w)).concat(VERSIONS.includes(v) ? [one(390, 1), one(1366, 1)] : []);
  });
  if (shot) for (const v of VERSIONS) for (const w of [1366, 390]) jobs.push({ url: `${base}${v}/index.html`, w, h, initJS: 'localStorage.clear()', out: path.join(shot, `webkit-${v}-${w}.png`) });
  fs.writeFileSync(path.join(tmp, 'jobs.json'), JSON.stringify(jobs));
  execFileSync('swiftc', ['-O', path.join(__dirname, 'webkit.swift'), '-o', bin], { stdio: ['ignore', 'ignore', 'inherit'] });
  execFile(bin, [path.join(tmp, 'jobs.json'), '6'], { maxBuffer: 1 << 26 }, (e, out) => {
    const l = out.trim().split('\n').filter(Boolean).sort(); srv.close(); srv.closeAllConnections(); fs.rmSync(tmp, { recursive: true });
    console.log(`WebKit：${jobs.length} 次檢查，問題 ${l.length} 項`); l.forEach((x) => console.log('- ' + x)); if (e) console.log(e.message.slice(0, 300)); process.exitCode = l.length || e ? 1 : 0;
  });
});
