/* 互動行為：篩選與標籤、設定保存、選單與說明框的鍵盤操作、複製、可捲動的表格
   node behave.cjs [版本] */
const { chromium, VERSIONS, open, pool } = require('./browser.cjs');
const only = process.argv[2], bad = []; let n = 0;
const T = [];
const test = (name, vs, fn) => vs.filter((v) => !only || v === only).forEach((v) => T.push([v, name, fn]));
const root = (p) => p.evaluate(() => ({ ...document.documentElement.dataset }));
const live = async (p) => { await p.waitForTimeout(110); return p.textContent('[data-live]'); };
const shown = (p) => p.$$eval('#list [data-cat]', (l) => l.filter((e) => e.checkVisibility()).map((e) => ({ cat: e.dataset.cat, tags: (e.dataset.tags || '').split('|') })));
const focus = (p) => p.evaluate(() => { const e = document.activeElement; return { tag: e.tagName, id: e.id, name: e.name || '', value: e.value || '', text: e.textContent.trim().slice(0, 40), menu: !!e.closest('details[data-menu]'), pop: e.closest('[popover]')?.id || '' }; });

for (const [page, unit] of [['articles', '篇'], ['events', '場'], ['projects', '件'], ['timeline', '筆']]) test(`${page} 分類篩選`, VERSIONS, async (v, go, ok) => {
  const p = await go(`${v}/${page}.html`), all = (await shown(p)).length;
  ok(all > 5, '一開始列出全部', all);
  ok((await p.textContent('[data-count]')).trim() === `共 ${all} ${unit}`, '條數與畫面一致', await p.textContent('[data-count]'));
  const cats = await p.$$eval('form[data-filter] input[name=category]', (l) => l.map((i) => i.value).filter(Boolean));
  for (const c of cats) {
    await p.focus('form[data-filter] input[name=category]:checked'); await p.evaluate((c) => { const i = [...document.querySelectorAll('input[name=category]')].find((i) => i.value === c); i.focus(); }, c); await p.keyboard.press('Space');
    const s = await shown(p);
    ok(s.length && s.every((x) => x.cat === c), `「${c}」只剩這一類`, s.length);
    ok(new URL(p.url()).searchParams.get('category') === c, '網址記住分類', p.url());
    ok((await live(p)) === `${c}，共 ${s.length} ${unit}`, '報讀器聽得到結果', await p.textContent('[data-live]'));
    ok((await focus(p)).value === c, '焦點留在選項上');
    ok(await p.$$eval('#list [data-group]', (l) => l.every((g) => g.checkVisibility() === !!g.querySelector('[data-cat]:not([hidden])'))), '沒有空的分組標題');
  }
  const last = cats.at(-1), want = (await shown(p)).length; await p.reload(); ok((await shown(p)).length === want && (await p.$eval('input[name=category]:checked', (i) => i.value)) === last, '重新整理後仍是同一類');
});

