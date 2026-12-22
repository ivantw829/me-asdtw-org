/* 在頁面裡執行的檢查，layout.cjs（Chrome）與 webkit.cjs（Safari 引擎）共用 */
/* 橫向溢出，以及有文字卻被 overflow 裁掉的元素 */
const spill = () => {
  const d = document.documentElement, W = d.clientWidth, o = [];
  if (d.scrollWidth > W + 1) {
    const w = [...document.querySelectorAll('body *')].filter((e) => e.getBoundingClientRect().right > W + 1 && getComputedStyle(e).position !== 'fixed').slice(0, 3).map((e) => e.tagName.toLowerCase() + '.' + (e.className.baseVal ?? e.className));
    o.push(`橫向溢出 ${d.scrollWidth}＞${W}（${w.join('、')}）`);
  }
  /* 逐個文字節點往上找會裁切的祖先（略過只給報讀器的文字、可捲動的框、刻意收起的東西） */
  const cut = new Set(), w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT), r = document.createRange();
  while (w.nextNode()) {
    const t = w.currentNode, e = t.parentElement;
    if (!t.data.trim() || e.closest('.sr,script,style,option,svg,[aria-hidden=true]') || !e.checkVisibility({ visibilityProperty: true })) continue;
    r.selectNodeContents(t);
    const q = [...r.getClientRects()].filter((q) => q.width > 2 && q.height > 2); if (!q.length) continue;
    for (let a = e; a && a !== document.body; a = a.parentElement) {
      const c = getComputedStyle(a); if (/auto|scroll/.test(c.overflowX + c.overflowY) || c.clipPath !== 'none') break;
      const x = /hidden|clip/.test(c.overflowX), y = /hidden|clip/.test(c.overflowY); if (!x && !y) continue;
      const b = a.getBoundingClientRect();
      if (q.some((q) => (x && (q.right > b.right + 3 || q.left < b.left - 3)) || (y && (q.bottom - q.height * .2 > b.bottom + 1 || q.top + q.height * .2 < b.top - 1)))) cut.add(`文字被裁切：${a.tagName.toLowerCase()}.${String(a.className).split(' ')[0]} 裡的「${t.data.trim().slice(0, 14)}」`);
    }
  }
  o.push(...cut);
  return o;
};

/* 點擊範圍：句子裡的連結不受限；其餘至少 24px（AA），未滿 44px 另列 */
const targets = () => {
  const o = [];
  for (let e of document.querySelectorAll('a[href],button,summary,input:not([type=hidden]),select,textarea')) {
    if (e.matches('input[type=radio],input[type=checkbox]')) e = e.closest('label') || e;
    if (!e.checkVisibility({ visibilityProperty: true }) || e.closest('.skip')) continue;
    const r = e.getBoundingClientRect(); if (r.width < 2 || r.right < 0) continue;
    const c = getComputedStyle(e), pt = e.parentElement;
    const inText = c.display === 'inline' && [...pt.childNodes].some((n) => n !== e && n.textContent.trim().length > 0 && !(n.nodeType === 1 && n.matches('a,.sr')));
    if (inText || c.display === 'inline' && pt.closest('p,li,td,dd,figcaption') && pt.closest('p,li,td,dd,figcaption').textContent.trim().length > e.textContent.trim().length + 1) continue;
    const w = Math.round(r.width), h = Math.round(r.height);
    if (Math.min(w, h) < 44) o.push([Math.min(w, h) < 24 ? '小於 24' : '小於 44', `${e.tagName.toLowerCase()}.${String(e.className).split(' ')[0]}（在 ${pt.tagName.toLowerCase()}.${String(pt.className).split(' ')[0]}）`, `${w}×${h} ${e.textContent.trim().slice(0, 14)}`]);
  }
  return o;
};

module.exports = { spill, targets };
