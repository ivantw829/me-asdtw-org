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
  if (document.querySelector("[data-article-list], [data-timeline], [data-project-list], [data-advocacy-list], [data-events-list], [data-event-share], [data-copy-target]")) {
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
  const trList = (it, f, tag, cls) => { const [v, fb] = tr(it, f); return (v || []).map((x) => `<${tag}${cls ? ` class="${cls}"` : ""}>${fb ? zhSpan(x) : esc(x)}</${tag}>`).join(""); };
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

    /* ---------- 文章資料與卡片（結構與 build-static.py 完全相同） ---------- */
    let cache;
    const loadArticles = () => cache || (cache = fetch(BASE + "data/articles.json")
      .then((r) => r.json())
      .then((list) => list.filter((a) => !a.draft).sort((a, b) => (a.date < b.date ? 1 : -1))));

    const card = (a) => `<article class="card">
      ${a.cover && !a.adult ? `<img class="card-cover" src="${BASE}${esc(a.cover)}" alt="" aria-hidden="true" loading="lazy">` : ""}
      <div class="meta">${fmtDate(a.date)}${a.readingTime ? ` · ${esc(t("readingTime", { n: a.readingTime }))}` : ""}${a.externalSite ? ` · ${trH(a, "externalSite")}` : ""}</div>
      <h3>${a.externalUrl ? `<a href="${esc(a.externalUrl)}" target="_blank" rel="noopener"${zhAttr(FOREIGN)}>${trH(a, "title")}${zhNote(FOREIGN)}${ext()}</a>` : `<a href="${BASE}articles/${esc(a.slug)}"${zhAttr(FOREIGN)}>${trH(a, "title")}${zhNote(FOREIGN)}</a>`}</h3>
      <p>${a.adult ? esc(t("adultSummary")) : trH(a, "summary")}</p>
      <div class="chips">${a.adult ? '<span class="tag tag-adult">18+</span>' : ""}${a.category ? `<a class="tag" href="${LBASE}articles?category=${encodeURIComponent(a.category)}">${esc(label(a.category))}</a>` : ""}</div>
    </article>`;

    // 首頁的最新文章（[data-latest-articles]）由 build-static.py 預渲染，這裡不重畫

    // 文章列表頁：分類篩選＋副標籤＋即時關鍵字搜尋
    const listEl = document.querySelector("[data-article-list]");
    if (listEl) {
      const filterEl = document.querySelector("[data-category-filter]");
      const searchWrap = document.querySelector("[data-article-search-wrap]");
      const searchInput = document.querySelector("#article-search");
      const tagDrawer = document.querySelector("[data-tag-drawer]");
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
      };

      const run = () => loadArticles().then((list) => {
        let searchTimer;
        const render = (byUser) => {
          const q = query.trim().toLowerCase();
          const shown = list.filter((a) => {
            if (active && a.category !== active) return false;
            if (activeTag && !(a.tags || []).includes(activeTag)) return false;
            if (q) {
              const tx = ((a.i18n || {})[LANG]) || {};
              const hay = [a.title, tx.title, a.adult ? "" : a.summary, a.adult ? "" : tx.summary, a.category, label(a.category), a.externalSite, ...(a.tags || [])].filter(Boolean).join(" ").toLowerCase();
              if (!hay.includes(q)) return false;
            }
            return true;
          });
          listEl.innerHTML = shown.length ? shown.map(card).join("") : `<div class="empty"><p>${esc(t("noMatchArticles"))}</p><button type="button" class="btn" data-clear>${esc(t("clearFilters"))}</button></div>`;
          const clear = listEl.querySelector("[data-clear]");
          if (clear) clear.addEventListener("click", () => {
            active = ""; activeTag = ""; query = "";
            if (searchInput) searchInput.value = "";
            syncUrl(); render(true); focusAll();
          });
          filterEl && filterEl.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(!b.dataset.tagchip && (b.dataset.cat || "") === active && !activeTag)));
          const old = filterEl && filterEl.querySelector("[data-tagchip]");
          if (old) old.remove();
          if (filterEl && activeTag) filterEl.insertAdjacentHTML("beforeend", `<button type="button" class="tag" data-tagchip="1" aria-pressed="true">${esc(t("tagChip", { t: "" }))}${FOREIGN ? zhSpan(activeTag) : esc(activeTag)} <span aria-hidden="true">✕</span></button>`);
          if (byUser) announce(shown.length ? t("announceArticles", { n: shown.length }) : t("announceNoArticles"));
        };

        if (filterEl) {
          const order = ["心得分享", "技術教學", "Podcast"];
          const counts = list.reduce((m, a) => {
            if (a.category) m[a.category] = (m[a.category] || 0) + 1;
            return m;
          }, {});
          const cats = Object.keys(counts).sort((x, y) => (order.indexOf(x) + 99) % 99 - (order.indexOf(y) + 99) % 99);
          filterEl.innerHTML = [""].concat(cats).map((c) => `<button type="button" class="tag" data-cat="${esc(c)}">${c ? esc(label(c)) : esc(t("all"))} (${c ? counts[c] : list.length})</button>`).join("");
          if (!filterEl.dataset.bound) {
            filterEl.dataset.bound = "1";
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
        }
        if (searchInput && !searchInput.dataset.bound) {
          searchInput.dataset.bound = "1";
          searchInput.addEventListener("input", () => {
            query = searchInput.value;
            syncUrl();
            clearTimeout(searchTimer);
            searchTimer = setTimeout(() => render(true), 120);
          });
        }
        if (tagDrawer && !tagDrawer.dataset.bound) {
          tagDrawer.dataset.bound = "1";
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
      }).catch(() => { cache = null; renderError(listEl, "whatArticles", run); });
      run();
    }

    /* ---------- 專案與作品頁：分類篩選 ---------- */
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

    const projEl = document.querySelector("[data-project-list]");
    if (projEl) {
      const filterEl = document.querySelector("[data-project-filter]");
      let active = "";
      const projectCard = (p) => {
        const actions = actionsOf(p);
        return `<article class="panel-card"><div class="card-top"><span class="chip chip-neutral">${esc(label(p.category))}</span>${p.highlight ? `<span class="chip chip-hot">${trH(p, "highlight")}</span>` : ""}${trList(p, "badges", "span", "chip")}</div><h3>${trH(p, "title")}</h3><p>${trH(p, "summary")}</p>${actions ? `<div class="card-actions">${actions}</div>` : ""}</article>`;
      };
      const runProj = () => fetch(BASE + "data/projects.json").then((r) => r.json()).then((list) => {
        const render = (byUser) => {
          const shown = active ? list.filter((p) => p.category === active) : list;
          projEl.innerHTML = shown.length ? shown.map(projectCard).join("") : `<p class="empty">${esc(t("noMatchProjects"))}</p>`;
          filterEl && filterEl.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.cat === active)));
          if (byUser) announce(shown.length ? t("announceProjects", { n: shown.length }) : t("announceNoProjects"));
        };
        if (filterEl) {
          const order = ["開源工具", "社群與機器人", "網站建置"];
          const cats = [...new Set(list.map((p) => p.category))].sort((x, y) => (order.indexOf(x) + 99) % 99 - (order.indexOf(y) + 99) % 99);
          filterEl.innerHTML = [""].concat(cats).map((c) => `<button type="button" class="tag" data-cat="${esc(c)}">${c ? esc(label(c)) : esc(t("all"))}</button>`).join("");
          filterEl.addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; active = b.dataset.cat; render(true); });
        }
        render();
      }).catch(() => renderError(projEl, "whatProjects", runProj));
      runProj();
    }

    /* ---------- 倡議議題追蹤頁：狀態篩選 ---------- */
    const advEl = document.querySelector("[data-advocacy-list]");
    if (advEl) {
      const filterEl = document.querySelector("[data-advocacy-filter]");
      let active = "";
      const advocacyCard = (it) => {
        const stCls = it.status === "附議進行中" ? "chip chip-hot" : (it.status === "政策研商" ? "chip" : "chip chip-neutral");
        const upd = String(it.updated || "").replace(/-/g, "/");
        return `<article class="panel-card"><div class="card-top"><span class="${stCls}">${esc(label(it.status))}</span><span class="chip">${trH(it, "topic")}</span><span class="card-date">${esc(t("updated"))}${esc(upd)}</span></div><h3>${trH(it, "title")}</h3><p>${trH(it, "summary")}</p><ul class="milestone-list">${trList(it, "milestones", "li")}</ul><div class="card-actions">${actionsOf(it)}</div></article>`;
      };
      const runAdv = () => fetch(BASE + "data/advocacy.json").then((r) => r.json()).then((list) => {
        const render = (byUser) => {
          const shown = active ? list.filter((i) => i.status === active) : list;
          advEl.innerHTML = shown.length ? shown.map(advocacyCard).join("") : `<p class="empty">${esc(t("noMatchAdvocacy"))}</p>`;
          filterEl && filterEl.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.cat === active)));
          if (byUser) announce(shown.length ? t("announceAdvocacy", { n: shown.length }) : t("announceNoAdvocacy"));
        };
        if (filterEl) {
          const order = ["附議進行中", "政策研商", "持續倡議"];
          const cats = [...new Set(list.map((i) => i.status))].sort((x, y) => (order.indexOf(x) + 99) % 99 - (order.indexOf(y) + 99) % 99);
          filterEl.innerHTML = [""].concat(cats).map((c) => `<button type="button" class="tag" data-cat="${esc(c)}">${c ? esc(label(c)) : esc(t("all"))}</button>`).join("");
          filterEl.addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; active = b.dataset.cat; render(true); });
        }
        render();
      }).catch(() => renderError(advEl, "whatAdvocacy", runAdv));
      runAdv();
    }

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
        const stCls = ev.status === "擺攤駐點" || ev.status === "確定出席" ? "chip chip-hot" : (ev.status === "講者／志工" ? "chip chip-teal" : (ev.status === "非實體活動" ? "chip chip-neutral" : "chip"));
        const metaRows = [
          `<div><dt>${esc(t("evTime"))}</dt><dd>${fmtEventTime(ev)}</dd></div>`,
          `<div><dt>${esc(t("evPlace"))}</dt><dd>${trH(ev, "location")}</dd></div>`,
        ];
        if (ev.organizer) metaRows.push(`<div><dt>${esc(t("evOrganizer"))}</dt><dd>${trH(ev, "organizer")}</dd></div>`);
        const meetup = ev.meetupNote ? `<p class="event-meetup"><strong>${esc(t("evMeetup"))}</strong>${trH(ev, "meetupNote")}</p>` : "";
        const share = `<a class="btn btn-sm" href="${BASE}events/${esc(ev.slug)}"${zhAttr(FOREIGN)} data-event-share>${esc(t("evShare"))}${zhNote(FOREIGN)}<span class="sr-only">${esc(t("srSep"))}${trH(ev, "title")}</span></a>`;
        const p = dp(d);
        return `<article class="panel-card event-card" id="event-${esc(ev.slug)}" data-event-date="${esc(ev.date)}"><div class="event-date-box" aria-hidden="true"><span class="event-date-month">${esc(t("boxMonth", p))}</span><span class="event-date-day">${pad2(d.getDate())}</span><span class="event-date-week">${esc(t("boxWeek", p))}</span></div><div class="event-body"><div class="card-top"><span class="${stCls}">${esc(label(ev.status))}</span><span class="chip">${esc(label(ev.category))}</span>${relBadge(ev)}</div><h3>${trH(ev, "title")}</h3><dl class="event-meta">${metaRows.join("")}</dl><p>${trH(ev, "summary")}</p>${meetup}<div class="card-actions">${actionsOf(ev)}${share}</div></div></article>`;
      };

      let activeStatus = "";
      let selectedDate = "";
      let viewYear = todayMid.getFullYear();
      let viewMonth = todayMid.getMonth();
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
          const order = ["擺攤駐點", "確定出席", "預計前往", "講者／志工", "非實體活動"];
          const statuses = [...new Set(list.map((ev) => ev.status))].sort((x, y) => (order.indexOf(x) + 99) % 99 - (order.indexOf(y) + 99) % 99);
          if (statuses.length > 1) {
            filterEl.innerHTML = [""].concat(statuses).map((s) => `<button type="button" class="tag" data-cat="${esc(s)}">${s ? esc(label(s)) : esc(t("all"))}</button>`).join("");
            filterEl.addEventListener("click", (e) => {
              const b = e.target.closest("button");
              if (!b) return;
              activeStatus = b.dataset.cat;
              selectedDate = "";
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
              renderCal(activeStatus ? list.filter((ev) => ev.status === activeStatus) : list);
              announce(t("announceCalMove", { date: monthTitle() }));
              return;
            }
            if (e.target.closest("[data-cal-today]")) {
              viewYear = todayMid.getFullYear();
              viewMonth = todayMid.getMonth();
              renderCal(activeStatus ? list.filter((ev) => ev.status === activeStatus) : list);
              announce(t("announceCalBack", { date: monthTitle() }));
              return;
            }
            const dayBtn = e.target.closest("[data-cal-date]");
            if (dayBtn) {
              const iso = dayBtn.dataset.calDate;
              selectedDate = selectedDate === iso ? "" : iso;
              render(true);
            }
          });
        }

        if (clearDateBtn && !clearDateBtn.dataset.bound) {
          clearDateBtn.dataset.bound = "1";
          clearDateBtn.addEventListener("click", () => {
            selectedDate = "";
            render(true);
          });
        }

        const showTarget = () => {
          const ev = list.find((x) => location.hash === `#event-${x.slug}`);
          if (!ev) return;
          activeStatus = "";
          selectedDate = "";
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
        }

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

    /* ---------- 媒體與邀約頁：一鍵複製公開簡介 ---------- */
    document.querySelectorAll("[data-copy-target]").forEach((copyBtn) => {
      if (!navigator.clipboard) return;
      copyBtn.hidden = false;
      const orig = copyBtn.textContent;
      copyBtn.addEventListener("click", () => {
        const target = document.getElementById(copyBtn.dataset.copyTarget);
        if (!target) return;
        navigator.clipboard.writeText(target.textContent.trim()).then(() => {
          copyBtn.textContent = t("copied");
          announce(t("announceCopiedBio"));
          setTimeout(() => { copyBtn.textContent = orig; }, 2000);
        }).catch(() => {});
      });
    });

    /* ---------- 經歷頁：依年份分組的時間軸，可依類別篩選 ---------- */
    const tlEl = document.querySelector("[data-timeline]");
    if (tlEl) {
      const filterEl = document.querySelector("[data-timeline-filter]");
      let active = "";
      const runTl = () => fetch(BASE + "data/timeline.json").then((r) => r.json()).then((list) => {
        list.sort((a, b) => (a.date < b.date ? 1 : -1));
        const render = (byUser) => {
          const shown = active ? list.filter((i) => i.category === active) : list;
          const years = [...new Set(shown.map((i) => i.date.slice(0, 4)))];
          tlEl.innerHTML = years.map((y) => `<h2 class="tl-year">${y}</h2><ol class="tl-list">` +
            shown.filter((i) => i.date.startsWith(y)).map((i) => `<li class="tl-item">
              <div class="tl-meta"><span>${esc(i.display)}</span><span class="chip">${esc(label(i.category))}</span></div>
              <div class="tl-title">${/^https:\/\//.test(i.url || "") ? `<a href="${esc(i.url)}" target="_blank" rel="noopener">${trH(i, "title")}${ext()}</a>` : trH(i, "title")}</div>
              ${i.role ? `<div class="tl-role">${trH(i, "role")}</div>` : ""}
            </li>`).join("") + "</ol>").join("") || `<p class="empty">${esc(t("noMatchTimeline"))}</p>`;
          filterEl && filterEl.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.cat === active)));
          if (byUser) announce(shown.length ? t("announceTimeline", { n: shown.length }) : t("announceNoTimeline"));
        };
        if (filterEl) {
          const order = ["社會倡議", "政策參與", "社會服務", "研習", "研究", "組織參與"];
          const cats = [...new Set(list.map((i) => i.category))].sort((x, y) => (order.indexOf(x) + 99) % 99 - (order.indexOf(y) + 99) % 99);
          filterEl.innerHTML = [""].concat(cats).map((c) => `<button type="button" class="tag" data-cat="${esc(c)}">${c ? esc(label(c)) : esc(t("all"))}</button>`).join("");
          filterEl.addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; active = b.dataset.cat; render(true); });
        }
        render();
      }).catch(() => renderError(tlEl, "whatTimeline", runTl));
      runTl();
    }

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
      loadArticles().then((list) => {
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
        nf.querySelector("[data-404-list]").innerHTML = shown.map(card).join("");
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
