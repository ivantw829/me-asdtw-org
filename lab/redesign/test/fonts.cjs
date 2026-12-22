/* 有沒有字掉回系統字型：問 Chrome 每一段文字實際用了哪些字型（子集漏字時，畫面會混進別的字型） */
const { chromium, ALL, open, pool } = require('./browser.cjs');
const only = process.argv[2];
(async () => {
  const t0 = Date.now(), b = await chromium.launch({ channel: 'chrome' }), miss = new Map(); let n = 0, glyphs = 0;
  const jobs = ALL.filter((u) => (!only || u.startsWith(only))).flatMap((u) => [{ u, o: {} }, { u, o: { prefs: { face: 'sans', dir: 'h' } } }]);
  await pool(jobs, +process.env.TABS || 6, async ({ u, o }) => {
    const { p, close } = await open(b, u, o), c = await p.context().newCDPSession(p);
    await p.evaluate(() => { document.querySelectorAll('dialog').forEach((d) => d.setAttribute('open', '')); document.querySelectorAll('details').forEach((d) => { d.open = true; }); return document.fonts.ready.then(() => 1); });
    await p.addStyleTag({ content: 'code,pre,kbd,samp{display:none!important}' });   // 程式碼本來就用等寬的系統字型
    await c.send('DOM.enable'); await c.send('CSS.enable');
    const { root } = await c.send('DOM.getDocument', { depth: 0 });
    const ids = (await c.send('DOM.querySelectorAll', { nodeId: root.nodeId, selector: 'body *:not(script):not(style):not(option):not(svg):not(svg *):not(code):not(pre)' })).nodeIds;
    for (const id of ids) {
      const { fonts } = await c.send('CSS.getPlatformFontsForNode', { nodeId: id });
      for (const f of fonts) { glyphs += f.glyphCount; if (!f.isCustomFont && !/Emoji/.test(f.familyName)) { const { outerHTML } = await c.send('DOM.getOuterHTML', { nodeId: id }); const k = `${u.split('/')[0]}｜${f.familyName}｜${outerHTML.replace(/<[^>]+>/g, '').trim().slice(0, 40)}`; if (!miss.has(k)) miss.set(k, u); } }
    }
    n++; await close();
  });
  await b.close();
  console.log(`字型：${n} 頁、${glyphs} 個字，${((Date.now() - t0) / 1000).toFixed(0)} 秒\n${miss.size ? `掉回系統字型 ${miss.size} 段\n${[...miss].slice(0, 30).map(([k, u]) => `- ${k}（${u}）`).join('\n')}` : '沒有字掉回系統字型'}`);
  process.exitCode = miss.size ? 1 : 0;
})();
