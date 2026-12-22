/* 收集每個版本、每個字型實際用到的字，輸出 {版本: {字型代號: "字"}}。
   用法：NODE_PATH=<有 playwright-core 的 node_modules> node src/fonts-used.cjs > used.json
   以瀏覽器算出來的 font-family 與字重為準（含對話框、選單、::before 文字與「顯示」面板切換後的字型）；
   程式才會插入的字（已複製、還有 N 天…）從 JS 原始碼取，加進該版本的每一個字型。 */
const { chromium, fs, path, LAB, VERSIONS, ALL, open, pool } = require('../test/browser.cjs');
const CODE = { 'Gazette Heavy': 'gazette-heavy', 'Gazette Bold': 'gazette-bold', Gazette: 'gazette-text', 'Gazette Label': 'gazette-label' };
const BASE = Array.from({ length: 95 }, (_, i) => String.fromCharCode(32 + i)).join('') + '，。、；：！？「」『』（）〈〉《》・…—～％＋－／　〇一二三四五六七八九十年月日';

(async () => {
  const b = await chromium.launch({ channel: 'chrome' }), used = Object.fromEntries(VERSIONS.map((v) => [v, {}])), odd = new Set();
  const jobs = ALL.flatMap((u) => [{ u, o: {} }, { u, o: { w: 390, h: 844, mobile: true } }, { u, o: { prefs: { face: 'sans', dir: 'h' } } }]);
  await pool(jobs, 8, async ({ u, o }) => {
    const { p, close } = await open(b, u, o);
    const r = await p.evaluate(() => {
      const out = {}, put = (c, s) => { const k = c.fontFamily.split(',')[0].replace(/["']/g, '').trim() + '|' + c.fontWeight; out[k] = (out[k] || '') + s; };
      const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      while (w.nextNode()) { const e = w.currentNode.parentElement; if (w.currentNode.data.trim() && !e.closest('script,style')) put(getComputedStyle(e), w.currentNode.data); }
      for (const e of document.querySelectorAll('body *')) for (const s of ['::before', '::after']) { const c = getComputedStyle(e, s), m = c.content.match(/^"(.+)"$/); if (m) put(c, m[1]); }
      return out;
    });
    for (const [k, s] of Object.entries(r)) {
      const [f, w] = k.split('|'), code = f === 'Lab Sans' ? 'sans-' + (w >= 600 ? 700 : w >= 450 ? 500 : 400) : CODE[f];
      if (!code) { odd.add(k); continue; }
      const v = u.split('/')[0];
      const set = (used[v][code] ||= new Set()); for (const ch of s) if (ch >= ' ') set.add(ch);
    }
    await close();
  });
  await b.close();
  for (const v of VERSIONS) {
    const js = ['base.js', v + '/app.js'].map((f) => fs.readFileSync(path.join(LAB, 'src', f), 'utf8').replace(/\/\*[\s\S]*?\*\/|^\s*\/\/.*$|\s\/\/ .*$/gm, '')).join('').match(/[^\x00-\x7f]/g) || [];
    for (const s of Object.values(used[v])) for (const ch of [...BASE, ...js]) s.add(ch);
  }
  if (odd.size) console.error('不認得的字型（會用系統字型）：' + [...odd].join('、'));
  console.log(JSON.stringify(Object.fromEntries(VERSIONS.map((v) => [v, Object.fromEntries(Object.entries(used[v]).sort().map(([k, s]) => [k, [...s].sort().join('')]))]))));
})();
