/* ==========================================================
   賴奕帆 個人網站 — 共用腳本
   功能：深色模式、文章篩選與搜尋、專案與倡議篩選、時間軸篩選、簡介複製、giscus 留言、成年確認
   頁首、次導覽、頁尾與各清單預設內容皆由 authoring/build-static.py 靜態寫入 HTML，無 JS 亦可完整瀏覽。
   ========================================================== */
const SITE = {
  email: "ouob@duck.com",
  // giscus 留言（已設定：Discussions 分類「文章留言」，Announcements 類型）；repo 留空則不顯示留言區
  giscus: { repo: "ivantw829/me-asdtw-org", repoId: "R_kgDOVqKA5Q", category: "文章留言", categoryId: "DIC_kwDOVqKA5c4DK4di" },
  // 成年確認（只對標記 data-age-gate 的成人文章啟用）。days：記住聲明的天數；0 = 每個瀏覽工作階段都重新詢問（較保守）
  ageGate: { days: 0 },
};

(function () {
  const script = document.currentScript;
  const BASE = new URL("../../", script.src).href;
  const here = location.pathname;
  // 多語：中文在根目錄、英文 en/、日文 ja/；介面字串來自 data/i18n.json（authoring/build-static.py 讀同一份）
  const ZH = "zh-Hant-TW";
  const htmlLang = document.documentElement.getAttribute("lang");
  const LANG = htmlLang === "en" || htmlLang === "ja" ? htmlLang : ZH;
  const FOREIGN = LANG !== ZH;
  const LBASE = BASE + (FOREIGN ? LANG + "/" : "");
  // 站內網址不帶 .html（規則同 authoring/siteurl.py）
  const clean = (u) => u.replace(/^([^?#]*\/)?index\.html(?=[?#]|$)/, (m, dir) => dir || "./").replace(/^([^?#]*)\.html(?=[?#]|$)/, "$1");
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  /* ---------- 深色模式 ---------- */
  const root = document.documentElement;
  const getStored = () => { try { return localStorage.getItem("theme"); } catch (e) { return null; } };
  const setStored = (v) => { try { localStorage.setItem("theme", v); } catch (e) {} };
  const stored = getStored();
  if (stored) root.setAttribute("data-theme", stored);
  const isDark = () => root.getAttribute("data-theme") === "dark" ||
    (!root.getAttribute("data-theme") && matchMedia("(prefers-color-scheme: dark)").matches);

  // 手動指定深淺色時，瀏覽器介面色（theme-color）跟著頁面背景，不再只看系統設定
  const paintThemeColor = () => {
    if (!root.getAttribute("data-theme")) return;
    const bg = getComputedStyle(root).getPropertyValue("--bg").trim();
    if (bg) document.querySelectorAll('meta[name="theme-color"]').forEach((m) => m.setAttribute("content", bg));
  };
  paintThemeColor();

  const btn = document.querySelector("[data-site-header] .theme-toggle");
  if (btn) {
    const paint = () => btn.setAttribute("aria-pressed", String(isDark()));
    paint();
    btn.addEventListener("click", () => {
      const next = isDark() ? "light" : "dark";
      root.setAttribute("data-theme", next); setStored(next); paint(); paintThemeColor();
      const g = document.querySelector("iframe.giscus-frame");
      if (g) g.contentWindow.postMessage({ giscus: { setConfig: { theme: next === "dark" ? "dark" : "light" } } }, "https://giscus.app");
    });
  }

  /* 語言選單：Esc 或點選單外即收合（無 JS 時 <details> 照樣可開合） */
  const langMenu = document.querySelector("[data-site-header] .lang-menu");
  if (langMenu) {
    langMenu.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && langMenu.open) { langMenu.open = false; langMenu.querySelector("summary").focus(); }
    });
    document.addEventListener("click", (e) => { if (langMenu.open && !langMenu.contains(e.target)) langMenu.open = false; });
    langMenu.addEventListener("focusout", (e) => { if (langMenu.open && e.relatedTarget && !langMenu.contains(e.relatedTarget)) langMenu.open = false; });
  }

  /* ---------- 切換語言：保留篩選、展開狀態與閱讀位置 ----------
     篩選狀態都寫在網址查詢字串（文章 ?category/?tag/?q、作品／倡議／時間軸 ?category、行程 ?status/?date/?month/?past），
     語言連結的 href 隨時跟著目前的查詢字串（syncLangLinks），所以新分頁開啟、複製連結與預先渲染也都帶得到。
     閱讀位置：三語頁面結構大致相同，記下畫面頂端是 main 裡第幾個區塊與區塊內偏移，到新語言頁以區塊類型序列對齊（alignIndex）後對回同一個區塊；
     對不上時改用帶 id 的元素（例如行程卡片 event-<slug>），再不行才用捲動比例。
     行程頁等清單由 JS 畫完後版面會變，所以前幾秒持續對準，讀者一滾輪、觸控、按鍵或點擊就停手
     （不能用 scrollY 判斷讀者是否捲動：內容變動時瀏覽器的捲動錨定也會改 scrollY）。預先渲染的頁面等真正顯示時才還原。 */
  const LANG_KEY = "langScroll";
  const LANG_TTL = 15000; // 紀錄只在點擊後這段時間內有效，避免換頁失敗時殘留的紀錄日後誤用
  const pageKey = (u) => new URL(u, location.href).pathname.replace(/\.html$/, "").replace(/\/index$/, "/");
  const blocks = () => Array.from(document.querySelectorAll("main h1, main h2, main h3, main h4, main p, main li, main figure, main pre, main table, main .card, main .panel-card"));
  const visible = (el) => { const r = el.getBoundingClientRect(); return r.height > 0 ? r : null; };
  // 區塊的類型序列（h2、p、li、卡片…），用來在兩個語言之間對齊區塊
  const sigOf = (list) => list.map((el) => el.tagName.toLowerCase() + (el.classList.contains("card") || el.classList.contains("panel-card") ? "." : ""));
  // 以最長共同子序列對齊 a、b 兩個序列，回傳 a[k] 在 b 的位置（沒對上回傳 -1）。
  // 某一語言多一段或少一段（例如外語首頁多一段「文章多為中文」的提示）時，其餘區塊仍能精確對應。
  const alignIndex = (a, b, k) => {
    const n = a.length, m = b.length;
    if (k < 0 || k >= n) return -1;
    if (n === m && a.every((x, i) => x === b[i])) return k;
    if (n * m > 400000) return -1;
    const dp = [];
    for (let i = 0; i <= n; i++) dp.push(new Uint16Array(m + 1));
    for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) dp[i][j] = a[i] === b[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1]);
    let i = 0, j = 0;
    while (i < n && j < m) {
      if (a[i] === b[j]) { if (i === k) return j; i++; j++; }
      else if (dp[i + 1][j] >= dp[i][j + 1]) { if (i === k) return -1; i++; }
      else j++;
    }
    return -1;
  };
  const langLinks = [...document.querySelectorAll("[data-site-header] .lang-switch a")];
  const syncLangLinks = () => langLinks.forEach((a) => {
    a.setAttribute("href", a.getAttribute("href").split(/[?#]/)[0] + location.search);
  });
  syncLangLinks();
  langLinks.filter((a) => !a.hasAttribute("aria-current")).forEach((a) => {
    a.addEventListener("click", (e) => {
      syncLangLinks();
      // 修飾鍵或中鍵是開新分頁／視窗：新分頁拿不到這裡的 sessionStorage，也不要在本分頁留下紀錄
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      const opens = [];
      document.querySelectorAll("main details").forEach((d, i) => { if (d.open) opens.push(i); });
      // 對位的基準：優先取「開頭在畫面內、最靠上」的區塊；被畫面頂端切掉一半的區塊在另一語言長度不同，拿它對位會整段偏移。
      // 只有一個長區塊佔滿整個畫面時，才退回用被切到的那個。
      const pick = (els) => {
        let cut = -1, cutTop = 0;
        for (let i = 0; i < els.length; i++) {
          const r = visible(els[i]);
          if (!r || r.bottom <= 0) continue;
          if (r.top >= 0) return r.top < innerHeight ? [i, r.top] : (cut >= 0 ? [cut, cutTop] : [i, r.top]);
          if (cut < 0) { cut = i; cutTop = r.top; }
        }
        return [cut, cutTop];
      };
      const list = blocks();
      const [index, offset] = pick(list);
      const ids = [...document.querySelectorAll("main [id]")];
      const [ai, anchorOffset] = pick(ids);
      const anchor = ai >= 0 ? ids[ai].id : "";
      const max = document.documentElement.scrollHeight - innerHeight;
      try {
        sessionStorage.setItem(LANG_KEY, JSON.stringify({
          to: pageKey(a.href), t: Date.now(), kbd: e.detail === 0,
          y: scrollY, ratio: max > 0 ? scrollY / max : 0, index, offset, sig: sigOf(list), anchor, anchorOffset, opens,
        }));
      } catch (err) {}
      // 先收起選單：換頁轉場擷取的舊頁畫面才不會留著展開的選單
      if (langMenu) langMenu.open = false;
    });
  });
  const restoreLangScroll = () => {
    let saved;
    try { saved = JSON.parse(sessionStorage.getItem(LANG_KEY)); sessionStorage.removeItem(LANG_KEY); } catch (e) { return; }
    if (!saved || saved.to !== pageKey(location.href) || !(Date.now() - saved.t < LANG_TTL)) return;
    // 用鍵盤切換的讀者：焦點放回新頁的語言選單，Tab 不會從頁首重新開始找
    if (saved.kbd) {
      const sum = document.querySelector("[data-site-header] .lang-menu summary");
      if (sum) {
        sum.classList.add("is-kbd-focus");
        sum.addEventListener("blur", () => sum.classList.remove("is-kbd-focus"), { once: true });
        sum.focus({ preventScroll: true });
      }
    }
    if (location.hash || !saved.y) return;
    let memoKey = "", memoIdx = -1;
    const target = () => {
      const list = blocks();
      const sig = sigOf(list);
      const key = sig.join(",");
      if (key !== memoKey) { memoKey = key; memoIdx = alignIndex(saved.sig || [], sig, saved.index); }
      const el = memoIdx >= 0 && list[memoIdx];
      const r = el && visible(el);
      if (r) return r.top + scrollY - saved.offset;
      const a = saved.anchor && document.getElementById(saved.anchor);
      const ar = a && visible(a);
      if (ar) return ar.top + scrollY - saved.anchorOffset;
      return saved.ratio * (document.documentElement.scrollHeight - innerHeight);
    };
    const root = document.documentElement;
    const prevAnchor = root.style.overflowAnchor;
    root.style.overflowAnchor = "none"; // 還原期間由這裡負責定位，不讓瀏覽器的捲動錨定插手
    let done = false, queued = false;
    const opened = new Set();
    const apply = () => {
      queued = false;
      if (done) return;
      const ds = document.querySelectorAll("main details");
      (saved.opens || []).forEach((i) => { if (ds[i] && !opened.has(i)) { ds[i].open = true; opened.add(i); } });
      window.scrollTo({ top: Math.max(0, target()), behavior: "instant" });
    };
    const schedule = () => { if (!done && !queued) { queued = true; requestAnimationFrame(apply); } };
    const userEvents = ["wheel", "touchstart", "keydown", "pointerdown"];
    let ro, mo, timer;
    const stop = () => {
      if (done) return;
      done = true;
      userEvents.forEach((n) => removeEventListener(n, stop, true));
      if (ro) ro.disconnect();
      if (mo) mo.disconnect();
      clearTimeout(timer);
      root.style.overflowAnchor = prevAnchor;
    };
    apply();
    // 第一次繪製前（pagereveal）再對一次，減少先出現在頂端再跳下去的閃動
    addEventListener("pagereveal", apply, { once: true });
    userEvents.forEach((n) => addEventListener(n, stop, { capture: true, passive: true }));
    if ("ResizeObserver" in window) { ro = new ResizeObserver(schedule); ro.observe(document.body); }
    const main = document.querySelector("main");
    if (main) { mo = new MutationObserver(schedule); mo.observe(main, { childList: true, subtree: true, attributes: true, attributeFilter: ["hidden"] }); }
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(schedule);
    addEventListener("load", schedule, { once: true });
    timer = setTimeout(() => { apply(); stop(); }, 3000);
  };
  if (document.prerendering) document.addEventListener("prerenderingchange", restoreLangScroll, { once: true });
  else restoreLangScroll();

  /* 預先載入：滑鼠停在站內連結上時先把下一頁準備好（Chrome／Edge 支援，其他瀏覽器略過）。
     由 JS 插入而不寫在 HTML，文章頁的 <script> 數量維持不變（check.py 會數）。 */
  if (HTMLScriptElement.supports && HTMLScriptElement.supports("speculationrules")) {
    const rules = document.createElement("script");
    rules.type = "speculationrules";
    rules.textContent = JSON.stringify({
      prerender: [{
        where: { and: [
          { href_matches: "/*" },
          { not: { href_matches: ["/*.xml", "/*.ics", "/*.txt"] } },
          { not: { selector_matches: '[href^="#"], [target="_blank"], [download], .card:has(.tag-adult) a' } },
        ] },
        eagerness: "moderate",
      }],
    });
    document.head.appendChild(rules);
  }

  document.querySelectorAll("[data-site-footer] [data-year]").forEach((el) => { el.textContent = new Date().getFullYear(); });

  /* ---------- 無障礙輔助（常駐 live region 與橫向捲動鍵盤支援） ---------- */
  let status;
  if (document.querySelector("[data-article-list], [data-timeline], [data-project-list], [data-advocacy-list], [data-events-list], [data-event-share], [data-copy-target], .article[data-slug]")) {
    status = document.createElement("p");
    status.className = "sr-only";
    status.setAttribute("role", "status");
    status.setAttribute("aria-live", "polite");
    document.body.appendChild(status);
  }
  const announce = (msg) => { if (status) status.textContent = msg; };

  if ("ResizeObserver" in window) {
    const watch = (box, label) => {
      const ro = new ResizeObserver(() => {
        const on = box.scrollWidth > box.clientWidth + 1;
        [["tabindex", "0"], ["role", "region"], ["aria-label", label]].forEach(([k, v]) => (on ? box.setAttribute(k, v) : box.removeAttribute(k)));
      });
      ro.observe(box);
      if (box.firstElementChild) ro.observe(box.firstElementChild);
    };
    document.querySelectorAll(".prose table").forEach((t, i) => {
      const box = document.createElement("div");
      box.className = "table-wrap";
      t.before(box);
      box.appendChild(t);
      watch(box, t.caption ? `表格：${t.caption.textContent.trim()}` : `表格 ${i + 1}`);
    });
    document.querySelectorAll(".prose pre").forEach((el, i) => watch(el, `程式碼 ${i + 1}`));
  }

  /* ---------- 文章頁：長文目錄（h2 達 3 個才產生）。只在寬螢幕顯示於左欄（style.css 的 .toc）；
     成人文章未確認年齡前不產生，避免標題外露；內文已自帶目錄連結的文章不重複放 ---------- */
  const tocArt = document.querySelector(".article[data-slug]:not([data-age-gate])");
  const tocHeads = tocArt ? [...tocArt.querySelectorAll(".prose > h2")] : [];
  if (tocHeads.length >= 3 && tocArt.querySelectorAll('.prose a[href^="#"]').length < 3) {
    const nav = document.createElement("nav");
    nav.className = "toc";
    nav.setAttribute("aria-labelledby", "toc-title");
    nav.innerHTML = `<p class="toc-title" id="toc-title">這篇的段落</p><ol>${tocHeads.map((h, i) => {
      if (!h.id) h.id = `section-${i + 1}`;
      return `<li><a href="#${esc(h.id)}">${esc(h.textContent.trim())}</a></li>`;
    }).join("")}</ol>`;
    tocArt.querySelector(".article-head").after(nav);
    const links = [...nav.querySelectorAll("a")];
    let ticking = false;
    const mark = () => {
      ticking = false;
      let cur = -1;
      tocHeads.forEach((h, i) => { if (h.getBoundingClientRect().top < 140) cur = i; });
      links.forEach((a, i) => (i === cur ? a.setAttribute("aria-current", "true") : a.removeAttribute("aria-current")));
    };
    document.addEventListener("scroll", () => { if (!ticking) { ticking = true; requestAnimationFrame(mark); } }, { passive: true });
    mark();
  }

  /* ---------- 文章頁：頂端的「分享」小按鈕，複製文章網址（canonical，不帶查詢字串與錨點）。
     只有能複製時才由 JS 插入，所以停用 JS 的掃描（Freego）不會看到無作用的按鈕；文章只有中文，字串直接寫中文 ---------- */
  const artTags = document.querySelector(".article[data-slug] .article-tags");
  if (artTags) {
    const canon = document.querySelector('link[rel="canonical"]');
    const url = canon ? canon.href : location.origin + location.pathname;
    const icon = '<svg aria-hidden="true" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10 13a5 5 0 0 0 7.54.54l3-3a5 5 0 0 0-7.07-7.07l-1.72 1.71"/><path d="M14 11a5 5 0 0 0-7.54-.54l-3 3a5 5 0 0 0 7.07 7.07l1.71-1.71"/></svg>';
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "share-btn";
    btn.setAttribute("aria-label", "分享：複製文章連結");
    btn.title = "複製文章連結";
    btn.innerHTML = `${icon}<span>分享</span>`;
    const txt = btn.querySelector("span");
    // 舊式複製：剪貼簿 API 不存在或被拒（非 https、權限設定）時使用
    const legacyCopy = () => {
      const ta = document.createElement("textarea");
      ta.value = url;
      ta.setAttribute("readonly", "");
      ta.className = "sr-only";
      document.body.appendChild(ta);
      ta.select();
      let ok = false;
      try { ok = document.execCommand("copy"); } catch (e) { ok = false; }
      ta.remove();
      btn.focus();
      return ok;
    };
    let timer;
    const done = () => {
      txt.textContent = "已複製連結 ✓";
      btn.classList.add("is-copied");
      announce("已複製文章連結");
      clearTimeout(timer);
      timer = setTimeout(() => { txt.textContent = "分享"; btn.classList.remove("is-copied"); }, 2000);
    };
    btn.addEventListener("click", () => {
      (navigator.clipboard ? navigator.clipboard.writeText(url) : Promise.reject()).then(done).catch(() => {
        if (legacyCopy()) return done();
        // 都複製不了時退回系統分享面板（手機）
        if (navigator.share) navigator.share({ title: document.querySelector(".article h1")?.textContent.trim() || document.title, url }).catch(() => {});
      });
    });
    artTags.appendChild(btn);
  }

  /* ---------- 介面字串與多語輔助（結構與 authoring/build-static.py、authoring/i18n.py 相同） ---------- */
  let S = {};
  const t = (k, o = {}) => String(S[k] == null ? k : S[k]).replace(/\{(\w+)\}/g, (m, x) => (x in o ? o[x] : m));
  const label = (v) => (S.labels || {})[v] || v;
  const zhSpan = (v) => `<span lang="${ZH}">${esc(v)}</span>`;
  const tr = (it, f) => {
    if (FOREIGN) {
      const v = ((it.i18n || {})[LANG] || {})[f];
      if (v && v.length) return [v, false];
      return [it[f], Boolean(it[f])];
    }
    return [it[f], false];
  };
  const trH = (it, f) => { const [v, fb] = tr(it, f); return fb ? zhSpan(v) : esc(v || ""); };
  const zhAttr = (b) => (b ? ` hreflang="${ZH}"` : "");
  const zhNote = (b) => (b ? `<span class="lang-note">${esc(t("inChinese"))}</span>` : "");
  const ext = () => ` <span aria-hidden="true">↗</span><span class="sr-only">${esc(t("newWindow"))}</span>`;
  const siteHref = (path) => {
    const p = path.split(/[?#]/)[0];
    const localized = !p.includes("/") && p.endsWith(".html") && p !== "404.html";
    return [clean((localized ? LBASE : BASE) + path), FOREIGN && (p.startsWith("articles/") || p.startsWith("events/"))];
  };
  const dp = (d) => ({ y: d.getFullYear(), m: d.getMonth() + 1, d: d.getDate(), mm: String(d.getMonth() + 1).padStart(2, "0"), dd: String(d.getDate()).padStart(2, "0"), mon: S.months[d.getMonth()], w: S.weekdays[d.getDay()] });
  const parseIso = (iso) => { const [y, m, d] = iso.split("-").map(Number); return new Date(y, m - 1, d); };
  const fmtDate = (iso) => t("dateFull", dp(parseIso(iso)));

  const init = () => {
    const renderError = (el, what, retry) => {
      const dev = location.protocol === "file:";
      el.innerHTML = `<div class="empty empty--error" role="alert"><p>${esc(t("loadFailed", { what: t(what) }))}${t(dev ? "loadFailedFile" : "loadFailedNet")}</p><button type="button" class="btn" data-retry>${esc(t("retry"))}</button></div>`;
      el.querySelector("[data-retry]").addEventListener("click", () => { el.innerHTML = ""; retry(); });
    };

    /* ---------- 清單篩選：卡片由 build-static.py 預渲染，這裡只切換顯示（不重畫、不抓資料） ----------
       每個項目帶 data-category（中文分類值）；文章卡片另有 data-tags（以 | 分隔）與 data-search（畫面上沒有的可搜尋文字）。 */
    // 篩選狀態寫進網址（replaceState，不新增瀏覽紀錄）：可分享、重新整理不遺失，切換語言時也會帶過去
    const setQuery = (pairs) => {
      const p = new URLSearchParams(location.search);
      Object.entries(pairs).forEach(([k, v]) => (v ? p.set(k, v) : p.delete(k)));
      const qs = p.toString();
      try { history.replaceState(history.state, "", location.pathname + (qs ? "?" + qs : "") + location.hash); } catch (e) {}
      syncLangLinks();
    };
    const sortBy = (order) => (x, y) => (order.indexOf(x) + 99) % 99 - (order.indexOf(y) + 99) % 99;
    const categoryFilter = ({ listEl, filterEl, itemSel, order, noMatch, some, none, afterRender }) => {
      const items = [...listEl.querySelectorAll(itemSel)];
      if (!items.length) return;
      let active = "";
      const empty = document.createElement("p");
      empty.className = "empty";
      empty.hidden = true;
      empty.textContent = t(noMatch);
      listEl.appendChild(empty);
      const render = (byUser) => {
        let n = 0;
        items.forEach((el) => { const on = !active || el.dataset.category === active; el.hidden = !on; if (on) n++; });
        if (afterRender) afterRender();
        empty.hidden = n > 0;
        filterEl && filterEl.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.cat === active)));
        if (byUser) announce(n ? t(some, { n }) : t(none));
      };
      if (filterEl) {
        const cats = [...new Set(items.map((el) => el.dataset.category).filter(Boolean))].sort(sortBy(order));
        filterEl.innerHTML = [""].concat(cats).map((c) => `<button type="button" class="tag" data-cat="${esc(c)}">${c ? esc(label(c)) : esc(t("all"))}</button>`).join("");
        filterEl.addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; active = b.dataset.cat; setQuery({ category: active }); render(true); });
        const fromUrl = new URLSearchParams(location.search).get("category");
        if (fromUrl && cats.includes(fromUrl)) active = fromUrl;
      }
      render();
    };

    // 文章列表頁：分類篩選＋副標籤＋即時關鍵字搜尋
    const listEl = document.querySelector("[data-article-list]");
    if (listEl) {
      const filterEl = document.querySelector("[data-category-filter]");
      const searchWrap = document.querySelector("[data-article-search-wrap]");
      const searchInput = document.querySelector("#article-search");
      const tagDrawer = document.querySelector("[data-tag-drawer]");
      const items = [...listEl.querySelectorAll("article.card")].map((el) => ({
        el,
        cat: el.dataset.category || "",
        tags: (el.dataset.tags || "").split("|").filter(Boolean),
        hay: `${el.textContent} ${el.dataset.category || ""} ${el.dataset.tags || ""} ${el.dataset.search || ""}`.toLowerCase(),
      }));
      if (searchWrap) searchWrap.hidden = false;
      const qs = new URLSearchParams(location.search);
      let active = qs.get("category") || "";
      let activeTag = qs.get("tag") || "";
      let query = qs.get("q") || "";
      if (searchInput && query) searchInput.value = query;

      const focusAll = () => { const b = filterEl && filterEl.querySelector("button"); if (b) b.focus(); };
      const syncUrl = () => {
        const p = new URLSearchParams();
        if (active) p.set("category", active);
        if (activeTag) p.set("tag", activeTag);
        if (query) p.set("q", query);
        const next = location.pathname + (p.toString() ? "?" + p.toString() : "");
        try { history.replaceState(null, "", next); } catch (e) {}
        syncLangLinks();
      };

      const empty = document.createElement("div");
      empty.className = "empty";
      empty.hidden = true;
      empty.innerHTML = `<p>${esc(t("noMatchArticles"))}</p><button type="button" class="btn" data-clear>${esc(t("clearFilters"))}</button>`;
      if (items.length) listEl.appendChild(empty);

      let searchTimer;
      const render = (byUser) => {
        const q = query.trim().toLowerCase();
        let n = 0;
        items.forEach((it) => {
          const on = (!active || it.cat === active) && (!activeTag || it.tags.includes(activeTag)) && (!q || it.hay.includes(q));
          it.el.hidden = !on;
          if (on) n++;
        });
        empty.hidden = n > 0 || !items.length;
        filterEl && filterEl.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(!b.dataset.tagchip && (b.dataset.cat || "") === active && !activeTag)));
        const old = filterEl && filterEl.querySelector("[data-tagchip]");
        if (old) old.remove();
        if (filterEl && activeTag) filterEl.insertAdjacentHTML("beforeend", `<button type="button" class="tag" data-tagchip="1" aria-pressed="true">${esc(t("tagChip", { t: "" }))}${FOREIGN ? zhSpan(activeTag) : esc(activeTag)} <span aria-hidden="true">✕</span></button>`);
        if (byUser) announce(n ? t("announceArticles", { n }) : t("announceNoArticles"));
      };

      empty.querySelector("[data-clear]").addEventListener("click", () => {
        active = ""; activeTag = ""; query = "";
        if (searchInput) searchInput.value = "";
        syncUrl(); render(true); focusAll();
      });

      if (filterEl) {
        const counts = items.reduce((m, it) => { if (it.cat) m[it.cat] = (m[it.cat] || 0) + 1; return m; }, {});
        const cats = Object.keys(counts).sort(sortBy(["心得分享", "技術教學", "Podcast"]));
        filterEl.innerHTML = [""].concat(cats).map((c) => `<button type="button" class="tag" data-cat="${esc(c)}">${c ? esc(label(c)) : esc(t("all"))} (${c ? counts[c] : items.length})</button>`).join("");
        filterEl.addEventListener("click", (e) => {
          const b = e.target.closest("button");
          if (!b) return;
          const wasTagChip = Boolean(b.dataset.tagchip);
          active = wasTagChip ? "" : (b.dataset.cat || "");
          activeTag = "";
          syncUrl(); render(true);
          if (wasTagChip) focusAll();
        });
      }
      if (searchInput) {
        searchInput.addEventListener("input", () => {
          query = searchInput.value;
          syncUrl();
          clearTimeout(searchTimer);
          searchTimer = setTimeout(() => render(true), 120);
        });
      }
      if (tagDrawer) {
        tagDrawer.addEventListener("click", (e) => {
          const a = e.target.closest("a.tag");
          if (!a) return;
          const u = new URL(a.href, location.href);
          const tg = u.searchParams.get("tag");
          if (!tg) return;
          e.preventDefault();
          active = ""; activeTag = tg;
          tagDrawer.open = false;
          syncUrl(); render(true);
          const chip = filterEl && filterEl.querySelector("[data-tagchip]");
          if (chip) chip.focus();
        });
      }
      render();
    }

    /* ---------- 行程卡片的按鈕（專案、倡議卡片已改為預渲染，只剩行程頁由 JS 重畫） ---------- */
    // links[j].label 的翻譯：i18n.<lang>.links 是與 links 對齊的字串陣列（null 沿用原文）
    const linkLabel = (it, j) => {
      const l = it.links[j];
      if (FOREIGN) {
        const arr = ((it.i18n || {})[LANG] || {}).links || [];
        if (arr[j]) return esc(arr[j]);
        if (/[\u3400-\u9fff]/.test(l.label)) return zhSpan(l.label);
      }
      return esc(l.label);
    };
    const actionBtn = (it, j) => {
      const l = it.links[j];
      const cls = l.primary ? "btn btn-sm btn-primary" : "btn btn-sm";
      if (l.path) {
        const [h, zhOnly] = siteHref(l.path);
        return `<a class="${cls}" href="${esc(h)}"${zhAttr(zhOnly)}>${linkLabel(it, j)}${zhNote(zhOnly)}</a>`;
      }
      return `<a class="${cls}" href="${esc(l.url)}" target="_blank" rel="noopener">${linkLabel(it, j)}${ext()}</a>`;
    };
    const actionsOf = (it) => (it.links || []).map((_, j) => actionBtn(it, j)).join("");

    /* ---------- 專案與作品頁、倡議議題追蹤頁：分類／狀態篩選 ---------- */
    const projEl = document.querySelector("[data-project-list]");
    if (projEl) categoryFilter({ listEl: projEl, filterEl: document.querySelector("[data-project-filter]"), itemSel: "article.panel-card",
      order: ["開源工具", "社群與機器人", "網站建置"], noMatch: "noMatchProjects", some: "announceProjects", none: "announceNoProjects" });

    const advEl = document.querySelector("[data-advocacy-list]");
    if (advEl) categoryFilter({ listEl: advEl, filterEl: document.querySelector("[data-advocacy-filter]"), itemSel: "article.panel-card",
      order: ["附議進行中", "政策研商", "持續倡議"], noMatch: "noMatchAdvocacy", some: "announceAdvocacy", none: "announceNoAdvocacy" });

    /* ---------- 公開行程頁：互動月曆、狀態篩選與單場分享連結 ---------- */
    const evEl = document.querySelector("[data-events-list]");
    if (evEl) {
      const calEl = document.querySelector("[data-events-calendar]");
      const filterEl = document.querySelector("[data-events-filter]");
      const headingEl = document.querySelector("[data-events-heading]");
      const clearDateBtn = document.querySelector("[data-events-clear-date]");
      const pastWrap = document.querySelector("[data-events-past]");
      const pastLabel = document.querySelector("[data-events-past-label]");
      const pastListEl = document.querySelector("[data-events-past-list]");
      const pad2 = (n) => String(n).padStart(2, "0");
      const toIso = (d) => `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
      const todayDate = new Date();
      const todayMid = new Date(todayDate.getFullYear(), todayDate.getMonth(), todayDate.getDate());
      const todayIso = toIso(todayMid);

      const expandDates = (ev) => {
        const out = [];
        const cur = parseIso(ev.date);
        const end = parseIso(ev.endDate || ev.date);
        for (let d = new Date(cur); d <= end; d.setDate(d.getDate() + 1)) out.push(toIso(d));
        return out;
      };

      const dayLabel = (d) => t("dateWeek", { date: t("dateFull", dp(d)), w: dp(d).w });
      // 回傳 HTML（timeNote 沒翻譯時包 lang）；結構同 build-static.py 的 _ev_time_html()
      const fmtEventTime = (ev) => {
        const d = parseIso(ev.date);
        let base = esc(dayLabel(d));
        if (ev.endDate && ev.endDate !== ev.date) {
          const ed = parseIso(ev.endDate);
          base += "–" + esc(t("dateWeek", { date: t(ed.getFullYear() === d.getFullYear() ? "dateMonthDay" : "dateFull", dp(ed)), w: dp(ed).w }));
        }
        const sep = esc(t("timeSep"));
        if (ev.timeNote) return `${base}${sep}${trH(ev, "timeNote")}`;
        if (ev.startTime && ev.endTime) return `${base}${sep}${esc(ev.startTime)}–${esc(ev.endTime)}`;
        if (ev.startTime) return `${base}${sep}${esc(t("timeStart", { t: ev.startTime }))}`;
        return base;
      };

      const relBadge = (ev) => {
        const start = parseIso(ev.date);
        const end = parseIso(ev.endDate || ev.date);
        if (end < todayMid) return `<span class="card-date">${esc(t("evEnded"))}</span>`;
        if (start <= todayMid && todayMid <= end) return `<span class="card-date is-soon">${esc(t("evOngoing"))}</span>`;
        const diff = Math.round((start - todayMid) / 864e5);
        if (diff === 1) return `<span class="card-date is-soon">${esc(t("evTomorrow"))}</span>`;
        if (diff <= 14) return `<span class="card-date is-soon">${esc(t("evInDays", { n: diff }))}</span>`;
        return `<span class="card-date">${esc(t("dateSlash", dp(start)))}</span>`;
      };

      const eventCard = (ev) => {
        const d = parseIso(ev.date);
        const stCls = ev.status === "擺攤駐點" || ev.status === "確定出席" ? "chip chip-hot" : (ev.status === "講者／志工" ? "chip chip-teal" : (ev.status === "非實體活動" || ev.status === "未出席" ? "chip chip-neutral" : "chip"));
        const metaRows = [
          `<div><dt>${esc(t("evTime"))}</dt><dd>${fmtEventTime(ev)}</dd></div>`,
          `<div><dt>${esc(t("evPlace"))}</dt><dd>${trH(ev, "location")}</dd></div>`,
        ];
        if (ev.organizer) metaRows.push(`<div><dt>${esc(t("evOrganizer"))}</dt><dd>${trH(ev, "organizer")}</dd></div>`);
        // 未出席時改顯示說明，不顯示現場交流（同 build-static.py 的 _ev_meetup_html）
        const meetup = ev.status === "未出席"
          ? `<p class="event-meetup event-absent"><strong>${esc(t("evAbsent"))}</strong>${ev.absentNote ? esc(t("srSep")) + trH(ev, "absentNote") : ""}</p>`
          : (ev.meetupNote ? `<p class="event-meetup"><strong>${esc(t("evMeetup"))}</strong>${trH(ev, "meetupNote")}</p>` : "");
        const share = `<a class="btn btn-sm" href="${BASE}events/${esc(ev.slug)}"${zhAttr(FOREIGN)} data-event-share>${esc(t("evShare"))}${zhNote(FOREIGN)}<span class="sr-only">${esc(t("srSep"))}${trH(ev, "title")}</span></a>`;
        const p = dp(d);
        return `<article class="panel-card event-card" id="event-${esc(ev.slug)}" data-event-date="${esc(ev.date)}"><div class="event-date-box" aria-hidden="true"><span class="event-date-month">${esc(t("boxMonth", p))}</span><span class="event-date-day">${pad2(d.getDate())}</span><span class="event-date-week">${esc(t("boxWeek", p))}</span></div><div class="event-body"><div class="card-top"><span class="${stCls}">${esc(label(ev.status))}</span><span class="chip">${esc(label(ev.category))}</span>${relBadge(ev)}</div><h3>${trH(ev, "title")}</h3><dl class="event-meta">${metaRows.join("")}</dl><p>${trH(ev, "summary")}</p>${meetup}<div class="card-actions">${actionsOf(ev)}${share}</div></div></article>`;
      };

      let activeStatus = "";
      let selectedDate = "";
      let viewYear = todayMid.getFullYear();
      let viewMonth = todayMid.getMonth();
      const monthKey = () => `${viewYear}-${pad2(viewMonth + 1)}`;
      const monthTitle = () => t("dateMonthYear", dp(new Date(viewYear, viewMonth, 1)));

      const runEvents = () => fetch(BASE + "data/events.json").then((r) => r.json()).then((list) => {
        const upcomingAll = list.filter((ev) => (ev.endDate || ev.date) >= todayIso)
          .sort((a, b) => (a.date + (a.startTime || "")).localeCompare(b.date + (b.startTime || "")));
        if (upcomingAll.length) {
          const first = parseIso(upcomingAll[0].date);
          viewYear = first.getFullYear();
          viewMonth = first.getMonth();
        }

        const renderCal = (filtered) => {
          if (!calEl) return;
          calEl.hidden = false;
          const byDate = {};
          filtered.forEach((ev) => {
            expandDates(ev).forEach((iso) => {
              if (!byDate[iso]) byDate[iso] = [];
              byDate[iso].push(ev);
            });
          });
          const firstDay = new Date(viewYear, viewMonth, 1).getDay();
          const daysInMonth = new Date(viewYear, viewMonth + 1, 0).getDate();
          const cells = [];
          for (let i = 0; i < firstDay; i++) cells.push('<span class="cal-cell is-pad" aria-hidden="true"></span>');
          for (let day = 1; day <= daysInMonth; day++) {
            const iso = `${viewYear}-${pad2(viewMonth + 1)}-${pad2(day)}`;
            const evs = byDate[iso] || [];
            const isToday = iso === todayIso;
            const isSel = iso === selectedDate;
            if (evs.length) {
              const titles = evs.map((e) => tr(e, "title")[0]).join(t("listSep"));
              const dLabel = t("calDay", { date: t("dateFull", dp(new Date(viewYear, viewMonth, day))), n: evs.length, titles });
              cells.push(`<button type="button" class="cal-cell cal-day has-event${isToday ? " is-today" : ""}${isSel ? " is-selected" : ""}" data-cal-date="${iso}" aria-pressed="${isSel}" aria-label="${esc(dLabel)}" title="${esc(titles)}"><span>${day}</span><span class="cal-dot" aria-hidden="true"></span></button>`);
            } else {
              cells.push(`<span class="cal-cell cal-day${isToday ? " is-today" : ""}"${isToday ? ` aria-label="${esc(t("calToday"))}"` : ""}>${day}</span>`);
            }
          }
          const isCurrentMonth = viewYear === todayMid.getFullYear() && viewMonth === todayMid.getMonth();
          calEl.innerHTML = `<div class="cal-head">
            <button type="button" class="cal-nav" data-cal-dir="-1" aria-label="${esc(t("calPrev"))}">‹</button>
            <p class="cal-title">${esc(monthTitle())}</p>
            <button type="button" class="cal-nav" data-cal-dir="1" aria-label="${esc(t("calNext"))}">›</button>
          </div>
          <div class="cal-weekdays" aria-hidden="true">${S.weekdays.map((w) => `<span>${esc(w)}</span>`).join("")}</div>
          <div class="cal-grid">${cells.join("")}</div>
          <div class="cal-foot">
            <span class="cal-legend"><span class="cal-legend-dot" aria-hidden="true"></span>${esc(t("calLegend"))}</span>
            ${isCurrentMonth ? "" : `<button type="button" class="cal-today-btn" data-cal-today>${esc(t("calBack"))}</button>`}
          </div>`;
        };

        const render = (byUser) => {
          const filtered = activeStatus ? list.filter((ev) => ev.status === activeStatus) : list;
          renderCal(filtered);

          if (selectedDate) {
            const d = parseIso(selectedDate);
            const matched = filtered.filter((ev) => expandDates(ev).includes(selectedDate))
              .sort((a, b) => (a.startTime || "").localeCompare(b.startTime || ""));
            if (headingEl) headingEl.textContent = t("evDayHeading", { date: dayLabel(d) });
            if (clearDateBtn) clearDateBtn.hidden = false;
            evEl.innerHTML = matched.length ? matched.map(eventCard).join("") : `<p class="empty">${esc(t("evDayEmpty"))}</p>`;
            if (pastWrap) pastWrap.hidden = true;
            if (byUser) announce(matched.length ? t("announceDay", { date: t("dateMonthDay", dp(d)), n: matched.length }) : t("announceDayEmpty"));
          } else {
            const upcoming = filtered.filter((ev) => (ev.endDate || ev.date) >= todayIso)
              .sort((a, b) => (a.date + (a.startTime || "")).localeCompare(b.date + (b.startTime || "")));
            const past = filtered.filter((ev) => (ev.endDate || ev.date) < todayIso)
              .sort((a, b) => (b.date + (b.startTime || "")).localeCompare(a.date + (a.startTime || "")));
            if (headingEl) headingEl.textContent = activeStatus ? t("evHeadingStatus", { s: label(activeStatus) }) : t("evHeading");
            if (clearDateBtn) clearDateBtn.hidden = true;
            evEl.innerHTML = upcoming.length
              ? upcoming.map(eventCard).join("")
              : `<p class="empty">${esc(t("evEmpty"))}</p>`;
            if (pastWrap && pastListEl) {
              if (past.length) {
                pastWrap.hidden = false;
                if (pastLabel) pastLabel.textContent = t("evPast", { n: past.length });
                pastListEl.innerHTML = past.map(eventCard).join("");
              } else {
                pastWrap.hidden = true;
                pastListEl.innerHTML = "";
              }
            }
            if (byUser) announce(upcoming.length ? t("announceUpcoming", { n: upcoming.length }) : t("announceNoUpcoming"));
          }

          filterEl && filterEl.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.cat === activeStatus)));
        };

        if (filterEl) {
          const order = ["擺攤駐點", "確定出席", "預計前往", "講者／志工", "非實體活動", "未出席"];
          const statuses = [...new Set(list.map((ev) => ev.status))].sort((x, y) => (order.indexOf(x) + 99) % 99 - (order.indexOf(y) + 99) % 99);
          if (statuses.length > 1) {
            filterEl.innerHTML = [""].concat(statuses).map((s) => `<button type="button" class="tag" data-cat="${esc(s)}">${s ? esc(label(s)) : esc(t("all"))}</button>`).join("");
            filterEl.addEventListener("click", (e) => {
              const b = e.target.closest("button");
              if (!b) return;
              activeStatus = b.dataset.cat;
              selectedDate = "";
              setQuery({ status: activeStatus, date: "" });
              render(true);
            });
          }
        }

        if (calEl && !calEl.dataset.bound) {
          calEl.dataset.bound = "1";
          calEl.addEventListener("click", (e) => {
            const nav = e.target.closest("[data-cal-dir]");
            if (nav) {
              const delta = Number(nav.dataset.calDir);
              viewMonth += delta;
              if (viewMonth < 0) { viewMonth = 11; viewYear--; }
              if (viewMonth > 11) { viewMonth = 0; viewYear++; }
              setQuery({ month: monthKey() });
              renderCal(activeStatus ? list.filter((ev) => ev.status === activeStatus) : list);
              announce(t("announceCalMove", { date: monthTitle() }));
              return;
            }
            if (e.target.closest("[data-cal-today]")) {
              viewYear = todayMid.getFullYear();
              viewMonth = todayMid.getMonth();
              setQuery({ month: monthKey() });
              renderCal(activeStatus ? list.filter((ev) => ev.status === activeStatus) : list);
              announce(t("announceCalBack", { date: monthTitle() }));
              return;
            }
            const dayBtn = e.target.closest("[data-cal-date]");
            if (dayBtn) {
              const iso = dayBtn.dataset.calDate;
              selectedDate = selectedDate === iso ? "" : iso;
              setQuery({ date: selectedDate });
              render(true);
            }
          });
        }

        if (clearDateBtn && !clearDateBtn.dataset.bound) {
          clearDateBtn.dataset.bound = "1";
          clearDateBtn.addEventListener("click", () => {
            selectedDate = "";
            setQuery({ date: "" });
            render(true);
          });
        }

        const showTarget = () => {
          const ev = list.find((x) => location.hash === `#event-${x.slug}`);
          if (!ev) return;
          activeStatus = "";
          selectedDate = "";
          setQuery({ status: "", date: "", month: "" });
          const d = parseIso(ev.date);
          viewYear = d.getFullYear();
          viewMonth = d.getMonth();
          render();
          const card = document.getElementById(`event-${ev.slug}`);
          if (!card) return;
          if (pastWrap && pastWrap.contains(card)) pastWrap.open = true;
          card.classList.add("is-target");
          card.setAttribute("tabindex", "-1");
          card.focus({ preventScroll: true });
          card.scrollIntoView({ behavior: "instant" });
          document.fonts && document.fonts.ready.then(() => card.scrollIntoView({ behavior: "instant" }));
        };

        if (!evEl.dataset.bound) {
          evEl.dataset.bound = "1";
          window.addEventListener("hashchange", showTarget);
          // 「過去的活動」展開狀態寫進 ?past=1
          if (pastWrap) pastWrap.addEventListener("toggle", () => setQuery({ past: pastWrap.open ? "1" : "" }));
        }

        // 網址帶的篩選（?status= 出席狀態、?date= 月曆選取的日期）
        const qs = new URLSearchParams(location.search);
        const qStatus = qs.get("status") || "";
        if (qStatus && list.some((ev) => ev.status === qStatus)) activeStatus = qStatus;
        const qDate = qs.get("date") || "";
        if (/^\d{4}-\d{2}-\d{2}$/.test(qDate) && !isNaN(parseIso(qDate))) {
          selectedDate = qDate;
          const d = parseIso(qDate);
          viewYear = d.getFullYear();
          viewMonth = d.getMonth();
        }
        // ?month= 月曆翻到的月份（翻月後才寫入，所以比 ?date= 優先）
        const qMonth = (qs.get("month") || "").match(/^(\d{4})-(\d{2})$/);
        if (qMonth && +qMonth[2] >= 1 && +qMonth[2] <= 12) {
          viewYear = +qMonth[1];
          viewMonth = +qMonth[2] - 1;
        }
        if (pastWrap && qs.get("past") === "1") pastWrap.open = true;

        render();
        showTarget();
      }).catch(() => renderError(evEl, "whatEvents", runEvents));
      runEvents();
    }

    /* ---------- 單場行程分享連結複製（列表頁與單場頁共用） ---------- */
    document.addEventListener("click", (e) => {
      const a = e.target.closest("[data-event-share]");
      if (!a || !navigator.clipboard || e.metaKey || e.ctrlKey || e.shiftKey) return;
      e.preventDefault();
      const url = new URL(a.getAttribute("href"), location.href).href;
      const orig = a.innerHTML;
      if (a.dataset.copied) return;
      navigator.clipboard.writeText(url).then(() => {
        a.dataset.copied = "1";
        a.textContent = t("copiedLink");
        announce(t("announceCopiedEvent"));
        setTimeout(() => { a.innerHTML = orig; delete a.dataset.copied; }, 2000);
      }).catch(() => { location.href = url; });
    });

    /* ---------- 一鍵複製（媒體與邀約頁的公開簡介、贊助頁的匯款帳號；data-copy-announce 指定報讀字串） ---------- */
    document.querySelectorAll("[data-copy-target]").forEach((copyBtn) => {
      if (!navigator.clipboard) return;
      copyBtn.hidden = false;
      const orig = copyBtn.textContent;
      copyBtn.addEventListener("click", () => {
        const target = document.getElementById(copyBtn.dataset.copyTarget);
        if (!target) return;
        navigator.clipboard.writeText(target.textContent.trim()).then(() => {
          copyBtn.textContent = t("copied");
          announce(t(copyBtn.dataset.copyAnnounce || "announceCopiedBio"));
          setTimeout(() => { copyBtn.textContent = orig; }, 2000);
        }).catch(() => {});
      });
    });

    /* ---------- 經歷頁：依年份分組的時間軸，可依類別篩選（整年都被篩掉時連年份標題一起隱藏） ---------- */
    const tlEl = document.querySelector("[data-timeline]");
    if (tlEl) categoryFilter({ listEl: tlEl, filterEl: document.querySelector("[data-timeline-filter]"), itemSel: "li.tl-item",
      order: ["社會倡議", "政策參與", "社會服務", "研習", "研究", "組織參與"], noMatch: "noMatchTimeline", some: "announceTimeline", none: "announceNoTimeline",
      afterRender: () => tlEl.querySelectorAll("ol.tl-list").forEach((ol) => {
        const off = !ol.querySelector("li.tl-item:not([hidden])");
        ol.hidden = off;
        const h = ol.previousElementSibling;
        if (h && h.classList.contains("tl-year")) h.hidden = off;
      }) });

    /* ---------- 404 頁：依網址猜使用者想找的文章 ---------- */
    const nf = document.querySelector("[data-404-suggest]");
    if (nf) {
      const norm = (t) => t.toLowerCase().replace(/\.html?$/, "").replace(/[^\p{L}\p{N}]+/g, "");
      const dist = (a, b) => {
        let prev = Array.from({ length: b.length + 1 }, (_, i) => i);
        for (let i = 1; i <= a.length; i++) {
          const cur = [i];
          for (let j = 1; j <= b.length; j++) cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
          prev = cur;
        }
        return prev[b.length];
      };
      const inArt = here.includes("/articles/");
      const want = norm(decodeURIComponent(here.split("/").filter(Boolean).pop() || ""));
      if (inArt) {
        const lead = document.querySelector("[data-404-lead]");
        if (lead) lead.textContent = t("nfArticle");
      }
      fetch(BASE + "data/articles.json").then((r) => r.json()).then((all) => {
        const list = all.filter((a) => !a.draft).sort((a, b) => (a.date < b.date ? 1 : -1));
        let hits = [];
        if (want.length >= 3) {
          hits = list.map((a) => {
            const slug = norm(a.slug);
            const near = slug.includes(want) || want.includes(slug) || dist(want, slug) <= Math.max(2, Math.floor(slug.length / 4));
            return { a, near };
          }).filter((x) => x.near).map((x) => x.a).slice(0, 3);
        }
        const shown = hits.length ? hits : list.slice(0, 3);
        if (!shown.length) return;
        nf.querySelector("[data-404-suggest-title]").textContent = hits.length ? t("nfDidYouMean") : t("nfLatest");
        nf.querySelector("[data-404-list]").innerHTML = shown.map((a) => `<li>${a.externalUrl
          ? `<a href="${esc(a.externalUrl)}" target="_blank" rel="noopener"><span>${esc(a.title)}${ext()}</span>`
          : `<a href="${BASE}articles/${esc(a.slug)}"><span>${esc(a.title)}</span>`}<span>${esc(fmtDate(a.date))}</span></a></li>`).join("");
        nf.hidden = false;
      }).catch(() => {});
    }

    document.querySelectorAll("[data-email]").forEach((el) => {
      const txt = el.querySelector("[data-email-text]");
      if (SITE.email) { el.href = "mailto:" + SITE.email; if (txt) txt.textContent = SITE.email; }
      else { el.removeAttribute("href"); if (txt) txt.textContent = t("emailUnset"); }
    });

  };

  // 只有會用到介面字串的頁面才抓 i18n.json（清單、行程分享、簡介複製、404 建議）；首頁、文章頁等直接初始化
  const needsStrings = document.querySelector("[data-article-list], [data-project-list], [data-advocacy-list], [data-events-list], [data-timeline], [data-event-share], [data-copy-target], [data-404-suggest]") ||
    (!SITE.email && document.querySelector("[data-email]"));
  if (needsStrings) {
    fetch(BASE + "data/i18n.json")
      .then((r) => r.json())
      .then((all) => { S = all[LANG] || all[ZH]; init(); })
      .catch(() => {}); // 字串載入失敗時保留 build-static.py 預渲染的靜態內容
  } else {
    init();
  }

  /* ---------- 文章頁：giscus 留言與成年確認 ---------- */
  const gc = document.querySelector("[data-giscus]");
  const loadComments = () => {
    if (!gc || !SITE.giscus.repo || gc.dataset.loaded) return;
    gc.dataset.loaded = "1";
    gc.className = "comments";
    gc.innerHTML = "<h2>留言</h2>";
    const s = document.createElement("script");
    s.src = "https://giscus.app/client.js";
    s.async = true; s.crossOrigin = "anonymous";
    const set = { "repo": SITE.giscus.repo, "repo-id": SITE.giscus.repoId, "category": SITE.giscus.category, "category-id": SITE.giscus.categoryId,
      "mapping": "pathname", "strict": "0", "reactions-enabled": "1", "emit-metadata": "0", "input-position": "top",
      "theme": isDark() ? "dark" : "light", "lang": "zh-TW", "loading": "lazy" };
    Object.entries(set).forEach(([k, v]) => s.setAttribute("data-" + k, v));
    gc.appendChild(s);
  };
  // 捲到留言區附近才載入 giscus，文章一開頁不必先連第三方
  const lazyComments = () => {
    if (!gc || gc.dataset.loaded) return;
    if (!("IntersectionObserver" in window)) { loadComments(); return; }
    const io = new IntersectionObserver((entries) => {
      if (entries.some((e) => e.isIntersecting)) { io.disconnect(); loadComments(); }
    }, { rootMargin: "600px 0px" });
    io.observe(gc);
  };

  const gated = document.querySelector("article[data-age-gate]");
  if (gated) {
    const KEY = "age-gate-ok";
    const days = SITE.ageGate.days;
    const store = () => (days > 0 ? localStorage : sessionStorage);
    const isConfirmed = () => {
      try { const v = store().getItem(KEY); return days > 0 ? Number(v) > Date.now() : v === "1"; } catch (e) { return false; }
    };
    const unlock = () => {
      gated.classList.add("age-ok");
      lazyComments();
      const h1 = gated.querySelector("h1");
      if (h1) { h1.setAttribute("tabindex", "-1"); h1.focus({ preventScroll: true }); }
    };
    if (isConfirmed()) {
      unlock();
    } else {
      const dlg = document.createElement("dialog");
      dlg.className = "age-gate";
      dlg.setAttribute("aria-labelledby", "age-gate-title");
      dlg.setAttribute("aria-describedby", "age-gate-desc");
      dlg.innerHTML = `<form method="dialog">
        <p class="age-gate-badge" aria-hidden="true">18+</p>
        <h2 id="age-gate-title">這篇文章含成人內容</h2>
        <p id="age-gate-desc">內容可能包含性或其他不適合未成年人閱讀的描述。請確認你已年滿 18 歲，才能繼續閱讀。</p>
        <div class="age-gate-actions">
          <button type="button" class="btn btn-primary" data-yes>我已年滿 18 歲，繼續閱讀</button>
          <button type="button" class="btn" data-no>我未滿 18 歲，離開</button>
        </div>
        <p class="age-gate-note">按下「繼續閱讀」，代表你聲明自己已年滿 18 歲。本網站不會儲存任何個人資料。</p>
      </form>`;
      document.body.appendChild(dlg);
      dlg.addEventListener("cancel", (e) => e.preventDefault());
      dlg.addEventListener("close", () => { if (dlg.isConnected && !gated.classList.contains("age-ok")) dlg.showModal(); });
      dlg.querySelector("[data-yes]").addEventListener("click", () => {
        try { store().setItem(KEY, days > 0 ? String(Date.now() + days * 864e5) : "1"); } catch (e) {}
        gated.classList.add("age-ok");
        dlg.close(); dlg.remove(); unlock();
      });
      dlg.querySelector("[data-no]").addEventListener("click", () => { location.replace(BASE); });
      dlg.showModal();
      dlg.querySelector("[data-no]").focus();
    }
  } else {
    lazyComments();
  }

  /* ---------- 通用說明彈窗（[data-dialog-open="<id>"]） ---------- */
  document.querySelectorAll("[data-dialog-open]").forEach((btn) => {
    const dlg = document.getElementById(btn.getAttribute("data-dialog-open"));
    if (!dlg || typeof dlg.showModal !== "function") return;
    btn.addEventListener("click", () => dlg.showModal());
    if (!dlg.dataset.backdropBound) {
      dlg.dataset.backdropBound = "1";
      dlg.addEventListener("click", (e) => { if (e.target === dlg) dlg.close(); });
    }
  });
})();
