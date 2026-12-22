/* 共用的行為（沒有任何長相）：偏好設定、篩選與搜尋、複製文字。
   都以 data-* 掛上；沒有 JavaScript 時，這些控制項維持 hidden，內容全部照常顯示。 */
(function () {
  'use strict';
  var root = document.documentElement;
  var KEY = 'lab-' + document.currentScript.src.split('/').slice(-3)[0];
  var live = function (t) { var el = document.querySelector('[data-live]'); if (el) { el.textContent = ''; setTimeout(function () { el.textContent = t; }, 60); } };
  window.Lab = { live: live, key: KEY };

  // ---- 偏好：<fieldset data-pref="theme"> 裡的單選鈕；值為 auto 代表不設定 ----
  var load = function () { try { return JSON.parse(localStorage.getItem(KEY) || '{}'); } catch (e) { return {}; } };
  document.querySelectorAll('[data-pref]').forEach(function (box) {
    var name = box.dataset.pref, now = load()[name] || 'auto';
    box.querySelectorAll('input').forEach(function (i) {
      i.checked = i.value === now;
      i.addEventListener('change', function () {
        var s = load();
        if (i.value === 'auto') { delete s[name]; root.removeAttribute('data-' + name); } else { s[name] = i.value; root.setAttribute('data-' + name, i.value); }
        try { localStorage.setItem(KEY, JSON.stringify(s)); } catch (e) { /* 無痕模式等情況：只在這一頁生效 */ }
        document.dispatchEvent(new CustomEvent('lab:pref', { detail: { name: name, value: i.value } }));
      });
    });
  });
  document.querySelectorAll('[data-js]').forEach(function (el) { el.hidden = false; });

  // ---- 收合選單：點外面或按 Esc 關閉 ----
  document.querySelectorAll('details[data-menu]').forEach(function (d) {
    document.addEventListener('click', function (e) { if (d.open && !d.contains(e.target)) d.open = false; });
    d.addEventListener('keydown', function (e) { if (e.key === 'Escape' && d.open) { d.open = false; d.querySelector('summary').focus(); } });
    d.addEventListener('focusout', function (e) { if (d.open && e.relatedTarget && !d.contains(e.relatedTarget)) d.open = false; });
  });

  // ---- 說明框：焦點離開就收起，不留在畫面上擋住後面的內容 ----
  document.querySelectorAll('[popover]').forEach(function (d) {
    d.addEventListener('focusout', function (e) { if (e.relatedTarget && !d.contains(e.relatedTarget) && d.matches(':popover-open')) d.hidePopover(); });
  });

  // ---- 篩選：<form data-filter="清單id" data-unit="篇">，項目帶 data-cat 與 data-text ----
  document.querySelectorAll('form[data-filter]').forEach(function (form) {
    var list = document.getElementById(form.dataset.filter), unit = form.dataset.unit;
    var items = [].slice.call(list.querySelectorAll('[data-cat]'));
    var out = form.querySelector('[data-count]'), none = document.querySelector('[data-none]');
    var q = form.elements.q, tag = form.elements.tag;
    var apply = function (say) {
      var c = form.elements.category ? form.elements.category.value : '', g = tag ? tag.value : '', words = (q ? q.value : '').trim().toLowerCase().split(/\s+/).filter(Boolean), n = 0;
      items.forEach(function (it) {
        var ok = (!c || it.dataset.cat === c) && (!g || it.dataset.tags.split('|').indexOf(g) >= 0) && words.every(function (w) { return it.dataset.text.indexOf(w) >= 0; });
        it.hidden = !ok; if (ok) n++;
      });
      list.querySelectorAll('[data-group]').forEach(function (g) { g.hidden = !g.querySelector('[data-cat]:not([hidden])'); });
      var t = '共 ' + n + ' ' + unit;
      if (out) out.textContent = t;
      if (none) none.hidden = n > 0;
      if (say) live((c ? c + '，' : '') + (g ? '標籤「' + g + '」，' : '') + (n ? t : '沒有符合的項目'));
      var u = new URLSearchParams(location.search);
      c ? u.set('category', c) : u.delete('category');
      g ? u.set('tag', g) : u.delete('tag');
      words.length ? u.set('q', q.value.trim()) : u.delete('q');
      if (say) try { history.replaceState(null, '', location.pathname + (String(u) ? '?' + u : '') + location.hash); } catch (e) { /* file:// 不支援 */ }
      document.dispatchEvent(new CustomEvent('lab:filter', { detail: { form: form, n: n } }));
    };
    var u = new URLSearchParams(location.search), c0 = u.get('category');
    form.querySelectorAll('input[name=category]').forEach(function (r) { if (r.value === c0) r.checked = true; r.addEventListener('change', function () { apply(true); }); });
    if (q) { q.value = u.get('q') || ''; var timer; q.addEventListener('input', function () { clearTimeout(timer); timer = setTimeout(function () { apply(true); }, 250); }); }
    if (tag) { tag.value = u.get('tag') || ''; if (tag.selectedIndex < 0) tag.value = ''; tag.addEventListener('change', function () { apply(true); }); }
    form.addEventListener('submit', function (e) { e.preventDefault(); apply(true); });
    form.hidden = false;
    apply(false);
  });

  // ---- 複製文字：<button data-copy="元素id"> ----
  document.querySelectorAll('[data-copy]').forEach(function (b) {
    var t = b.firstChild, label = t.data;   // 只換看得到的字，後面給報讀器的補充不動
    b.hidden = false;
    b.addEventListener('click', function () {
      var el = document.getElementById(b.dataset.copy), text = el.textContent;
      var done = function () { t.data = '已複製'; live('已複製到剪貼簿'); setTimeout(function () { t.data = label; }, 2500); };
      var fail = function () { var r = document.createRange(); r.selectNodeContents(el); var s = getSelection(); s.removeAllRanges(); s.addRange(r); live('無法自動複製，已選取文字，請自行複製'); };
      navigator.clipboard && window.isSecureContext ? navigator.clipboard.writeText(text).then(done, fail) : fail();
    });
  });

  // ---- 分享連結：<a data-share="網址">，能複製時換成按鈕；不能就維持一般連結 ----
  if (navigator.clipboard && window.isSecureContext) document.querySelectorAll('a[data-share]').forEach(function (a) {
    var b = document.createElement('button');
    b.type = 'button'; b.className = a.className; b.innerHTML = a.innerHTML;
    var t = b.firstChild, label = t.data;
    b.addEventListener('click', function () {
      navigator.clipboard.writeText(a.dataset.share).then(function () {
        t.data = '已複製'; live('已複製這場行程的連結'); setTimeout(function () { t.data = label; }, 2500);
      }, function () { location.href = a.href; });
    });
    a.replaceWith(b);
  });

  // ---- 放不下、要左右捲的表格與程式碼：這時才讓鍵盤停得進去，並報出名稱 ----
  var boxes = document.querySelectorAll('.scroll, .text pre');
  var fit = function () {
    boxes.forEach(function (b) {
      var cap = b.querySelector('caption');
      if (b.scrollWidth > b.clientWidth + 1) {
        b.tabIndex = 0; b.setAttribute('role', 'group'); b.setAttribute('aria-label', (cap ? cap.textContent.trim() : '程式碼') + '，可左右捲動');
      } else ['tabindex', 'role', 'aria-label'].forEach(function (k) { b.removeAttribute(k); });
    });
  };
  if (boxes.length) {
    fit();
    if (document.fonts) document.fonts.ready.then(fit);
    if ('ResizeObserver' in window) { var ro = new ResizeObserver(fit); boxes.forEach(function (b) { ro.observe(b); }); }
  }
})();
/* 公報：行程的相對日期、段落目錄的目前位置 */
(function () {
  'use strict';
  var t = new Date(), today = new Date(t.getFullYear(), t.getMonth(), t.getDate());
  document.querySelectorAll('[data-day]').forEach(function (li) {
    var p = li.dataset.day.split('-'), d = Math.round((new Date(p[0], p[1] - 1, p[2]) - today) / 864e5), el = li.querySelector('[data-rel]');
    el.textContent = d < 0 ? '已結束' : d === 0 ? '今天' : '還有 ' + d + ' 天';
    el.hidden = false;
  });
  var toc = document.querySelector('.toc');
  if (toc) {
    var links = {};
    toc.querySelectorAll('a').forEach(function (l) { links[decodeURIComponent(l.hash.slice(1))] = l; });
    var heads = Object.keys(links).map(function (id) { return document.getElementById(id); }).filter(Boolean), tick;
    var upd = function () {
      var cur = null;
      heads.forEach(function (h) { if (h.getBoundingClientRect().top < innerHeight * .35) cur = h.id; });
      Object.keys(links).forEach(function (id) { id === cur ? links[id].setAttribute('aria-current', 'location') : links[id].removeAttribute('aria-current'); });
    };
    addEventListener('scroll', function () { if (!tick) tick = requestAnimationFrame(function () { tick = null; upd(); }); }, { passive: true });
    upd();
  }
})();
