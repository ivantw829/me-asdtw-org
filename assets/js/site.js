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
  if (document.querySelector("[data-article-list], [data-timeline], [data-project-list], [data-advocacy-list], [data-copy-target]")) {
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
})();
