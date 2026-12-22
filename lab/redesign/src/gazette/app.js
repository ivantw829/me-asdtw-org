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
