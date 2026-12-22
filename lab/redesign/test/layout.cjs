/* 版面、操作與降級：重排、文字間距、字放大兩倍、點擊範圍、鍵盤、沒有 JavaScript、動態 */
const { chromium, ALL, KEY, open, pool } = require('./browser.cjs');
const { spill, targets } = require('./checks.cjs');
const only = process.argv[2];
const pick = (l) => l.filter((u) => !only || u.startsWith(only));
const SPACING = '*{line-height:1.5!important;letter-spacing:.12em!important;word-spacing:.16em!important}p{margin-bottom:2em!important}';
const found = new Map();
const note = (k, w) => { if (!found.has(k)) found.set(k, new Set()); found.get(k).add(w); };

/* 目前焦點：是否看得到、沒被固定的列蓋住、有沒有焦點框 */
const focus = () => {
  const e = document.activeElement;
  if (!e || e === document.body) return null;
  const vis = e.matches('input[type=radio]') ? e.nextElementSibling || e : e;
  const r = vis.getBoundingClientRect(), hit = [];
  for (const [fx, fy] of [[.5, .5], [.1, .2], [.9, .2], [.1, .8], [.9, .8]]) {
    const x = r.left + r.width * fx, y = r.top + r.height * fy, t = x >= 0 && y >= 0 && x < innerWidth && y < innerHeight ? document.elementFromPoint(x, y) : null;
    hit.push(!!t && (vis.contains(t) || e.contains(t) || t.contains(vis) || (e.closest('label') && e.closest('label').contains(t))));
  }
  const ring = [vis, e].some((q) => { const c = getComputedStyle(q); return c.outlineStyle !== 'none' && parseFloat(c.outlineWidth) >= 2; });
  if (!e.dataset.fid) e.dataset.fid = String((window.__f = (window.__f || 0) + 1));
  return { id: e.dataset.fid, name: `${e.tagName.toLowerCase()} ${(e.textContent || e.name || '').trim().slice(0, 16)}`, seen: hit.filter(Boolean).length, ring };
};

