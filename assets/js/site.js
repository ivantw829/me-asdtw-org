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
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  /* ---------- 深色模式 ---------- */
  const root = document.documentElement;
  const getStored = () => { try { return localStorage.getItem("theme"); } catch (e) { return null; } };
  const setStored = (v) => { try { localStorage.setItem("theme", v); } catch (e) {} };
  const stored = getStored();
  if (stored) root.setAttribute("data-theme", stored);
  const isDark = () => root.getAttribute("data-theme") === "dark" ||
    (!root.getAttribute("data-theme") && matchMedia("(prefers-color-scheme: dark)").matches);

  const btn = document.querySelector("[data-site-header] .theme-toggle");
  if (btn) {
    const paint = () => btn.setAttribute("aria-pressed", String(isDark()));
    paint();
    btn.addEventListener("click", () => {
      const next = isDark() ? "light" : "dark";
      root.setAttribute("data-theme", next); setStored(next); paint();
      const g = document.querySelector("iframe.giscus-frame");
      if (g) g.contentWindow.postMessage({ giscus: { setConfig: { theme: next === "dark" ? "dark" : "light" } } }, "https://giscus.app");
    });
  }

  document.querySelectorAll("[data-site-footer] [data-year]").forEach((el) => { el.textContent = new Date().getFullYear(); });

  /* ---------- 無障礙輔助（常駐 live region 與橫向捲動鍵盤支援） ---------- */
  let status;
  if (document.querySelector("[data-article-list], [data-timeline], [data-project-list], [data-advocacy-list], [data-events-list], [data-copy-target]")) {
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

  const renderError = (el, what, retry) => {
    const dev = location.protocol === "file:";
    el.innerHTML = `<div class="empty empty--error" role="alert"><p>${esc(what)}載入失敗。${dev ? "你似乎是直接開啟檔案，請改用 <code>python3 -m http.server</code> 預覽。" : "請檢查網路連線後再試一次。"}</p><button type="button" class="btn" data-retry>重新載入</button></div>`;
    el.querySelector("[data-retry]").addEventListener("click", () => { el.innerHTML = ""; retry(); });
  };

  /* ---------- 文章資料與卡片（結構與 build-static.py 完全相同） ---------- */
  const fmtDate = (iso) => { const [y, m, d] = iso.split("-"); return `${y} 年 ${+m} 月 ${+d} 日`; };
  const extMark = ' <span aria-hidden="true">↗</span><span class="sr-only">（另開新視窗）</span>';
  let cache;
  const loadArticles = () => cache || (cache = fetch(BASE + "data/articles.json")
    .then((r) => r.json())
    .then((list) => list.filter((a) => !a.draft).sort((a, b) => (a.date < b.date ? 1 : -1))));

  const card = (a) => `<article class="card">
    ${a.cover && !a.adult ? `<img class="card-cover" src="${BASE}${esc(a.cover)}" alt="" aria-hidden="true" loading="lazy">` : ""}
    <div class="meta">${fmtDate(a.date)}${a.readingTime ? ` · 約 ${a.readingTime} 分鐘` : ""}${a.externalSite ? ` · ${esc(a.externalSite)}` : ""}</div>
    <h3>${a.externalUrl ? `<a href="${esc(a.externalUrl)}" target="_blank" rel="noopener">${esc(a.title)}${extMark}</a>` : `<a href="${BASE}articles/${esc(a.slug)}.html">${esc(a.title)}</a>`}</h3>
    <p>${a.adult ? "此文章含成人內容，需年滿 18 歲才能閱讀。" : esc(a.summary || "")}</p>
    <div class="chips">${a.adult ? '<span class="tag tag-adult">18+</span>' : ""}${a.category ? `<a class="tag" href="${BASE}articles.html?category=${encodeURIComponent(a.category)}">${esc(a.category)}</a>` : ""}</div>
  </article>`;

  // 首頁：最新文章
  const latest = document.querySelector("[data-latest-articles]");
  if (latest) {
    const run = () => loadArticles().then((list) => {
      latest.innerHTML = list.length ? list.slice(0, 3).map(card).join("") : '<p class="empty">還沒有文章，敬請期待。</p>';
    }).catch(() => { cache = null; renderError(latest, "文章清單", run); });
    run();
  }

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
            const hay = [a.title, a.adult ? "" : a.summary, a.category, a.externalSite, ...(a.tags || [])].filter(Boolean).join(" ").toLowerCase();
            if (!hay.includes(q)) return false;
          }
          return true;
        });
        listEl.innerHTML = shown.length ? shown.map(card).join("") : '<div class="empty"><p>目前沒有符合條件的文章。</p><button type="button" class="btn" data-clear>清除篩選與搜尋</button></div>';
        const clear = listEl.querySelector("[data-clear]");
        if (clear) clear.addEventListener("click", () => {
          active = ""; activeTag = ""; query = "";
          if (searchInput) searchInput.value = "";
          syncUrl(); render(true); focusAll();
        });
        filterEl && filterEl.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(!b.dataset.tagchip && (b.dataset.cat || "") === active && !activeTag)));
        const old = filterEl && filterEl.querySelector("[data-tagchip]");
        if (old) old.remove();
        if (filterEl && activeTag) filterEl.insertAdjacentHTML("beforeend", `<button type="button" class="tag" data-tagchip="1" aria-pressed="true">標籤：${esc(activeTag)} <span aria-hidden="true">✕</span></button>`);
        if (byUser) announce(shown.length ? `顯示 ${shown.length} 篇文章` : "目前沒有符合條件的文章");
      };

      if (filterEl) {
        const order = ["心得分享", "技術教學", "Podcast"];
        const cats = [...new Set(list.map((a) => a.category).filter(Boolean))].sort((x, y) => (order.indexOf(x) + 99) % 99 - (order.indexOf(y) + 99) % 99);
        filterEl.innerHTML = [""].concat(cats).map((t) => `<button type="button" class="tag" data-cat="${esc(t)}">${t ? esc(t) : "全部"}</button>`).join("");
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
          const t = u.searchParams.get("tag");
          if (!t) return;
          e.preventDefault();
          active = ""; activeTag = t;
          tagDrawer.open = false;
          syncUrl(); render(true);
          const chip = filterEl && filterEl.querySelector("[data-tagchip]");
          if (chip) chip.focus();
        });
      }
      render();
    }).catch(() => { cache = null; renderError(listEl, "文章清單", run); });
    run();
  }

  /* ---------- 專案與作品頁：分類篩選 ---------- */
  const actionBtn = (l) => {
    const cls = l.primary ? "btn btn-sm btn-primary" : "btn btn-sm";
    return l.path
      ? `<a class="${cls}" href="${BASE}${esc(l.path)}">${esc(l.label)}</a>`
      : `<a class="${cls}" href="${esc(l.url)}" target="_blank" rel="noopener">${esc(l.label)}${extMark}</a>`;
  };

  const projEl = document.querySelector("[data-project-list]");
  if (projEl) {
    const filterEl = document.querySelector("[data-project-filter]");
    let active = "";
    const projectCard = (p) => {
      const actions = (p.links || []).map(actionBtn).join("");
      return `<article class="panel-card"><div class="card-top"><span class="chip chip-neutral">${esc(p.category)}</span>${p.highlight ? `<span class="chip chip-hot">${esc(p.highlight)}</span>` : ""}${(p.badges || []).map((b) => `<span class="chip">${esc(b)}</span>`).join("")}</div><h3>${esc(p.title)}</h3><p>${esc(p.summary)}</p>${actions ? `<div class="card-actions">${actions}</div>` : ""}</article>`;
    };
    const runProj = () => fetch(BASE + "data/projects.json").then((r) => r.json()).then((list) => {
      const render = (byUser) => {
        const shown = active ? list.filter((p) => p.category === active) : list;
        projEl.innerHTML = shown.length ? shown.map(projectCard).join("") : '<p class="empty">目前沒有符合的作品。</p>';
        filterEl && filterEl.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.cat === active)));
        if (byUser) announce(shown.length ? `共 ${shown.length} 項作品` : "目前沒有符合的作品");
      };
      if (filterEl) {
        const order = ["開源工具", "社群與機器人", "網站建置"];
        const cats = [...new Set(list.map((p) => p.category))].sort((x, y) => (order.indexOf(x) + 99) % 99 - (order.indexOf(y) + 99) % 99);
        filterEl.innerHTML = [""].concat(cats).map((c) => `<button type="button" class="tag" data-cat="${esc(c)}">${c ? esc(c) : "全部"}</button>`).join("");
        filterEl.addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; active = b.dataset.cat; render(true); });
      }
      render();
    }).catch(() => renderError(projEl, "專案清單", runProj));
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
      return `<article class="panel-card"><div class="card-top"><span class="${stCls}">${esc(it.status)}</span><span class="chip">${esc(it.topic)}</span><span class="card-date">更新：${esc(upd)}</span></div><h3>${esc(it.title)}</h3><p>${esc(it.summary)}</p><ul class="milestone-list">${(it.milestones || []).map((m) => `<li>${esc(m)}</li>`).join("")}</ul><div class="card-actions">${(it.links || []).map(actionBtn).join("")}</div></article>`;
    };
    const runAdv = () => fetch(BASE + "data/advocacy.json").then((r) => r.json()).then((list) => {
      const render = (byUser) => {
        const shown = active ? list.filter((i) => i.status === active) : list;
        advEl.innerHTML = shown.length ? shown.map(advocacyCard).join("") : '<p class="empty">目前沒有符合的議題。</p>';
        filterEl && filterEl.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.cat === active)));
        if (byUser) announce(shown.length ? `共 ${shown.length} 項倡議議題` : "目前沒有符合的議題");
      };
      if (filterEl) {
        const order = ["附議進行中", "政策研商", "持續倡議"];
        const cats = [...new Set(list.map((i) => i.status))].sort((x, y) => (order.indexOf(x) + 99) % 99 - (order.indexOf(y) + 99) % 99);
        filterEl.innerHTML = [""].concat(cats).map((c) => `<button type="button" class="tag" data-cat="${esc(c)}">${c ? esc(c) : "全部"}</button>`).join("");
        filterEl.addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; active = b.dataset.cat; render(true); });
      }
      render();
    }).catch(() => renderError(advEl, "倡議清單", runAdv));
    runAdv();
  }

  /* ---------- 公開行程頁：互動月曆、狀態篩選與單場 .ics 下載 ---------- */
  const evEl = document.querySelector("[data-events-list]");
  if (evEl) {
    const calEl = document.querySelector("[data-events-calendar]");
    const filterEl = document.querySelector("[data-events-filter]");
    const headingEl = document.querySelector("[data-events-heading]");
    const clearDateBtn = document.querySelector("[data-events-clear-date]");
    const pastWrap = document.querySelector("[data-events-past]");
    const pastLabel = document.querySelector("[data-events-past-label]");
    const pastListEl = document.querySelector("[data-events-past-list]");
    const copyIcsBtn = document.querySelector("[data-copy-ics]");

    if (copyIcsBtn && navigator.clipboard) {
      copyIcsBtn.hidden = false;
      const orig = copyIcsBtn.textContent;
      copyIcsBtn.addEventListener("click", () => {
        const icsUrl = new URL("events.ics", BASE).href;
        navigator.clipboard.writeText(icsUrl).then(() => {
          copyIcsBtn.textContent = "已複製 ✓";
          announce("已複製公開行事曆訂閱網址");
          setTimeout(() => { copyIcsBtn.textContent = orig; }, 2000);
        }).catch(() => {});
      });
    }

    const WD = ["日", "一", "二", "三", "四", "五", "六"];
    const pad2 = (n) => String(n).padStart(2, "0");
    const parseIso = (iso) => { const [y, m, d] = iso.split("-").map(Number); return new Date(y, m - 1, d); };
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

    const fmtEventTime = (ev) => {
      const d = parseIso(ev.date);
      let base = `${d.getFullYear()} 年 ${d.getMonth() + 1} 月 ${d.getDate()} 日（${WD[d.getDay()]}）`;
      if (ev.endDate && ev.endDate !== ev.date) {
        const ed = parseIso(ev.endDate);
        base += ed.getFullYear() === d.getFullYear()
          ? `–${ed.getMonth() + 1} 月 ${ed.getDate()} 日（${WD[ed.getDay()]}）`
          : `–${ed.getFullYear()} 年 ${ed.getMonth() + 1} 月 ${ed.getDate()} 日（${WD[ed.getDay()]}）`;
      }
      if (ev.timeNote) return `${base}${ev.timeNote}`;
      if (ev.startTime && ev.endTime) return `${base}${ev.startTime}–${ev.endTime}`;
      if (ev.startTime) return `${base}${ev.startTime} 開始`;
      return base;
    };

    const gcalDates = (ev) => {
      const dStart = ev.date.replace(/-/g, "");
      const dEndIso = ev.endDate || ev.date;
      if (ev.startTime) {
        const [sh, sm] = ev.startTime.split(":");
        const start = `${dStart}T${sh}${sm}00`;
        let end;
        if (ev.endTime) {
          const [eh, em] = ev.endTime.split(":");
          end = `${dEndIso.replace(/-/g, "")}T${eh}${em}00`;
        } else {
          const dt = parseIso(dEndIso);
          dt.setHours(Number(sh) + 2, Number(sm), 0, 0);
          end = `${dt.getFullYear()}${pad2(dt.getMonth() + 1)}${pad2(dt.getDate())}T${pad2(dt.getHours())}${pad2(dt.getMinutes())}00`;
        }
        return `${start}/${end}`;
      }
      const next = parseIso(dEndIso);
      next.setDate(next.getDate() + 1);
      return `${dStart}/${toIso(next).replace(/-/g, "")}`;
    };

    const gcalUrl = (ev) => {
      const parts = [ev.summary];
      if (ev.meetupNote) parts.push(`現場交流：${ev.meetupNote}`);
      parts.push(`行程頁：${new URL("events.html#event-" + ev.slug, BASE).href}`);
      const p = new URLSearchParams({
        action: "TEMPLATE",
        text: ev.title,
        dates: gcalDates(ev),
        ctz: "Asia/Taipei",
        location: ev.location,
        details: parts.join("\n\n"),
      });
      return "https://calendar.google.com/calendar/render?" + p.toString();
    };

    const icsEsc = (s) => String(s).replace(/\\/g, "\\\\").replace(/;/g, "\\;").replace(/,/g, "\\,").replace(/\n/g, "\\n");
    const makeSingleIcs = (ev) => {
      const host = location.hostname || "me.asdtw.org";
      const dStart = ev.date.replace(/-/g, "");
      const dEndIso = ev.endDate || ev.date;
      const desc = [`出席狀態：${ev.status}`, ev.summary];
      if (ev.timeNote) desc.splice(1, 0, `時間備註：${ev.timeNote}`);
      if (ev.meetupNote) desc.push(`現場交流：${ev.meetupNote}`);
      const url = new URL("events.html#event-" + ev.slug, BASE).href;
      desc.push(`行程頁：${url}`);
      const lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        `PRODID:-//${host}//Events//ZH-TW`,
        "CALSCALE:GREGORIAN",
        "BEGIN:VTIMEZONE",
        "TZID:Asia/Taipei",
        "BEGIN:STANDARD",
        "TZOFFSETFROM:+0800",
        "TZOFFSETTO:+0800",
        "TZNAME:CST",
        "DTSTART:19700101T000000",
        "END:STANDARD",
        "END:VTIMEZONE",
        "BEGIN:VEVENT",
        `UID:${ev.slug}@${host}`,
        `DTSTAMP:${dStart}T000000Z`,
      ];
      if (ev.startTime) {
        const [sh, sm] = ev.startTime.split(":");
        lines.push(`DTSTART;TZID=Asia/Taipei:${dStart}T${sh}${sm}00`);
        if (ev.endTime) {
          const [eh, em] = ev.endTime.split(":");
          lines.push(`DTEND;TZID=Asia/Taipei:${dEndIso.replace(/-/g, "")}T${eh}${em}00`);
        } else {
          const dt = parseIso(dEndIso);
          dt.setHours(Number(sh) + 2, Number(sm), 0, 0);
          lines.push(`DTEND;TZID=Asia/Taipei:${dt.getFullYear()}${pad2(dt.getMonth() + 1)}${pad2(dt.getDate())}T${pad2(dt.getHours())}${pad2(dt.getMinutes())}00`);
        }
      } else {
        const next = parseIso(dEndIso);
        next.setDate(next.getDate() + 1);
        lines.push(`DTSTART;VALUE=DATE:${dStart}`);
        lines.push(`DTEND;VALUE=DATE:${toIso(next).replace(/-/g, "")}`);
      }
      lines.push(
        `SUMMARY:${icsEsc(ev.title)}`,
        `LOCATION:${icsEsc(ev.location)}`,
        `DESCRIPTION:${icsEsc(desc.join("\n"))}`,
        `URL:${url}`,
        "END:VEVENT",
        "END:VCALENDAR"
      );
      return lines.join("\r\n") + "\r\n";
    };

    const relBadge = (ev) => {
      const start = parseIso(ev.date);
      const end = parseIso(ev.endDate || ev.date);
      if (end < todayMid) return '<span class="card-date">已結束</span>';
      if (start <= todayMid && todayMid <= end) return '<span class="card-date is-soon">進行中／今天</span>';
      const diff = Math.round((start - todayMid) / 864e5);
      if (diff === 1) return '<span class="card-date is-soon">明天</span>';
      if (diff <= 14) return `<span class="card-date is-soon">${diff} 天後</span>`;
      return `<span class="card-date">${start.getFullYear()}/${pad2(start.getMonth() + 1)}/${pad2(start.getDate())}（${WD[start.getDay()]}）</span>`;
    };

    const eventCard = (ev) => {
      const d = parseIso(ev.date);
      const w = WD[d.getDay()];
      const stCls = ev.status === "擺攤駐點" || ev.status === "確定出席" ? "chip chip-hot" : (ev.status === "講者／志工" ? "chip chip-teal" : "chip");
      const metaRows = [
        `<div><dt>時間</dt><dd>${esc(fmtEventTime(ev))}</dd></div>`,
        `<div><dt>地點</dt><dd>${esc(ev.location)}</dd></div>`,
      ];
      if (ev.organizer) metaRows.push(`<div><dt>主辦</dt><dd>${esc(ev.organizer)}</dd></div>`);
      const meetup = ev.meetupNote ? `<p class="event-meetup"><strong>現場交流：</strong>${esc(ev.meetupNote)}</p>` : "";
      const actions = (ev.links || []).map(actionBtn).join("");
      const gcal = `<a class="btn btn-sm" href="${esc(gcalUrl(ev))}" target="_blank" rel="noopener">加入 Google 日曆${extMark}</a>`;
      const icsBtn = `<button type="button" class="btn btn-sm" data-event-ics="${esc(ev.slug)}">下載 .ics</button>`;
      return `<article class="panel-card event-card" id="event-${esc(ev.slug)}" data-event-date="${esc(ev.date)}"><div class="event-date-box" aria-hidden="true"><span class="event-date-month">${d.getMonth() + 1} 月</span><span class="event-date-day">${pad2(d.getDate())}</span><span class="event-date-week">週${w}</span></div><div class="event-body"><div class="card-top"><span class="${stCls}">${esc(ev.status)}</span><span class="chip">${esc(ev.category)}</span>${relBadge(ev)}</div><h3>${esc(ev.title)}</h3><dl class="event-meta">${metaRows.join("")}</dl><p>${esc(ev.summary)}</p>${meetup}<div class="card-actions">${actions}${gcal}${icsBtn}</div></div></article>`;
    };

    let activeStatus = "";
    let selectedDate = "";
    let viewYear = todayMid.getFullYear();
    let viewMonth = todayMid.getMonth();

    const runEvents = () => fetch(BASE + "data/events.json").then((r) => r.json()).then((list) => {
      const bySlug = Object.fromEntries(list.map((ev) => [ev.slug, ev]));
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
            const titles = evs.map((e) => e.title).join("、");
            cells.push(`<button type="button" class="cal-cell cal-day has-event${isToday ? " is-today" : ""}${isSel ? " is-selected" : ""}" data-cal-date="${iso}" aria-pressed="${isSel}" aria-label="${viewYear} 年 ${viewMonth + 1} 月 ${day} 日，${evs.length} 場活動：${esc(titles)}" title="${esc(titles)}"><span>${day}</span><span class="cal-dot" aria-hidden="true"></span></button>`);
          } else {
            cells.push(`<span class="cal-cell cal-day${isToday ? " is-today" : ""}"${isToday ? ' aria-label="今天"' : ""}>${day}</span>`);
          }
        }
        const isCurrentMonth = viewYear === todayMid.getFullYear() && viewMonth === todayMid.getMonth();
        calEl.innerHTML = `<div class="cal-head">
          <button type="button" class="cal-nav" data-cal-dir="-1" aria-label="上個月">‹</button>
          <p class="cal-title">${viewYear} 年 ${viewMonth + 1} 月</p>
          <button type="button" class="cal-nav" data-cal-dir="1" aria-label="下個月">›</button>
        </div>
        <div class="cal-weekdays" aria-hidden="true">${WD.map((w) => `<span>${w}</span>`).join("")}</div>
        <div class="cal-grid">${cells.join("")}</div>
        <div class="cal-foot">
          <span class="cal-legend"><span class="cal-legend-dot" aria-hidden="true"></span>有公開活動（點擊篩選）</span>
          ${isCurrentMonth ? "" : '<button type="button" class="cal-today-btn" data-cal-today>回到本月</button>'}
        </div>`;
      };

      const render = (byUser) => {
        const filtered = activeStatus ? list.filter((ev) => ev.status === activeStatus) : list;
        renderCal(filtered);

        if (selectedDate) {
          const d = parseIso(selectedDate);
          const matched = filtered.filter((ev) => expandDates(ev).includes(selectedDate))
            .sort((a, b) => (a.startTime || "").localeCompare(b.startTime || ""));
          if (headingEl) headingEl.textContent = `${d.getFullYear()} 年 ${d.getMonth() + 1} 月 ${d.getDate()} 日（${WD[d.getDay()]}）的活動`;
          if (clearDateBtn) clearDateBtn.hidden = false;
          evEl.innerHTML = matched.length ? matched.map(eventCard).join("") : '<p class="empty">這一天沒有符合條件的公開活動。</p>';
          if (pastWrap) pastWrap.hidden = true;
          if (byUser) announce(matched.length ? `${d.getMonth() + 1} 月 ${d.getDate()} 日有 ${matched.length} 場公開活動` : "這一天沒有符合條件的公開活動");
        } else {
          const upcoming = filtered.filter((ev) => (ev.endDate || ev.date) >= todayIso)
            .sort((a, b) => (a.date + (a.startTime || "")).localeCompare(b.date + (b.startTime || "")));
          const past = filtered.filter((ev) => (ev.endDate || ev.date) < todayIso)
            .sort((a, b) => (b.date + (b.startTime || "")).localeCompare(a.date + (a.startTime || "")));
          if (headingEl) headingEl.textContent = activeStatus ? `近期活動：${activeStatus}` : "近期公開活動";
          if (clearDateBtn) clearDateBtn.hidden = true;
          evEl.innerHTML = upcoming.length
            ? upcoming.map(eventCard).join("")
            : '<p class="empty">目前沒有排定的公開線下活動，歡迎先追蹤 Threads 或 Instagram 接收最新動態！</p>';
          if (pastWrap && pastListEl) {
            if (past.length) {
              pastWrap.hidden = false;
              if (pastLabel) pastLabel.textContent = `已結束的公開行程（${past.length} 場）`;
              pastListEl.innerHTML = past.map(eventCard).join("");
            } else {
              pastWrap.hidden = true;
              pastListEl.innerHTML = "";
            }
          }
          if (byUser) announce(upcoming.length ? `目前顯示 ${upcoming.length} 場近期公開活動` : "目前沒有符合條件的近期公開活動");
        }

        filterEl && filterEl.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.cat === activeStatus)));
      };

      if (filterEl) {
        const order = ["擺攤駐點", "確定出席", "預計前往", "講者／志工"];
        const statuses = [...new Set(list.map((ev) => ev.status))].sort((x, y) => (order.indexOf(x) + 99) % 99 - (order.indexOf(y) + 99) % 99);
        if (statuses.length > 1) {
          filterEl.innerHTML = [""].concat(statuses).map((s) => `<button type="button" class="tag" data-cat="${esc(s)}">${s ? esc(s) : "全部"}</button>`).join("");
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
            announce(`月曆切換到 ${viewYear} 年 ${viewMonth + 1} 月`);
            return;
          }
          if (e.target.closest("[data-cal-today]")) {
            viewYear = todayMid.getFullYear();
            viewMonth = todayMid.getMonth();
            renderCal(activeStatus ? list.filter((ev) => ev.status === activeStatus) : list);
            announce(`月曆回到 ${viewYear} 年 ${viewMonth + 1} 月`);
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

      const handleIcsClick = (e) => {
        const b = e.target.closest("[data-event-ics]");
        if (!b) return;
        const ev = bySlug[b.dataset.eventIcs];
        if (!ev) return;
        const blob = new Blob([makeSingleIcs(ev)], { type: "text/calendar;charset=utf-8" });
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `${ev.slug}.ics`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        announce(`已下載「${ev.title}」的行事曆檔案`);
      };
      evEl.addEventListener("click", handleIcsClick);
      if (pastListEl) pastListEl.addEventListener("click", handleIcsClick);

      render();
    }).catch(() => renderError(evEl, "行程清單", runEvents));
    runEvents();
  }

  /* ---------- 媒體與邀約頁：一鍵複製公開簡介 ---------- */
  document.querySelectorAll("[data-copy-target]").forEach((copyBtn) => {
    if (!navigator.clipboard) return;
    copyBtn.hidden = false;
    const orig = copyBtn.textContent;
    copyBtn.addEventListener("click", () => {
      const target = document.getElementById(copyBtn.dataset.copyTarget);
      if (!target) return;
      navigator.clipboard.writeText(target.textContent.trim()).then(() => {
        copyBtn.textContent = "已複製 ✓";
        announce("已複製簡介文字到剪貼簿");
        setTimeout(() => { copyBtn.textContent = orig; }, 2000);
      }).catch(() => {});
    });
  });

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
      loadComments();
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
      dlg.querySelector("[data-no]").addEventListener("click", () => { location.replace(BASE + "index.html"); });
      dlg.showModal();
      dlg.querySelector("[data-no]").focus();
    }
  } else {
    loadComments();
  }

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
            <div class="tl-meta"><span>${esc(i.display)}</span><span class="chip">${esc(i.category)}</span></div>
            <div class="tl-title">${/^https:\/\//.test(i.url || "") ? `<a href="${esc(i.url)}" target="_blank" rel="noopener">${esc(i.title)}${extMark}</a>` : esc(i.title)}</div>
            ${i.role ? `<div class="tl-role">${esc(i.role)}</div>` : ""}
          </li>`).join("") + "</ol>").join("") || '<p class="empty">沒有符合的項目。</p>';
        filterEl && filterEl.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.cat === active)));
        if (byUser) announce(shown.length ? `共 ${shown.length} 筆經歷` : "沒有符合的項目");
      };
      if (filterEl) {
        const order = ["社會倡議", "政策參與", "社會服務", "研習", "研究", "組織參與"];
        const cats = [...new Set(list.map((i) => i.category))].sort((x, y) => (order.indexOf(x) + 99) % 99 - (order.indexOf(y) + 99) % 99);
        filterEl.innerHTML = [""].concat(cats).map((c) => `<button type="button" class="tag" data-cat="${esc(c)}">${c ? esc(c) : "全部"}</button>`).join("");
        filterEl.addEventListener("click", (e) => { const b = e.target.closest("button"); if (!b) return; active = b.dataset.cat; render(true); });
      }
      render();
    }).catch(() => renderError(tlEl, "時間軸", runTl));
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
      if (lead) lead.textContent = "這篇文章可能已經改名或下架了。";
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
      nf.querySelector("[data-404-suggest-title]").textContent = hits.length ? "你是不是要找" : "最新文章";
      nf.querySelector("[data-404-list]").innerHTML = shown.map(card).join("");
      nf.hidden = false;
    }).catch(() => {});
  }

  document.querySelectorAll("[data-email]").forEach((el) => {
    const t = el.querySelector("[data-email-text]");
    if (SITE.email) { el.href = "mailto:" + SITE.email; if (t) t.textContent = SITE.email; }
    else { el.removeAttribute("href"); if (t) t.textContent = "（尚未設定）"; }
  });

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
