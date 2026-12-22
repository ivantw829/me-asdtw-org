/* axe-core：全部頁面 × 桌面日間與手機夜間；每種版型再加桌面夜間、手機日間與各版專屬設定。
   axe 判斷不了的對比（文字壓在紋理、漸層上）改用像素量：把文字變透明後截背景，拿最不利的背景色去算。 */
const { chromium, fs, VERSIONS, ALL, KEY, open, pool } = require('./browser.cjs');
const AXE = fs.readFileSync(require.resolve('axe-core/axe.min.js'), 'utf8');
const TAGS = ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa', 'wcag22aa', 'best-practice'];
const only = process.argv[2];

(async () => {
  const t0 = Date.now(), b = await chromium.launch({ channel: 'chrome' });
  const jobs = [];
  const add = (l, name, o) => l.forEach((u) => (!only || u.startsWith(only)) && jobs.push({ u, name, o }));
  add(ALL, '桌面日間', { unfold: true });
  add(ALL, '手機夜間', { w: 390, h: 844, mobile: true, dark: true, unfold: true });
  add(KEY, '桌面夜間', { dark: true });
  add(KEY, '手機日間', { w: 390, h: 844, mobile: true });
  add(KEY, '提高對比', { contrast: true });
  /* 中間寬度：圖片、太陽、磚塊最容易在這些寬度壓到字。首頁主視覺多看幾種寬度與字級 */
  add(KEY, '平板日間', { w: 820, h: 1000 });
  add(KEY, '小筆電夜間', { w: 1100, h: 700, dark: true });
  const HOME = KEY.filter((u) => u.endsWith('index.html'));
  for (const w of [560, 760, 940, 1024, 1200, 1500, 1920]) for (const dark of [false, true]) add(HOME, `${w}px${dark ? '夜間' : ''}`, { w, h: w < 1000 ? 1000 : 760, dark });
  for (const w of [820, 1100, 1366]) add(HOME, `${w}px 特大字`, { w, h: 768, prefs: { size: 'xl' } });
  add(KEY.filter((u) => u.startsWith('gazette')), '橫排黑體特大字', { prefs: { dir: 'h', face: 'sans', size: 'xl' } });
  const found = new Map(), unsure = new Map(); let n = 0, measured = 0;
  const note = (m, k, w) => { if (!m.has(k)) m.set(k, new Set()); m.get(k).add(w); };
  await pool(jobs, +process.env.TABS || 6, async ({ u, name, o }) => {
    const { p, bad, close } = await open(b, u, o);
    try {
      await p.evaluate(AXE);
      const r = await p.evaluate((t) => axe.run(document, { runOnly: t, resultTypes: ['violations', 'incomplete'] }).then((r) => {
        const f = (x) => x.map((v) => ({ id: v.id, tags: v.tags, nodes: v.nodes.map((q) => ({ t: q.target.join(' '), why: (q.any[0] || q.all[0] || q.none[0] || {}).message || '' })) }));
        return { v: f(r.violations), i: f(r.incomplete) };
      }), o.w && o.w !== 390 ? { type: 'rule', values: ['color-contrast', 'target-size', 'scrollable-region-focusable'] } : { type: 'tag', values: TAGS });   // 其他規則與寬度無關，1366 與 390 已經跑過整套
      n++;
      for (const v of r.v) for (const q of v.nodes) note(found, `${u.split('/')[0]}｜${v.id}｜${q.t.slice(0, 90)}｜${q.why.slice(0, 170)}`, `${u}（${name}）`);
      const cc = r.i.filter((x) => x.id === 'color-contrast').flatMap((x) => x.nodes);
      for (const v of r.i) if (v.id !== 'color-contrast') for (const q of v.nodes) note(unsure, `${u.split('/')[0]}｜${v.id}｜${q.t.slice(0, 80)}｜${q.why.slice(0, 120)}`, u);
      for (const x of await pixel(p, cc.map((x) => x.t))) { measured++; if (x.ratio < x.need) note(found, `${u.split('/')[0]}｜像素對比 ${x.ratio.toFixed(2)}＜${x.need}｜${x.t.slice(0, 90)}`, `${u}（${name}）`); }
    } catch (e) { note(found, `${u}｜執行失敗｜${e.message.split('\n')[0]}`, name); }
    bad.forEach((x) => note(found, `${u}｜${x}`, name));
    await close();
  });
  await b.close();
  const show = (m) => [...m].map(([k, s]) => `- ${k}\n    ${s.size} 處，例：${[...s].slice(0, 2).join('、')}`).join('\n');
  console.log(`axe：${n} 次掃描，另以像素量測 ${measured} 段文字，${((Date.now() - t0) / 1000).toFixed(0)} 秒`);
  console.log(found.size ? `問題 ${found.size} 項\n${show(found)}` : '問題 0 項');
  if (unsure.size) console.log(`需人工判斷 ${unsure.size} 項\n${show(unsure)}`);
  process.exitCode = found.size ? 1 : 0;
})();