(async () => {
  const t0 = Date.now(), b = await chromium.launch({ channel: 'chrome' });
  const small = new Map(), stats = { reflow: 0, tab: 0, nojs: 0 };
  const jobs = [];
  pick(ALL).forEach((u) => jobs.push({ u, k: 'reflow' }));
  pick(KEY).forEach((u) => jobs.push({ u, k: 'zoom' }, { u, k: 'tab' }, { u, k: 'tabm' }, { u, k: 'nojs' }, { u, k: 'motion' }));
  await pool(jobs, +process.env.TABS || 6, async ({ u, k }) => {
    try {
      if (k === 'reflow') {   // 一次載入，逐一改視窗寬
        const { p, bad, close } = await open(b, u, { w: 320, h: 700, unfold: true });
        for (const w of [320, 390, 768, 1024, 1160, 1280, 1366, 1920]) {
          await p.setViewportSize({ width: w, height: 800 });
          for (const x of await p.evaluate(spill)) note(`${u.split('/')[0]}｜${x}`, `${u} @${w}`);
          if (w === 390 || w === 1366) for (const [lv, s, ex] of await p.evaluate(targets)) { const key = `${lv}｜${u.split('/')[0]}｜${s}｜${ex.split(' ')[0].split('×').map((n) => (n < 24 ? '<24' : n < 44 ? '<44' : '夠')).join('×')}`; if (!small.has(key)) small.set(key, new Set()); small.get(key).add(`${ex} @${w} ${u}`); }
          stats.reflow++;
        }
        await p.addStyleTag({ content: SPACING });
        for (const w of [320, 1366]) { await p.setViewportSize({ width: w, height: 800 }); for (const x of await p.evaluate(spill)) note(`${u.split('/')[0]}｜加寬間距｜${x}`, `${u} @${w}`); }
        bad.forEach((x) => note(`${u}｜${x}`, '載入'));
        await close();
      } else if (k === 'zoom') {   // 只放大文字兩倍，以及最窄螢幕加上特大字級
        const { p, close } = await open(b, u, { w: 1280, h: 800, unfold: true });
        await p.addStyleTag({ content: 'html{font-size:200%!important}' });
        for (const w of [1280, 1920]) { await p.setViewportSize({ width: w, height: 800 }); for (const x of await p.evaluate(spill)) note(`${u.split('/')[0]}｜字放大兩倍｜${x}`, `${u} @${w}`); }
        await close();
        const q = await open(b, u, { w: 320, h: 700, prefs: { size: 'xl' }, unfold: true });
        for (const w of [320, 390, 768, 1024, 1366, 1600]) { await q.p.setViewportSize({ width: w, height: 800 }); for (const x of await q.p.evaluate(spill)) note(`${u.split('/')[0]}｜特大字級｜${x}`, `${u} @${w}`); }
        await q.close();
      } else if (k === 'tab' || k === 'tabm') {
        const { p, close } = await open(b, u, k === 'tab' ? { w: 1366, h: 768 } : { w: 390, h: 720 });
        const seen = new Set();
        for (let i = 0; i < 90; i++) {
          await p.keyboard.press('Tab');
          const f = await p.evaluate(focus);
          if (!f) break;
          if (seen.has(f.id)) { if (i < 3) note(`${u}｜鍵盤可能被困住：${f.name}`, k); break; }
          seen.add(f.id); stats.tab++;
          if (!f.ring) note(`${u.split('/')[0]}｜沒有焦點框｜${f.name}`, u);
          if (f.seen < 3) note(`${u.split('/')[0]}｜焦點被遮住（5 點只見 ${f.seen}）｜${f.name}`, `${u} ${k}`);
        }
        if (seen.size < 8) note(`${u}｜Tab 只到得了 ${seen.size} 個元素`, k);
        await close();
      } else if (k === 'nojs') {
        const get = async (o) => { const { p, close } = await open(b, u, o); const r = await p.evaluate(() => ({ t: document.querySelector('main').innerText.replace(/\s/g, '').length, dead: [...document.querySelectorAll('button:not([popovertarget]),form,details[data-menu]')].filter((e) => e.checkVisibility()).map((e) => e.tagName + ' ' + e.textContent.trim().slice(0, 12)) })); await close(); return r; };
        const [off, on] = [await get({ nojs: true }), await get({})]; stats.nojs++;
        off.dead.forEach((x) => note(`${u.split('/')[0]}｜沒有 JavaScript 時留下按不動的控制項｜${x}`, u));
        if (off.t < on.t * .8) note(`${u}｜沒有 JavaScript 時內容變少：${off.t}／${on.t} 字`, '');
      } else {   // 沒有要求減少動態時，也不該有停不下來的動畫
        const { p, close } = await open(b, u, { motion: true });
        await p.waitForTimeout(900);
        for (const x of await p.evaluate(() => document.getAnimations().filter((a) => a.playState === 'running').map((a) => (a.effect.getTiming().iterations === Infinity ? '無限動畫 ' : '超過 1 秒的動畫 ') + (a.animationName || a.transitionProperty)))) note(`${u.split('/')[0]}｜${x}`, u);
        await close();
      }
    } catch (e) { note(`${u}｜${k} 執行失敗｜${e.message.split('\n')[0]}`, ''); }
  });
  await b.close();
  const show = (m) => [...m].sort().map(([q, s]) => `- ${q}\n    ${s.size} 處，例：${[...s].slice(0, 2).join('、')}`).join('\n');
  console.log(`版面 ${stats.reflow} 組寬度、鍵盤 ${stats.tab} 個焦點、無 JavaScript ${stats.nojs} 頁，${((Date.now() - t0) / 1000).toFixed(0)} 秒`);
  console.log(found.size ? `問題 ${found.size} 項\n${show(found)}` : '問題 0 項');
  console.log(small.size ? `點擊範圍偏小 ${small.size} 種\n${show(small)}` : '點擊範圍都在 44px 以上');
  process.exitCode = found.size ? 1 : 0;
})();
