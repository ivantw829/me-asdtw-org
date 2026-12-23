/* ==========================================================
   賴奕帆 個人網站 — 共用腳本
   功能：顯示設定（明暗、字級、字體、標題方向）、各清單篩選與搜尋、行程月曆、切換語言保留狀態、複製與分享、giscus 留言、成年確認
   頁首、次導覽、頁尾、篩選表單、文章目錄與各清單內容皆由 authoring/build-static.py 靜態寫入 HTML，無 JS 亦可完整瀏覽。
   ========================================================== */
const SITE = {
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
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  const root = document.documentElement;
  const isDark = () => root.getAttribute("data-theme") === "dark" ||
    (!root.getAttribute("data-theme") && matchMedia("(prefers-color-scheme: dark)").matches);

  /* ---------- 顯示設定：明暗、字級、內文字體、標題方向 ----------
     選了就寫進 <html data-theme|size|face|dir> 與 localStorage；「auto」是預設值，不留紀錄。
     <head> 的內嵌 script 會在第一次繪製前套用同一組設定（authoring/build-static.py 的 HEAD_SCRIPT）。 */
  const themeMetas = [...document.querySelectorAll('meta[name="theme-color"]')].map((m) => [m, m.getAttribute("content")]);
  // 手動指定明暗時，瀏覽器介面色（theme-color）跟著頁面背景，不再只看系統設定
  const paintThemeColor = () => {
    const paper = root.getAttribute("data-theme") && getComputedStyle(root).getPropertyValue("--paper").trim();
    themeMetas.forEach(([m, original]) => m.setAttribute("content", paper || original));
  };
  paintThemeColor();
  // 留言區的配色在 assets/css/giscus-{light,dark}.css，由 giscus 的 iframe 載入；本機預覽（http）它讀不到，改用內建主題
  const giscusStyle = () => {
    const name = isDark() ? "dark" : "light";
    return location.protocol === "https:" ? `${BASE}assets/css/giscus-${name}.css` : name;
  };
  const giscusTheme = () => {
    const g = document.querySelector("iframe.giscus-frame");
    if (g) g.contentWindow.postMessage({ giscus: { setConfig: { theme: giscusStyle() } } }, "https://giscus.app");
  };
  document.querySelectorAll("[data-pref]").forEach((group) => {
    const key = group.dataset.pref;
    const inputs = [...group.querySelectorAll("input")];
    const sync = () => {
      const now = root.getAttribute("data-" + key) || "auto";
      const on = inputs.find((i) => i.value === now) || inputs[0];
      on.checked = true;
    };
    sync();
    addEventListener("pageshow", sync); // 瀏覽器回復表單狀態之後再對一次
    group.addEventListener("change", (e) => {
      const v = e.target.value;
      if (v === "auto") root.removeAttribute("data-" + key);
      else root.setAttribute("data-" + key, v);
      try { v === "auto" ? localStorage.removeItem(key) : localStorage.setItem(key, v); } catch (err) {}
      if (key === "theme") { paintThemeColor(); giscusTheme(); }
    });
  });

  /* 顯示設定的面板：Esc 或點面板外即收合 */
  const prefs = document.querySelector("[data-site-header] .prefs");
  if (prefs) {
    prefs.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && prefs.open) { prefs.open = false; prefs.querySelector("summary").focus(); }
    });
    document.addEventListener("click", (e) => { if (prefs.open && !prefs.contains(e.target)) prefs.open = false; });
    prefs.addEventListener("focusout", (e) => { if (prefs.open && e.relatedTarget && !prefs.contains(e.relatedTarget)) prefs.open = false; });
  }

  /* 舊錨點 #en、#ja：以前譯文和中文放在同一頁，拆成獨立頁後，已分享出去的連結轉到那個語言的譯文頁 */
  const oldLang = /^#(en|ja)$/.exec(location.hash);
  if (oldLang && !document.getElementById(oldLang[1]) && document.querySelector(`link[rel="alternate"][hreflang="${oldLang[1]}"]`)) {
    const to = document.querySelector(`.lang-switch a[hreflang="${oldLang[1]}"]`);
    if (to) location.replace(to.href);
  }

  /* ---------- 切換語言：保留篩選、展開狀態與閱讀位置 ----------
     篩選狀態都寫在網址查詢字串（文章 ?category/?tag/?q、作品／倡議／時間軸 ?category、行程 ?status/?date/?month/?past/?cal），
     語言連結的 href 隨時跟著目前的查詢字串（syncLangLinks），所以新分頁開啟、複製連結與預先渲染也都帶得到。
     閱讀位置：三語頁面結構大致相同，記下畫面頂端是 main 裡第幾個區塊與區塊內偏移，到新語言頁以區塊類型序列對齊（alignIndex）後對回同一個區塊；
     對不上時改用帶 id 的元素（例如行程卡片 event-<slug>），再不行才用捲動比例。
     行程頁等清單由 JS 重新分組後版面會變，所以前幾秒持續對準，讀者一滾輪、觸控、按鍵或點擊就停手
     （不能用 scrollY 判斷讀者是否捲動：內容變動時瀏覽器的捲動錨定也會改 scrollY）。預先渲染的頁面等真正顯示時才還原。 */
  const LANG_KEY = "langScroll";
  const LANG_TTL = 15000; // 紀錄只在點擊後這段時間內有效，避免換頁失敗時殘留的紀錄日後誤用
  const pageKey = (u) => new URL(u, location.href).pathname.replace(/\.html$/, "").replace(/\/index$/, "/");
  const blocks = () => Array.from(document.querySelectorAll("main h1, main h2, main h3, main h4, main p, main li, main figure, main pre, main tr"));
  const visible = (el) => { const r = el.getBoundingClientRect(); return r.height > 0 ? r : null; };
  // 區塊的類型序列（h2、p、li、tr…），用來在兩個語言之間對齊區塊
  const sigOf = (list) => list.map((el) => el.tagName.toLowerCase());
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
  langLinks.forEach((a) => {
    a.addEventListener("click", (e) => {
      syncLangLinks();
      // 修飾鍵或中鍵是開新分頁／視窗：新分頁拿不到這裡的 sessionStorage，也不要在本分頁留下紀錄
      if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      const opens = [];
      document.querySelectorAll("main details:not([data-fold])").forEach((d, i) => { if (d.open) opens.push(i); });
      // 對位的基準：優先取「開頭在畫面內、最靠上」的區塊；被畫面頂端切掉一半的區塊在另一語言長度不同，拿它對位會整段偏移。
      // 只有一個長區塊佔滿整個畫面時，才退回用被切到的那個。
      const pick = (els) => {
        let cut = -1, cutTop = 0;
        for (let i = 0; i < els.length; i++) {
          // 直排的欄名與文章側欄和內文並排、還會黏在畫面頂端，位置不代表讀到哪裡
          if (els[i].closest(".spine, .side, .box > h2")) continue;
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
          to: pageKey(a.href), from: LANG, t: Date.now(), kbd: e.detail === 0,
          y: scrollY, ratio: max > 0 ? scrollY / max : 0, index, offset, sig: sigOf(list), anchor, anchorOffset, opens,
        }));
      } catch (err) {}
    });
  });
  const restoreLangScroll = () => {
    let saved;
    try { saved = JSON.parse(sessionStorage.getItem(LANG_KEY)); sessionStorage.removeItem(LANG_KEY); } catch (e) { return; }
    if (!saved || saved.to !== pageKey(location.href) || !(Date.now() - saved.t < LANG_TTL)) return;
    // 用鍵盤切換的讀者：焦點放回新頁的語言切換（連回原語言的那一個），Tab 不會從頁首重新開始找
    if (saved.kbd) {
      const back = langLinks.find((a) => a.hreflang === saved.from) || langLinks[0];
      if (back) {
        back.classList.add("is-kbd-focus");
        back.addEventListener("blur", () => back.classList.remove("is-kbd-focus"), { once: true });
        back.focus({ preventScroll: true });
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
    const prevAnchor = root.style.overflowAnchor;
    root.style.overflowAnchor = "none"; // 還原期間由這裡負責定位，不讓瀏覽器的捲動錨定插手
    let done = false, queued = false;
    const opened = new Set();
    const apply = () => {
      queued = false;
      if (done) return;
      const ds = document.querySelectorAll("main details:not([data-fold])");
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
          { not: { selector_matches: '[href^="#"], [target="_blank"], [download], [data-adult] a' } },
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
    // 文章頁不抓 i18n.json，這兩個名稱直接寫在這裡
    const [tableName, codeName, colon] = { en: ["Table", "Code", ": "], ja: ["表", "コード", "："] }[root.lang] || ["表格", "程式碼", "："];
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
      watch(box, t.caption ? `${tableName}${colon}${t.caption.textContent.trim()}` : `${tableName} ${i + 1}`);
    });
    document.querySelectorAll(".prose pre").forEach((el, i) => watch(el, `${codeName} ${i + 1}`));
  }

  /* ---------- 窄螢幕才收合的區塊（data-fold：文章目錄、行程月曆） ----------
     寬度以 rem 計算，和 style.css 的容器查詢用同一個斷點，讀者放大字級時也會跟著換。只有跨過斷點時才動，不蓋掉讀者自己的開合。 */
  const foldNarrow = (d, rem, openNarrow = () => false) => {
    let wide = null;
    const sync = () => {
      const now = root.clientWidth / parseFloat(getComputedStyle(root).fontSize) >= rem;
      if (now === wide) return;
      wide = now;
      d.open = wide || openNarrow();
    };
    sync();
    if ("ResizeObserver" in window) new ResizeObserver(sync).observe(root);
    else addEventListener("resize", sync);
  };
  const tocFold = document.querySelector("[data-article-toc] details");
  if (tocFold) foldNarrow(tocFold, 70);

  /* ---------- 文章頁：目錄標出目前讀到的段落（目錄本身由 build-static.py 寫入） ---------- */
  const tocLinks = [...document.querySelectorAll("[data-article-toc] a")];
  if (tocLinks.length) {
    const heads = tocLinks.map((a) => document.getElementById(a.hash.slice(1)));
    let ticking = false;
    const mark = () => {
      ticking = false;
      let cur = -1;
      heads.forEach((h, i) => { if (h && h.getBoundingClientRect().top < innerHeight * 0.35) cur = i; });
      tocLinks.forEach((a, i) => (i === cur ? a.setAttribute("aria-current", "location") : a.removeAttribute("aria-current")));
    };
    document.addEventListener("scroll", () => { if (!ticking) { ticking = true; requestAnimationFrame(mark); } }, { passive: true });
    mark();
  }

  /* ---------- 文章頁：複製文章網址（canonical，不帶查詢字串與錨點）。
     只有能複製時才由 JS 插入，所以停用 JS 的掃描（Freego）不會看到無作用的按鈕；中文字串直接寫在這裡，譯文頁的由 build-static.py 寫在 <article data-copy data-copied> ---------- */
  const artMeta = document.querySelector(".article[data-slug] .form.meta");
  if (artMeta) {
    const canon = document.querySelector('link[rel="canonical"]');
    const url = canon ? canon.href : location.origin + location.pathname;
    const { copy = "複製文章連結", copied } = artMeta.closest(".article").dataset;
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "btn";
    btn.textContent = copy;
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
      btn.textContent = copied || "已複製連結";
      announce(copied || "已複製文章連結");
      clearTimeout(timer);
      timer = setTimeout(() => { btn.textContent = copy; }, 2000);
    };
    btn.addEventListener("click", () => {
      (navigator.clipboard ? navigator.clipboard.writeText(url) : Promise.reject()).then(done).catch(() => {
        if (legacyCopy()) return done();
        // 都複製不了時退回系統分享面板（手機）
        if (navigator.share) navigator.share({ title: document.querySelector(".article h1")?.textContent.trim() || document.title, url }).catch(() => {});
      });
    });
    const p = document.createElement("p");
    p.className = "acts";
    p.appendChild(btn);
    artMeta.after(p);
  }

  /* ---------- 介面字串與日期（格式與 authoring/build-static.py、authoring/i18n.py 相同） ---------- */
  let S = {};
  const t = (k, o = {}) => String(S[k] == null ? k : S[k]).replace(/\{(\w+)\}/g, (m, x) => (x in o ? o[x] : m));
  const label = (v) => (S.labels || {})[v] || v;
  const ext = () => `<span class="sr-only">${esc(t("newWindow"))}</span>`;
  const dp = (d) => ({ y: d.getFullYear(), m: d.getMonth() + 1, d: d.getDate(), mm: String(d.getMonth() + 1).padStart(2, "0"), dd: String(d.getDate()).padStart(2, "0"), mon: S.months[d.getMonth()], w: S.weekdays[d.getDay()] });
  const parseIso = (iso) => { const [y, m, d] = iso.split("-").map(Number); return new Date(y, m - 1, d); };
  const fmtDate = (iso) => t("dateFull", dp(parseIso(iso)));

  const init = () => {
    /* ---------- 清單篩選：清單與篩選表單都由 build-static.py 預渲染，這裡只切換顯示（不重畫、不抓資料） ----------
       每個項目帶 data-category（中文分類值）；文章另有 data-tags（以 | 分隔）與 data-search（畫面上沒有的可搜尋文字）。 */
    // 篩選狀態寫進網址（replaceState，不新增瀏覽紀錄）：可分享、重新整理不遺失，切換語言時也會帶過去
    const setQuery = (pairs) => {
      const p = new URLSearchParams(location.search);
      Object.entries(pairs).forEach(([k, v]) => (v ? p.set(k, v) : p.delete(k)));
      const qs = p.toString();
      try { history.replaceState(history.state, "", location.pathname + (qs ? "?" + qs : "") + location.hash); } catch (e) {}
      syncLangLinks();
    };
    const form = document.querySelector("form[data-filter]");
    if (form) form.addEventListener("submit", (e) => e.preventDefault());
    const countEl = form && form.querySelector("[data-count]");
    const radios = form ? [...form.querySelectorAll('input[type="radio"]')] : [];
    const radioValue = () => (radios.find((r) => r.checked) || { value: "" }).value;
    const setRadio = (v) => { const on = radios.find((r) => r.value === v) || radios[0]; if (on) on.checked = true; };

    /** 文章、作品、倡議、經歷共用。整組（data-group，例如同一個月）都被篩掉時連標題一起隱藏。 */
    const listFilter = ({ listEl, itemSel, noMatch, some, none }) => {
      const items = [...listEl.querySelectorAll(itemSel)].map((el) => ({
        el,
        cat: el.dataset.category,
        tags: (el.dataset.tags || "").split("|"),
        hay: `${el.textContent} ${el.dataset.category} ${el.dataset.tags || ""} ${el.dataset.search || ""}`.toLowerCase(),
      }));
      if (!form || !items.length) return;
      const search = form.querySelector('input[type="search"]');
      const tag = form.querySelector("select");
      const empty = document.createElement("div");
      empty.className = "box bare";
      empty.hidden = true;
      empty.innerHTML = `<div class="cell"><p>${esc(t(noMatch))}</p><p class="acts"><button type="button" class="btn">${esc(t("clearFilters"))}</button></p></div>`;
      listEl.after(empty);

      const render = (byUser) => {
        const cat = radioValue();
        const tg = tag ? tag.value : "";
        const q = search ? search.value.trim().toLowerCase() : "";
        let n = 0;
        items.forEach((it) => {
          const on = (!cat || it.cat === cat) && (!tg || it.tags.includes(tg)) && (!q || it.hay.includes(q));
          it.el.hidden = !on;
          if (on) n++;
        });
        listEl.querySelectorAll("[data-group]").forEach((g) => { g.hidden = !g.querySelector(`${itemSel}:not([hidden])`); });
        empty.hidden = n > 0;
        const msg = n ? t(some, { n }) : t(none);
        if (countEl) countEl.textContent = msg;
        if (byUser) { setQuery({ category: cat, tag: tg, q }); announce(msg); }
      };
      const sync = () => {
        const p = new URLSearchParams(location.search);
        setRadio(p.get("category") || "");
        if (tag) { tag.value = p.get("tag") || ""; if (tag.selectedIndex < 0) tag.value = ""; }
        if (search) search.value = p.get("q") || "";
        render();
      };
      form.addEventListener("change", (e) => { if (e.target !== search) render(true); });
      let timer;
      if (search) search.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(() => render(true), 120); });
      empty.querySelector("button").addEventListener("click", () => {
        setRadio("");
        if (tag) tag.value = "";
        if (search) search.value = "";
        render(true);
        radios[0].focus();
      });
      addEventListener("pageshow", sync); // 上一頁／下一頁回來時，以網址為準
      sync();
    };
    [
      ["[data-article-list]", "tr[data-category]", "Articles"],
      ["[data-timeline]", "tr[data-category]", "Timeline"],
      ["[data-project-list]", "li[data-category]", "Projects"],
      ["[data-advocacy-list]", "article[data-category]", "Advocacy"],
    ].forEach(([sel, itemSel, k]) => {
      const listEl = document.querySelector(sel);
      if (listEl) listFilter({ listEl, itemSel, noMatch: "noMatch" + k, some: "announce" + k, none: "announceNo" + k });
    });

    /* ---------- 行程：距離今天多久（列表頁與單場頁共用） ---------- */
    const pad2 = (n) => String(n).padStart(2, "0");
    const toIso = (d) => `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;
    const now = new Date();
    const todayMid = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    const todayIso = toIso(todayMid);
    document.querySelectorAll(".ev[data-start]").forEach((el) => {
      const rel = el.querySelector("[data-rel]");
      const diff = Math.round((parseIso(el.dataset.start) - todayMid) / 864e5);
      const msg = el.dataset.end < todayIso ? t("evEnded") : diff <= 0 ? t("evOngoing") : diff === 1 ? t("evTomorrow") : diff <= 14 ? t("evInDays", { n: diff }) : "";
      if (rel && msg) { rel.textContent = msg; rel.hidden = false; }
    });

    /* ---------- 公開行程頁：近期與已結束分組、互動月曆、狀態篩選 ----------
       行程本身由 build-static.py 預渲染；這裡搬動既有的 <li>，不重畫，所以標記只有一份。 */
    const evEl = document.querySelector("[data-events-list]");
    if (evEl) {
      const calEl = document.querySelector("[data-events-calendar]");
      const headEl = document.querySelector("[data-events-head]");
      const headingEl = document.querySelector("[data-events-heading]");
      const clearDateBtn = document.querySelector("[data-events-clear-date]");
      const pastWrap = document.querySelector("[data-events-past]");
      const pastLabel = document.querySelector("[data-events-past-label]");
      const pastListEl = document.querySelector("[data-events-past-list]");
      // 預渲染的順序是新到舊；近期的改成舊到新，已結束的維持
      const list = [...evEl.querySelectorAll("li.ev")].map((el) => ({
        el, id: el.id, date: el.dataset.start, end: el.dataset.end, status: el.dataset.status, title: el.dataset.title,
      })).reverse();
      const shells = {};
      evEl.querySelectorAll("[data-month]").forEach((b) => { shells[b.dataset.month] = b; });
      const monthBoxes = (evs, suffix) => {
        const out = [];
        evs.forEach((ev) => {
          const key = ev.date.slice(0, 7);
          let last = out[out.length - 1];
          if (!last || last.dataset.month !== key) {
            last = shells[key].cloneNode(true);
            const h = last.querySelector("h2");
            h.id += suffix;
            last.setAttribute("aria-labelledby", h.id);
            last.querySelector("ol").replaceChildren();
            out.push(last);
          }
          last.querySelector("ol").appendChild(ev.el);
        });
        return out;
      };
      const plainBox = (child) => {
        const box = document.createElement("div");
        box.className = "box bare";
        box.appendChild(child);
        return box;
      };
      const emptyBox = (msg) => {
        const cell = document.createElement("div");
        cell.className = "cell";
        cell.innerHTML = `<p>${esc(msg)}</p>`;
        return plainBox(cell);
      };
      const inDay = (ev, iso) => ev.date <= iso && iso <= ev.end;
      const dayLabel = (d) => t("dateWeek", { date: t("dateFull", dp(d)), w: dp(d).w });

      let selectedDate = "";
      let viewYear = todayMid.getFullYear();
      let viewMonth = todayMid.getMonth();
      const viewDate = (iso) => { const d = parseIso(iso); viewYear = d.getFullYear(); viewMonth = d.getMonth(); };
      const monthKey = () => `${viewYear}-${pad2(viewMonth + 1)}`;
      const monthTitle = () => t("dateMonthYear", dp(new Date(viewYear, viewMonth, 1)));
      const filtered = () => { const st = radioValue(); return st ? list.filter((ev) => ev.status === st) : list; };
      const first = list.find((ev) => ev.end >= todayIso);
      if (first) viewDate(first.date);

      // 窄螢幕把月曆收進可展開的區塊，行程清單才不會被推到很下面；網址帶了日期、月份，或讀者展開過（?cal=1）就直接打開
      if (calEl) {
        const fold = document.createElement("details");
        fold.className = "cal-fold";
        fold.dataset.fold = "";
        const sum = document.createElement("summary");
        sum.textContent = t("calFold");
        calEl.parentElement.classList.add("has-cal");
        calEl.before(fold);
        fold.append(sum, calEl);
        calEl.hidden = false;
        sum.addEventListener("click", () => setQuery({ cal: fold.open ? "" : "1" }));
        foldNarrow(fold, 44.3, () => { const p = new URLSearchParams(location.search); return ["cal", "date", "month"].some((k) => p.get(k)); });
      }

      const renderCal = () => {
        if (!calEl) return;
        const evs = filtered();
        const cells = Array.from({ length: new Date(viewYear, viewMonth, 1).getDay() }, () => '<span class="cal-cell" aria-hidden="true"></span>');
        const days = new Date(viewYear, viewMonth + 1, 0).getDate();
        for (let day = 1; day <= days; day++) {
          const iso = `${monthKey()}-${pad2(day)}`;
          const on = evs.filter((ev) => inDay(ev, iso));
          const cls = `cal-cell${iso === todayIso ? " is-today" : ""}`;
          if (on.length) {
            const titles = on.map((ev) => ev.title).join(t("listSep"));
            const name = t("calDay", { date: t("dateFull", dp(parseIso(iso))), n: on.length, titles });
            const sel = iso === selectedDate;
            cells.push(`<button type="button" class="${cls} has-event${sel ? " is-selected" : ""}" data-cal-date="${iso}" aria-pressed="${sel}" aria-label="${esc(name)}" title="${esc(titles)}">${day}</button>`);
          } else {
            cells.push(`<span class="${cls}">${day}${iso === todayIso ? `<span class="sr-only">${esc(t("srSep") + t("calToday"))}</span>` : ""}</span>`);
          }
        }
        const isCurrent = viewYear === todayMid.getFullYear() && viewMonth === todayMid.getMonth();
        calEl.innerHTML = `<div class="cal-head"><button type="button" class="cal-nav" data-cal-dir="-1" aria-label="${esc(t("calPrev"))}">‹</button><p class="cal-title">${esc(monthTitle())}</p><button type="button" class="cal-nav" data-cal-dir="1" aria-label="${esc(t("calNext"))}">›</button></div>
          <div class="cal-weekdays" aria-hidden="true">${S.weekdays.map((w) => `<span>${esc(w)}</span>`).join("")}</div>
          <div class="cal-grid">${cells.join("")}</div>
          <div class="cal-foot"><span>${esc(t("calLegend"))}</span>${isCurrent ? "" : `<button type="button" class="cal-today-btn" data-cal-today>${esc(t("calBack"))}</button>`}</div>`;
      };

      const render = (byUser) => {
        const evs = filtered();
        const st = radioValue();
        renderCal();
        const upcoming = evs.filter((ev) => ev.end >= todayIso);
        if (selectedDate) {
          const d = parseIso(selectedDate);
          const on = evs.filter((ev) => inDay(ev, selectedDate));
          headingEl.textContent = t("evDayHeading", { date: dayLabel(d) });
          const ol = document.createElement("ol");
          ol.className = "evs";
          ol.append(...on.map((ev) => ev.el));
          evEl.replaceChildren(on.length ? plainBox(ol) : emptyBox(t("evDayEmpty")));
          pastWrap.hidden = true;
          if (countEl) countEl.textContent = on.length ? t("announceDay", { date: t("dateMonthDay", dp(d)), n: on.length }) : t("announceDayEmpty");
        } else {
          const past = evs.filter((ev) => ev.end < todayIso).reverse();
          headingEl.textContent = st ? t("evHeadingStatus", { s: label(st) }) : t("evHeading");
          evEl.replaceChildren(...(upcoming.length ? monthBoxes(upcoming, "") : [emptyBox(t("evEmpty"))]));
          pastWrap.hidden = !past.length;
          pastLabel.textContent = t("evPast", { n: past.length });
          pastListEl.replaceChildren(...monthBoxes(past, "-past"));
          if (countEl) countEl.textContent = upcoming.length ? t("announceUpcoming", { n: upcoming.length }) : t("announceNoUpcoming");
        }
        clearDateBtn.hidden = !selectedDate;
        headEl.hidden = !selectedDate && !st && upcoming.length > 0;
        if (byUser && countEl) announce(countEl.textContent);
      };

      form.addEventListener("change", () => {
        selectedDate = "";
        setQuery({ status: radioValue(), date: "" });
        render(true);
      });
      const refocus = (sel) => { const b = calEl.querySelector(sel); if (b) b.focus(); }; // 月曆重畫後焦點留在同一個按鈕
      if (calEl) calEl.addEventListener("click", (e) => {
        const nav = e.target.closest("[data-cal-dir]");
        const back = e.target.closest("[data-cal-today]");
        const day = e.target.closest("[data-cal-date]");
        if (nav || back) {
          const d = nav ? new Date(viewYear, viewMonth + Number(nav.dataset.calDir), 1) : todayMid;
          viewYear = d.getFullYear();
          viewMonth = d.getMonth();
          setQuery({ month: monthKey() });
          renderCal();
          refocus(nav ? `[data-cal-dir="${nav.dataset.calDir}"]` : '[data-cal-dir="1"]');
          announce(t(nav ? "announceCalMove" : "announceCalBack", { date: monthTitle() }));
        } else if (day) {
          const iso = day.dataset.calDate;
          selectedDate = selectedDate === iso ? "" : iso;
          setQuery({ date: selectedDate });
          render(true);
          refocus(`[data-cal-date="${iso}"]`);
        }
      });
      clearDateBtn.addEventListener("click", () => {
        selectedDate = "";
        setQuery({ date: "" });
        render(true);
        radios[0].focus();
      });

      const showTarget = () => {
        const ev = list.find((x) => location.hash === `#${x.id}`);
        if (!ev) return;
        setRadio("");
        selectedDate = "";
        setQuery({ status: "", date: "", month: "" });
        viewDate(ev.date);
        render();
        if (pastWrap.contains(ev.el)) pastWrap.open = true;
        list.forEach((x) => x.el.classList.toggle("is-target", x === ev));
        ev.el.setAttribute("tabindex", "-1");
        ev.el.focus({ preventScroll: true });
        ev.el.scrollIntoView({ behavior: "instant" });
        document.fonts && document.fonts.ready.then(() => ev.el.scrollIntoView({ behavior: "instant" }));
      };
      window.addEventListener("hashchange", showTarget);
      // 「已結束」展開狀態寫進 ?past=1
      pastWrap.addEventListener("toggle", () => setQuery({ past: pastWrap.open ? "1" : "" }));

      // 網址帶的篩選：?status= 出席狀態、?date= 月曆選取的日期、?month= 月曆翻到的月份（翻月後才寫入，所以比 ?date= 優先）
      const sync = () => {
        const p = new URLSearchParams(location.search);
        setRadio(p.get("status") || "");
        const qDate = p.get("date") || "";
        selectedDate = /^\d{4}-\d{2}-\d{2}$/.test(qDate) && !isNaN(parseIso(qDate)) ? qDate : "";
        if (selectedDate) viewDate(selectedDate);
        const m = (p.get("month") || "").match(/^(\d{4})-(\d{2})$/);
        if (m && +m[2] >= 1 && +m[2] <= 12) { viewYear = +m[1]; viewMonth = +m[2] - 1; }
        if (p.get("past") === "1") pastWrap.open = true;
        render();
      };
      sync();
      addEventListener("pageshow", (e) => { if (e.persisted || radioValue() !== (new URLSearchParams(location.search).get("status") || "")) sync(); });
      showTarget();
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
      const orig = copyBtn.innerHTML;
      copyBtn.addEventListener("click", () => {
        const target = document.getElementById(copyBtn.dataset.copyTarget);
        if (!target) return;
        navigator.clipboard.writeText(target.textContent.trim()).then(() => {
          copyBtn.textContent = t("copied");
          announce(t(copyBtn.dataset.copyAnnounce || "announceCopiedBio"));
          setTimeout(() => { copyBtn.innerHTML = orig; }, 2000);
        }).catch(() => {});
      });
    });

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
          ? `<a href="${esc(a.externalUrl)}" target="_blank" rel="noopener"><span class="k">${esc(a.title)}${ext()}</span>`
          : `<a href="${BASE}articles/${esc(a.slug)}"><span class="k">${esc(a.title)}</span>`}<span class="v">${esc(fmtDate(a.date))}</span></a></li>`).join("");
        nf.hidden = false;
      }).catch(() => {});
    }
  };

  // 只有會用到介面字串的頁面才抓 i18n.json（清單、行程分享、簡介複製、404 建議）；首頁、文章頁等直接初始化
  const needsStrings = document.querySelector("[data-article-list], [data-project-list], [data-advocacy-list], [data-events-list], [data-timeline], [data-event-share], [data-copy-target], [data-404-suggest]");
  if (needsStrings) {
    fetch(BASE + "data/i18n.json")
      .then((r) => r.json())
      .then((all) => { S = all[LANG] || all[ZH]; init(); })
      // 字串載入失敗：保留 build-static.py 預渲染的靜態內容，收起沒有作用的篩選表單
      .catch(() => { document.querySelectorAll("form[data-filter]").forEach((f) => { f.hidden = true; }); });
  } else {
    init();
  }

  /* ---------- 文章頁：giscus 留言與成年確認 ---------- */
  const gc = document.querySelector("[data-giscus]");
  const loadComments = () => {
    if (!gc || !SITE.giscus.repo || gc.dataset.loaded) return;
    gc.dataset.loaded = "1";
    gc.className = "box comments";
    gc.setAttribute("aria-labelledby", "comments-title");
    gc.innerHTML = `<h2 id="comments-title"><span>${esc(gc.dataset.title || "留言")}</span></h2><div class="cell"></div>`;
    const s = document.createElement("script");
    s.src = "https://giscus.app/client.js";
    s.async = true; s.crossOrigin = "anonymous";
    const set = { "repo": SITE.giscus.repo, "repo-id": SITE.giscus.repoId, "category": SITE.giscus.category, "category-id": SITE.giscus.categoryId,
      // 譯文與中文版共用同一串留言：term 等於 giscus 替中文版網址算出的 pathname
      ...(LANG === ZH ? { "mapping": "pathname" } : { "mapping": "specific", "term": here.replace(/^\/(en|ja)\//, "").replace(/\.html$/, "") }),
      "strict": "0", "reactions-enabled": "1", "emit-metadata": "0", "input-position": "top",
      "theme": giscusStyle(), "lang": LANG === ZH ? "zh-TW" : LANG, "loading": "lazy" };
    Object.entries(set).forEach(([k, v]) => s.setAttribute("data-" + k, v));
    gc.querySelector(".cell").appendChild(s);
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
          <button type="button" class="btn main" data-yes>我已年滿 18 歲，繼續閱讀</button>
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