/* 對每個選擇器：取文字實際佔的範圍，截「文字透明」時的畫面，找最不利的像素 */
async function pixel(p, sels) {
  if (!sels.length) return [];
  const info = await p.evaluate((sels) => sels.map((s) => {
    let e; try { e = document.querySelector(s); } catch (x) { return null; }
    if (!e || !e.checkVisibility({ opacityProperty: true, visibilityProperty: true })) return null;
    const r = document.createRange(), box = [];
    for (const c of e.childNodes) if (c.nodeType === 3 && c.data.trim()) { r.selectNodeContents(c); box.push(...[...r.getClientRects()].map((q) => [q.left + scrollX, q.top + scrollY, q.width, q.height])); }
    /* 可捲動的框（表格、程式碼）只量看得到的那一段，捲出去的部分截不到 */
    for (let q = e.parentElement; q && q !== document.body; q = q.parentElement) if (/auto|scroll/.test(getComputedStyle(q).overflowX)) {
      const f = q.getBoundingClientRect(), L = f.left + scrollX, R = f.right + scrollX;
      for (const k of box) { const l = Math.max(k[0], L), g = Math.min(k[0] + k[2], R); k[0] = l; k[2] = g - l; }
      break;
    }
    const c = getComputedStyle(e), svg = e.ownerSVGElement, px = parseFloat(c.fontSize) * (svg ? svg.getScreenCTM().a : 1), big = px >= 24 || (px >= 18.66 && +c.fontWeight >= 700);
    /* 行框上下比字身高：只看字身的高度，才不會把字外面的框線算成背景 */
    return { t: s, color: svg ? c.fill : c.color, need: big ? 3 : 4.5, box: box.filter((q) => q[2] > 1 && q[3] > 1).map(([x, y, w, h]) => (c.writingMode.startsWith('v') ? [x + w * .16, y, w * .68, h] : [x, y + h * .16, w, h * .68])) };
  }), sels);
  const list = info.filter((x) => x && x.box.length);
  if (!list.length) return [];
  await p.addStyleTag({ content: '*,*::before,*::after{color:transparent!important;-webkit-text-fill-color:transparent!important;text-shadow:none!important;caret-color:transparent!important;text-decoration-color:transparent!important}svg text,svg tspan{fill:transparent!important}' });
  /* 一張截圖最高只能到 16384px，長文要分段；每段重疊 200px，跨在段界上的文字才不會漏 */
  const H = await p.evaluate(() => document.documentElement.scrollHeight), W = await p.evaluate(() => document.documentElement.clientWidth), out = new Map();
  for (let top = 0; top < H; top += 7800) {
    const part = list.map((x) => ({ ...x, box: x.box.filter((q) => q[1] >= top && q[1] + q[3] <= top + 8000) })).filter((x) => x.box.length);
    if (!part.length) continue;
    const shot = (await p.screenshot({ fullPage: true, type: 'png', clip: { x: 0, y: top, width: W, height: Math.min(8000, H - top) } })).toString('base64');
    for (const r of await p.evaluate(worst, { shot, list: part.map((x) => ({ ...x, box: x.box.map(([a, b, w, h]) => [a, b - top, w, h]) })) })) if (!out.has(r.t) || out.get(r.t).ratio > r.ratio) out.set(r.t, r);
  }
  return [...out.values()];
}

async function worst({ shot, list }) {
  const im = new Image(); im.src = 'data:image/png;base64,' + shot; await im.decode();
  const cv = document.createElement('canvas'), g = cv.getContext('2d', { willReadFrequently: true });
  const lum = (r, g, b) => { const f = (v) => ((v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * f(r) + .7152 * f(g) + .0722 * f(b); };
  const out = [];
  for (const x of list) {
    const m = x.color.match(/[\d.]+/g).map(Number), L = lum(m[0], m[1], m[2]), all = [];
    for (const [a, b, w, h] of x.box) {
      const W = Math.min(Math.ceil(w), 1400), H = Math.min(Math.ceil(h), 900); cv.width = W; cv.height = H; g.drawImage(im, -Math.floor(a), -Math.floor(b));
      const d = g.getImageData(0, 0, W, H).data;
      for (let i = 0; i < d.length; i += 4 * 3) if (d[i + 3] > 250) { const l = lum(d[i], d[i + 1], d[i + 2]); all.push((Math.max(l, L) + .05) / (Math.min(l, L) + .05)); }
    }
    all.sort((a, b) => a - b);
    if (all.length) out.push({ t: x.t, need: x.need, ratio: all[Math.floor(all.length * .02)] });
  }
  return out;
}