test('文章標籤與搜尋', VERSIONS, async (v, go, ok) => {
  const p = await go(`${v}/articles.html`), all = (await shown(p)).length;
  const tags = await p.$$eval('#tag option', (l) => l.map((o) => [o.value, o.textContent.trim()]).filter((x) => x[0]));
  ok(tags.length > 5, '標籤選單有內容', tags.length);
  for (const [t, label] of tags) { await p.selectOption('#tag', t); const s = await shown(p); ok(s.length && s.every((x) => x.tags.includes(t)) && label.includes(String(s.length)), `標籤「${t}」篇數與結果一致`, `${label} → ${s.length}`); }
  await p.selectOption('#tag', '');
  await p.fill('input[name=q]', '不會有這種東西'); await p.waitForTimeout(330);
  ok((await shown(p)).length === 0 && await p.isVisible('[data-none]'), '沒有結果時顯示說明'); ok((await live(p)) === '沒有符合的項目', '沒有結果也會報讀', await p.textContent('[data-live]'));
  await p.fill('input[name=q]', ''); await p.waitForTimeout(330); ok((await shown(p)).length === all && !(await p.isVisible('[data-none]')), '清空後恢復全部');
  await p.focus('input[name=q]'); await p.keyboard.type('Discord'); await p.keyboard.press('Enter'); await p.waitForTimeout(50);
  ok(/articles\.html\?q=Discord/.test(p.url()) && (await shown(p)).length > 0 && (await shown(p)).length < all, '按 Enter 不會離開頁面', p.url());
  await p.goto(p.url().replace(/articles\.html.*/, 'articles/npp-member-rights-guide.html'));
  const a = await p.$('a[href*="?tag="]'), t = (await a.textContent()).trim().replace(/^#/, ''); await a.click(); await p.waitForLoadState();
  const s = await shown(p); ok(s.length && s.every((x) => x.tags.includes(new URL(p.url()).searchParams.get('tag'))), '從文章點標籤會直接篩好', `${t} ${s.length}`);
  ok((await p.$eval('#tag', (e) => e.value)) === new URL(p.url()).searchParams.get('tag'), '選單同步顯示目前標籤');
  await p.goto(p.url().replace(/\?.*/, '?tag=%E6%B2%92%E6%9C%89&category=%E6%B2%92%E6%9C%89')); ok((await shown(p)).length === all, '網址帶不存在的條件時列出全部');
});

test('設定會保存並套用到別頁', VERSIONS, async (v, go, ok) => {
  const p = await go(`${v}/about.html`, { motion: true });   // 系統要求減少動態時，動態選項不會出現
  const prefs = (await p.$$eval('[data-pref]', (l) => l.map((f) => [f.dataset.pref, [...f.querySelectorAll('input')].map((i) => i.value)]))).sort((a) => (a[0] === 'size' ? 1 : -1));   // 字級最後設：放大後會換成窄版，標題方向的選項就收起來了
  const set = async (k, val) => { if (!(await p.evaluate(() => document.querySelector('details[data-menu]').open))) await p.click('details[data-menu] > summary'); await p.evaluate(([k, val]) => document.querySelector(`details [data-pref="${k}"] input[value="${val}"]`).focus(), [k, val]); await p.keyboard.press('Space'); };
  for (const [k, vals] of new Map(prefs)) for (const val of vals.filter((x) => x !== 'auto').concat('auto')) {
    await set(k, val); const now = (await root(p))[k];
    ok(val === 'auto' ? now === undefined : now === val, `${k}=${val} 立刻生效`, String(now));
  }
  const pick = Object.fromEntries([...new Map(prefs)].map(([k, vals]) => [k, vals.filter((x) => x !== 'auto').at(-1)]));
  for (const k in pick) await set(k, pick[k]);
  await p.goto(p.url().replace('about.html', 'projects.html')); const d = await root(p);
  for (const k in pick) { ok(d[k] === pick[k], `${k} 換頁後還在`, d[k]); ok(await p.$eval(`details [data-pref="${k}"] input:checked`, (i) => i.value) === pick[k], `${k} 面板顯示目前選項`); }
});

test('設定在畫面出現前就套用', VERSIONS, async (v, go, ok) => {
  const p = await go(`${v}/index.html`, { prefs: { theme: 'dark', size: 'xl' } });
  ok(await p.evaluate(() => { const s = [...document.head.querySelectorAll('script')]; return s.some((x) => !x.defer && !x.async && /localStorage/.test(x.textContent)); }), '頁首有同步套用設定的程式');
  const d = await root(p); ok(d.theme === 'dark' && d.size === 'xl', '開頁就是深色特大字', JSON.stringify(d));
});

test('「顯示」選單', VERSIONS, async (v, go, ok) => {
  const p = await go(`${v}/index.html`), isOpen = () => p.evaluate(() => document.querySelector('details[data-menu]').open);
  await p.focus('details[data-menu] > summary'); await p.keyboard.press('Enter'); ok(await isOpen(), 'Enter 打開');
  await p.keyboard.press('Tab'); ok((await focus(p)).menu, 'Tab 進到面板裡', JSON.stringify(await focus(p)));
  await p.keyboard.press('Escape'); ok(!(await isOpen()) && (await focus(p)).tag === 'SUMMARY', 'Esc 關閉並回到按鈕', JSON.stringify(await focus(p)));
  await p.keyboard.press('Enter'); await p.mouse.click(5, 500); ok(!(await isOpen()), '點外面會關閉');
  await p.focus('details[data-menu] > summary'); await p.keyboard.press('Enter'); for (let i = 0; i < 12 && (await focus(p)).menu; i++) await p.keyboard.press('Tab'); ok(!(await isOpen()) && !(await focus(p)).menu, 'Tab 離開後自動收起');
});

test('贊助頁說明框', VERSIONS, async (v, go, ok) => {
  const p = await go(`${v}/sponsor.html`, { host: 'localhost', clip: true });
  for (const id of ['transfer-dialog', 'goal-history-dialog']) {
    const vis = () => p.evaluate((id) => document.getElementById(id).matches(':popover-open'), id);
    await p.focus(`button[popovertarget="${id}"]:not([popovertargetaction])`); await p.keyboard.press('Enter'); ok(await vis(), `${id} 用 Enter 打開`);
    ok((await focus(p)).pop === id, `${id} 打開後焦點在框裡`, JSON.stringify(await focus(p)));
    const r = await p.evaluate((id) => { const r = document.getElementById(id).getBoundingClientRect(); return [r.left >= 0, r.top >= 0, r.right <= innerWidth, r.bottom <= innerHeight]; }, id); ok(r.every(Boolean), `${id} 完整在畫面內`, r.join());
    if (id === 'transfer-dialog') { await p.click('[data-copy="bank-no"]'); ok(await p.evaluate(() => navigator.clipboard.readText()) === (await p.textContent('#bank-no')), '複製到的帳號與畫面一致'); ok(/已複製/.test(await p.textContent('[data-copy="bank-no"]')), '按鈕顯示已複製'); }
    await p.keyboard.press('Escape'); ok(!(await vis()), `${id} Esc 關閉`); const f = await focus(p); ok(f.tag === 'BUTTON' && !f.pop, `${id} 焦點回到原按鈕`, JSON.stringify(f));
    await p.keyboard.press('Enter'); await p.click(`#${id} button[popovertargetaction="hide"]`); ok(!(await vis()), `${id} 關閉按鈕有效`);
    await p.focus(`button[popovertarget="${id}"]:not([popovertargetaction])`); await p.keyboard.press('Enter'); for (let i = 0; i < 9 && (await focus(p)).pop; i++) await p.keyboard.press('Tab'); ok(!(await vis()) && !(await focus(p)).pop && (await focus(p)).tag !== 'BODY', `${id} Tab 離開後自動收起，焦點往下走`, JSON.stringify(await focus(p)));
  }
});

test('行程的分享與日期', VERSIONS, async (v, go, ok) => {
  const p = await go(`${v}/events.html`, { host: 'localhost', clip: true });
  const b = await p.$$('#list button.btn'); ok(b.length === (await shown(p)).length, '每場都有分享按鈕', b.length);
  ok(!(await p.$('a[data-share]')), '能複製時已換成按鈕');
  const names = await p.$$eval('#list button.btn', (l) => l.map((e) => e.textContent.trim())); ok(new Set(names).size === names.length, '每個分享按鈕的名稱都不同', names.slice(0, 2).join('｜'));
  await b[2].focus(); await p.keyboard.press('Enter'); await p.waitForTimeout(30);
  const got = await p.evaluate(() => navigator.clipboard.readText()); ok(/^https:\/\/me\.asdtw\.org\/events\/[\w-]+$/.test(got), '複製到正式網址', got);
  ok(/^已複製/.test((await b[2].textContent()).trim()), '按鈕顯示已複製'); ok((await live(p)) === '已複製這場行程的連結', '報讀器聽得到'); ok((await focus(p)).tag === 'BUTTON', '焦點沒有跑掉');
  await p.waitForTimeout(2600); ok((await b[2].textContent()).trim() === names[2], '過一會兒恢復原本文字', await b[2].textContent());
  ok(await p.$$eval('[data-day]', (l) => { const t = new Date(), t0 = new Date(t.getFullYear(), t.getMonth(), t.getDate()); return l.every((e) => { const [y, m, d] = e.dataset.day.split('-'), k = Math.round((new Date(y, m - 1, d) - t0) / 864e5), s = e.querySelector('[data-rel]').textContent; return k < 0 ? s === '已結束' : k === 0 ? s === '今天' : s === `還有 ${k} 天`; }); }), '相對日期正確');
  const q = await go(`${v}/events.html`); ok((await q.$$('a[data-share]')).length === b.length, '不能複製時維持一般連結');
});

test('放不下的表格與程式碼', VERSIONS, async (v, go, ok) => {
  let seen = 0;
  for (const w of [1366, 390]) for (const a of ['articles/subtitle-proofreader-guide', 'articles/npp-member-rights-guide', 'articles/build-discord-server-with-ouo-bot', 'about']) {
    const p = await go(`${v}/${a}.html`, { w, h: 800 }); await p.waitForTimeout(60);
    const l = await p.$$eval('.scroll, .text pre', (l) => l.map((b, i) => { b.dataset.i = i; return { i, over: b.scrollWidth > b.clientWidth + 1, tab: b.getAttribute('tabindex'), role: b.getAttribute('role'), label: b.getAttribute('aria-label') }; }));
    for (const x of l) { ok(x.over === (x.tab === '0' && x.role === 'group' && /可左右捲動$/.test(x.label || '')), `${a}@${w} 第 ${x.i + 1} 個框`, JSON.stringify(x));
      if (x.over && seen++ < 4) { await p.focus(`[data-i="${x.i}"]`); await p.keyboard.press('ArrowRight'); await p.waitForTimeout(200); ok(await p.$eval(`[data-i="${x.i}"]`, (b) => b.scrollLeft > 0), `${a}@${w} 方向鍵能捲動`); } }
  }
  ok(seen > 0, '窄螢幕至少有一個需要捲動的框', seen);
});

test('標題方向與內文字體', ['gazette'], async (v, go, ok) => {
  const css = (p, s, k) => p.$eval(s, (e, k) => getComputedStyle(e)[k], k);
  let p = await go(`${v}/about.html`); ok(/^vertical/.test(await css(p, 'h1', 'writingMode')), '預設直排', await css(p, 'h1', 'writingMode')); p = await go(`${v}/articles/npp-member-rights-guide.html`); const f = await css(p, '.text > p:not([class])', 'fontFamily');
  p = await go(`${v}/about.html`, { prefs: { dir: 'h' } }); ok(await p.$$eval('body *', (l) => l.every((e) => !e.checkVisibility() || getComputedStyle(e).writingMode === 'horizontal-tb')), '選橫排後整頁沒有直排');
  const faces = await p.$$eval('details [data-pref="face"] input', (l) => l.map((i) => i.value).filter((x) => x !== 'auto')); p = await go(`${v}/articles/npp-member-rights-guide.html`, { prefs: { face: faces[0] } }); ok((await css(p, '.text > p:not([class])', 'fontFamily')) !== f, '內文字體真的有換', f);
  p = await go(`${v}/about.html`, { w: 390, h: 800 }); ok(await p.$$eval('body *', (l) => l.every((e) => !e.checkVisibility() || getComputedStyle(e).writingMode === 'horizontal-tb')), '手機一律橫排');
});

(async () => {
  const b = await chromium.launch({ channel: 'chrome' });
  await pool(T, +process.env.TABS || 4, async ([v, name, fn]) => {
    const opened = [], ok = (c, what, got = '') => { n++; if (!c) bad.push(`${v}｜${name}｜${what}${got !== '' ? '（' + got + '）' : ''}`); };
    const go = async (u, o = {}) => { const x = await open(b, u, { w: 1366, h: 800, ...o }); if (o.clip) await x.p.context().grantPermissions(['clipboard-read', 'clipboard-write'], { origin: 'http://' + (o.host || 'lab.test') }); opened.push(x); x.p.setDefaultTimeout(6000); return x.p; };
    try { await fn(v, go, ok); } catch (e) { bad.push(`${v}｜${name}｜測試中斷：${e.message.split('\n')[0]}`); }
    for (const x of opened) { x.bad.forEach((m) => bad.push(`${v}｜${name}｜${m}`)); await x.close(); }
  });
  await b.close();
  console.log(`互動行為：${T.length} 組、${n} 項檢查，未通過 ${bad.length} 項`); bad.forEach((x) => console.log('- ' + x)); process.exitCode = bad.length ? 1 : 0;
})();
