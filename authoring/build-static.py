#!/usr/bin/env python3
"""把「不需要 JS 也該看得到」的共用區塊與清單靜態寫進 HTML，讓爬蟲、閱讀模式、Freego 無障礙掃描與不執行 JS 的讀者都看得到完整內容。

1. 頁首、語言切換、次導覽與頁尾：
   - 每個根目錄頁面、en/*.html、ja/*.html 與 articles/*.html 的 <header data-site-header>…</header>、
     <footer data-site-footer>…</footer> 依 authoring/site.json 與 data/i18n.json 重寫（主導覽、語言切換、
     多欄頁尾網站地圖、社群連結、友站、聲明）。
   - 屬於群組頁面的 <nav data-site-subnav …>…</nav> 依 authoring/site.json 的 subnavs 重寫。
   - 三語都有的頁面在 <head> 寫入 <!--hreflang:start-->…<!--hreflang:end-->（互相對應的 hreflang）。
   - 各寫成單行，讓 merge-main.py 能從衝突區塊辨認出它們是產物。
2. 靜態預渲染清單（<!--lists:start--> … <!--lists:end-->），三種語言各一份：
   - index.html（最新 3 篇文章）
   - articles.html（全部文章卡片 + <!--tags:start-->…<!--tags:end--> 全部主題標籤索引）
   - timeline.html（完整經歷時間軸）
   - projects.html（完整專案與作品卡片）
   - advocacy.html（完整倡議議題追蹤卡片）
   - events.html（公開行程卡片）
   卡片結構與 assets/js/site.js 完全一致：JS 載入後接手篩選與搜尋，畫面不會跳動。
3. 上一篇／下一篇：articles/*.html 的 data-article-nav 元素（僅限本站全文文章）。
4. 公開行程：events.ics 與 events/<slug>.html（只有中文）。
5. 搬到別的網站的文章（articles.json 的 moved: true）：在舊網址 articles/<slug>.html 放轉址頁。

用法：python3 authoring/build-static.py [--check]   （--check 只檢查是否最新，過期回傳 1）
"""
from __future__ import annotations
from collections import Counter
import datetime as dt
import hashlib
import json
import os
import pathlib
import re
import sys
import urllib.parse

from siteurl import article_pages, clean, moved_articles
from i18n import (ZH, LANGS, PREFIX, esc, lang_of, t, label, ml, ml_html, zh_span, tr, tr_html,
                  date_parts, fmt_date)

ROOT = pathlib.Path(__file__).resolve().parent.parent
START, END = "<!--lists:start-->", "<!--lists:end-->"
TSTART, TEND = "<!--tags:start-->", "<!--tags:end-->"
HSTART, HEND = "<!--hreflang:start-->", "<!--hreflang:end-->"
ASTART, AEND = "<!--alert:start-->", "<!--alert:end-->"
ALERT_RE = re.compile(r"\n?[ \t]*" + re.escape(ASTART) + r".*?" + re.escape(AEND), re.S)
HEADER_RE = re.compile(r"<header\b[^>]*\bdata-site-header\b[^>]*>.*?</header>", re.S)
SUBNAV_RE = re.compile(r"<nav\b[^>]*\bdata-site-subnav\b[^>]*>.*?</nav>", re.S)
FOOTER_RE = re.compile(r"<footer\b[^>]*\bdata-site-footer\b[^>]*>.*?</footer>", re.S)
NAV_RE = re.compile(r"<(nav|div)\b[^>]*\bdata-article-nav\b[^>]*>.*?</\1>", re.S)
HREFLANG_RE = re.compile(re.escape(HSTART) + r".*?" + re.escape(HEND), re.S)
FEED_LINK_RE = re.compile(r'^([ \t]*)(<link rel="alternate" type="application/atom\+xml")', re.M)


class Ctx:
    """一個輸出頁面的語言與相對路徑。lbase：到同語言根目錄；rbase：到網站根目錄。"""

    def __init__(self, lang: str, lbase: str, rbase: str):
        self.lang, self.lbase, self.rbase = lang, lbase, rbase

    @property
    def foreign(self) -> bool:
        return self.lang != ZH

    def href(self, path: str) -> tuple[str, bool]:
        """站內 path（檔名）→ (連結, 是否為只有中文的頁面)。根目錄頁面連到同語言版本。"""
        p = re.split(r"[?#]", path)[0]
        localized = "/" not in p and p.endswith(".html") and p != "404.html"
        zh_only = self.foreign and (p.startswith("articles/") or p.startswith("events/"))
        return clean((self.lbase if localized else self.rbase) + path), zh_only

    def zh_attr(self, zh_only: bool) -> str:
        return f' hreflang="{ZH}"' if zh_only else ""

    def zh_note(self, zh_only: bool) -> str:
        return f'<span class="lang-note">{esc(t(self.lang, "inChinese"))}</span>' if zh_only else ""

    def ext(self) -> str:
        return f' <span aria-hidden="true">↗</span><span class="sr-only">{esc(t(self.lang, "newWindow"))}</span>'


# ---------- 頁首／語言切換／次導覽／頁尾 ----------

def link(item: dict, c: Ctx) -> str:
    text = ml_html(item["label"], c.lang)
    if item.get("path"):
        href, zh_only = c.href(item["path"])
        return f'<a href="{esc(href)}"{c.zh_attr(zh_only)}>{text}{c.zh_note(zh_only)}</a>'
    href = item["href"]
    if isinstance(href, dict):
        href = href.get(c.lang) or href[ZH]
    return f'<a href="{esc(href)}" target="_blank" rel="noopener">{text}</a>'


def lang_switch(rel: str, c: Ctx) -> str:
    """每種語言連到同一頁的對應版本；只有中文的頁面（文章、單場行程）連到外語版的列表頁。"""
    cur = rel[len(PREFIX[c.lang]):] if c.lang != ZH else rel
    if cur.startswith("articles/"):
        cur = "articles.html"
    elif cur.startswith("events/"):
        cur = "events.html"
    elif cur == "404.html":
        cur = "index.html"
    parts = []
    for lg in LANGS:
        target = rel if lg == c.lang and rel != "404.html" else PREFIX[lg] + cur
        if not (ROOT / target).exists():
            target = PREFIX[lg] + "index.html"
        if rel == "404.html":
            href = "/" + clean(target).lstrip("./")
        else:
            href = clean(os.path.relpath(target, os.path.dirname(rel) or ".").replace(os.sep, "/"))
            if href == "index.html" or href == ".":
                href = "./"
        # 目前語言與頁面同語系，不重複標 lang（Freego HM2310200C：語系宣告值不可與網頁相同）
        attrs = ' aria-current="true"' if lg == c.lang else f' lang="{lg}" hreflang="{lg}"'
        parts.append(f'<a href="{esc(href)}"{attrs}>{esc(t(lg, "langName"))}</a>')
    globe = ('<svg class="lang-icon" viewBox="0 0 24 24" width="18" height="18" aria-hidden="true" focusable="false">'
             '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3z"/></svg>')
    # 收合在頁首右側的小按鈕裡，不佔導覽列；<details> 不需 JS 也能開合
    return (f'<details class="lang-menu"><summary>{globe}'
            f'<span class="sr-only">{esc(t(c.lang, "navLang"))}{esc(t(c.lang, "srSep"))}</span>{esc(t(c.lang, "langName"))}</summary>'
            f'<nav class="lang-switch" aria-label="{esc(t(c.lang, "navLang"))}">{"".join(parts)}</nav></details>')


def section_of(site: dict, current: str | None) -> str:
    """目前頁面屬於哪個主導覽區塊（home、about、articles…），style.css 依它決定頁首與頁面橫幅的顏色。"""
    for n in site["nav"]:
        if current and (n["path"] == current or current in n.get("children", [])):
            return "home" if n["path"] == "index.html" else n["path"].removesuffix(".html")
    return "none"


def header(site: dict, c: Ctx, rel: str, current: str | None, is_detail: bool = False) -> str:
    nav_parts = []
    for n in site["nav"]:
        attr = ""
        if not is_detail and n["path"] == current:
            attr = ' aria-current="page"'
        elif (is_detail and n["path"] == current) or (current and current in n.get("children", [])):
            attr = ' class="is-section"'
        nav_parts.append(f'<a href="{esc(clean(c.lbase + n["path"]))}"{attr}>{ml_html(n["label"], c.lang)}</a>')
    nav = "".join(nav_parts)
    return (f'<header class="site-header" data-site-header data-section="{section_of(site, current)}"><div class="wrap">'
            f'<a class="brand" href="{esc(clean(c.lbase + "index.html"))}">{ml_html(site["name"], c.lang)}</a>'
            f'<nav class="nav" aria-label="{esc(t(c.lang, "navMain"))}">{nav}</nav>'
            f'{lang_switch(rel, c)}'
            f'<button class="theme-toggle" type="button" aria-label="{esc(t(c.lang, "themeToggle"))}"></button>'
            f'</div></header>')


def alert_block(site: dict, c: Ctx) -> str | None:
    """site.json 的 alert：一級頁面（根目錄與 en/、ja/ 的站台頁）頁首下方的緊急公告。拿掉該欄位即全站移除。"""
    a = site.get("alert")
    if not a:
        return None
    btn = a.get("button")
    btn_html = (f'<a class="btn site-alert-btn" href="{esc(btn["url"])}" rel="noopener">{ml_html(btn["label"], c.lang)}</a>'
                if btn else "")
    return (f'{ASTART}<aside class="site-alert" aria-label="{esc(ml(a["label"], c.lang)[0])}"><div class="wrap">'
            f'<p class="site-alert-time">{ml_html(a["time"], c.lang)}</p>'
            f'<p class="site-alert-text">{ml_html(a["text"], c.lang)}</p>'
            f'{btn_html}</div></aside>{AEND}')


def apply_alert(text: str, block: str | None) -> str:
    text = ALERT_RE.sub("", text)
    if block is None:
        return text
    m = HEADER_RE.search(text)
    return text[:m.end()] + "\n  " + block + text[m.end():]


def subnav_for(site: dict, c: Ctx, current: str | None) -> str | None:
    if not current:
        return None
    cur = ' aria-current="page"'
    for group in site.get("subnavs", []):
        paths = [it["path"] for it in group["items"]]
        if current in paths:
            items = "".join(
                f'<a href="{esc(clean(c.lbase + it["path"]))}"{cur if it["path"] == current else ""}>{ml_html(it["label"], c.lang)}</a>'
                for it in group["items"]
            )
            return f'<nav class="subnav" data-site-subnav aria-label="{esc(ml(group["label"], c.lang)[0])}">{items}</nav>'
    return None


def footer(site: dict, c: Ctx, year: str) -> str:
    cols = []
    email = site.get("email", "ouob@duck.com")
    cols.append(
        f'<div class="footer-col">'
        f'<p class="footer-brand-name">{ml_html(site["name"], c.lang)}</p>'
        f'<p class="footer-tagline">{ml_html(site["tagline"], c.lang)}</p>'
        f'<div class="footer-cta">'
        f'<a class="btn btn-sm btn-primary" href="{esc(clean(c.lbase + "sponsor.html"))}">{esc(t(c.lang, "footerSponsor"))}</a>'
        f'<a class="btn btn-sm" href="mailto:{esc(email)}">{esc(t(c.lang, "footerEmail"))}</a>'
        f'</div></div>'
    )
    for idx, group in enumerate(site.get("footerNav", [])):
        hid = f"footer-nav-{idx}"
        lis = "".join(f'<li>{link(it, c)}</li>' for it in group["items"])
        cols.append(
            f'<nav class="footer-col" aria-labelledby="{hid}">'
            f'<h2 class="footer-heading" id="{hid}">{ml_html(group["title"], c.lang)}</h2>'
            f'<ul class="footer-list">{lis}</ul></nav>'
        )
    social_lis = "".join(f'<li>{link(l, c)}</li>' for l in site["links"])
    cols.append(
        f'<div class="footer-col">'
        f'<h2 class="footer-heading">{esc(t(c.lang, "footerSocial"))}</h2>'
        f'<ul class="footer-list">{social_lis}</ul></div>'
    )
    friends = "".join(link(l, c) for l in site["friends"])
    lic = "".join(link(x, c) if isinstance(x, dict) and "label" in x else ml_html(x, c.lang) for x in site["license"])
    return (f'<footer class="site-footer" data-site-footer><div class="wrap">'
            f'<div class="footer-grid">{"".join(cols)}</div>'
            f'<div class="footer-friends"><span class="footer-label">{esc(t(c.lang, "footerFriends"))}</span>{friends}</div>'
            f'<div class="footer-legal">'
            f'<small>{ml_html(site["disclaimer"], c.lang)}</small>'
            f'<small>{lic}</small>'
            f'<small>© <span data-year>{year}</span> {ml_html(site["name"], c.lang)}</small>'
            f'</div></div></footer>')


def shell_pages():
    """(相對路徑, Ctx, 目前頁面檔名, 是否為文章內頁)"""
    for p in sorted(ROOT.glob("*.html")):
        if p.name == "404.html":
            yield p.name, Ctx(ZH, "/", "/"), None, False
        else:
            yield p.name, Ctx(ZH, "", ""), p.name, False
    for lang in LANGS:
        if lang == ZH:
            continue
        for p in sorted((ROOT / PREFIX[lang]).glob("*.html")):
            yield f"{PREFIX[lang]}{p.name}", Ctx(lang, "", "../"), p.name, False
    for p in article_pages():
        yield f"articles/{p.name}", Ctx(ZH, "../", "../"), "articles.html", True


def apply_shell(rel: str, text: str, head: str, sub: str | None, foot: str) -> str:
    for rx, block, what in ((HEADER_RE, head, "<header data-site-header>"), (FOOTER_RE, foot, "<footer data-site-footer>")):
        text, n = rx.subn(lambda m: block, text, count=1)
        if not n:
            sys.exit(f"{rel}：找不到 {what} 掛載點")
    if sub is not None:
        text, n = SUBNAV_RE.subn(lambda m: sub, text, count=1)
        if not n:
            sys.exit(f"{rel}：屬於次導覽群組，但找不到 <nav data-site-subnav> 掛載點")
    return text


def hreflang_block(name: str, domain: str) -> str | None:
    """name：根目錄檔名。三語版本都存在才輸出（x-default 指向中文）。"""
    if not all((ROOT / (PREFIX[lg] + name)).exists() for lg in LANGS):
        return None
    def url(lg):
        return f"https://{domain}/" + ("" if clean(PREFIX[lg] + name) == "./" else clean(PREFIX[lg] + name))
    links = [f'<link rel="alternate" hreflang="{lg}" href="{esc(url(lg))}">' for lg in LANGS]
    links.append(f'<link rel="alternate" hreflang="x-default" href="{esc(url(ZH))}">')
    return HSTART + "".join(links) + HEND


def apply_hreflang(rel: str, text: str, block: str | None) -> str:
    if block is None:
        return HREFLANG_RE.sub("", text)
    if HREFLANG_RE.search(text):
        return HREFLANG_RE.sub(lambda m: block, text, count=1)
    new, n = FEED_LINK_RE.subn(lambda m: f"{m.group(1)}{block}\n{m.group(1)}{m.group(2)}", text, count=1)
    if not n:
        sys.exit(f"{rel}：找不到 Atom 訂閱源的 <link>，無法放入 hreflang")
    return new


# ---------- 上一篇／下一篇 ----------

def article_nav(slug: str, local: list) -> str:
    """local：本站全文文章（新到舊）。沒有可連的文章時用空的 <div>：空的 <nav> 過不了無障礙檢測。"""
    i = next((n for n, a in enumerate(local) if a["slug"] == slug), None)
    links = ""
    if i is not None:
        for cls, lbl, j in (("prev", "← 上一篇", i + 1), ("next", "下一篇 →", i - 1)):
            if 0 <= j < len(local):
                links += (f'<a class="{cls}" href="../articles/{esc(local[j]["slug"])}">'
                          f'<small>{lbl}</small>{esc(local[j]["title"])}</a>')
    if not links:
        return "<div data-article-nav></div>"
    return f'<nav class="article-nav" data-article-nav aria-label="上一篇與下一篇">{links}</nav>'


# ---------- 卡片與清單渲染 ----------
# 文章、專案、倡議、時間軸的標記只在這裡產生；site.js 依 data-category／data-tags／data-search 切換顯示，不再重畫。
# 例外：行程卡片（event_card）在 site.js 另有一份，月曆互動會重畫，兩邊要一起改。

def card(a: dict, c: Ctx) -> str:
    """文章卡片。文章內文只有中文，所以外語版的標題與簡介維持中文（包 lang），不顯示 i18n 譯文；
    譯文放在 data-search，讓外語讀者仍搜尋得到。"""
    lang = c.lang
    cover = (f'<img class="card-cover" src="{esc(c.rbase + a["cover"])}" alt="" aria-hidden="true" loading="lazy">'
             if a.get("cover") and not a.get("adult") else "")
    rt = f' · {esc(t(lang, "readingTime", n=a["readingTime"]))}' if a.get("readingTime") else ""
    site = f' · {tr_html(a, "externalSite", lang)}' if a.get("externalSite") else ""
    zh_text = (lambda v: zh_span(v)) if c.foreign else esc
    summary = esc(t(lang, "adultSummary")) if a.get("adult") else zh_text(a.get("summary") or "")
    chips = ""
    if a.get("adult"):
        chips += '<span class="tag tag-adult">18+</span>'
    if a.get("category"):
        chips += (f'<a class="tag" href="{esc(c.lbase)}articles?category={urllib.parse.quote(a["category"], safe="")}">'
                  f'{esc(label(lang, a["category"]))}</a>')
    cover = f"\n    {cover}" if cover else ""
    title = zh_text(a["title"])
    note = c.zh_note(c.foreign)
    data = f' data-category="{esc(a.get("category") or "")}" data-tags="{esc("|".join(a.get("tags") or []))}"'
    if c.foreign:
        tx = (a.get("i18n") or {}).get(lang) or {}
        hidden = " ".join(v for v in (tx.get("title"), None if a.get("adult") else tx.get("summary")) if v)
        if hidden:
            data += f' data-search="{esc(hidden)}"'
    if a.get("externalUrl"):
        title_link = f'<a href="{esc(a["externalUrl"])}" target="_blank" rel="noopener"{c.zh_attr(c.foreign)}>{title}{note}{c.ext()}</a>'
    else:
        title_link = f'<a href="{esc(c.rbase)}articles/{esc(a["slug"])}"{c.zh_attr(c.foreign)}>{title}{note}</a>'
    return (f'<article class="card"{data}>{cover}\n    <div class="meta">{fmt_date(lang, a["date"])}{rt}{site}</div>\n'
            f'    <h3>{title_link}</h3>\n    <p>{summary}</p>\n'
            f'    <div class="chips">{chips}</div>\n  </article>')


def tag_index_html(articles: list, c: Ctx) -> str:
    counts = Counter(tg for a in articles if not a.get("adult") for tg in a.get("tags", []))
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    def name(tag):
        return zh_span(tag) if c.foreign else esc(tag)
    return "".join(
        f'<a class="tag" href="{esc(c.lbase)}articles?tag={urllib.parse.quote(tag, safe="")}">{name(tag)} <span class="tag-count">{cnt}</span></a>'
        for tag, cnt in ordered
    )


def link_label(item: dict, j: int, c: Ctx) -> str:
    """資料清單 links[j].label 的翻譯：i18n.<lang>.links 是與 links 對齊的字串陣列（null 表示沿用原文）。"""
    lnk = item["links"][j]
    if c.foreign:
        arr = (item.get("i18n") or {}).get(c.lang, {}).get("links") or []
        if j < len(arr) and arr[j]:
            return esc(arr[j])
        if re.search(r"[\u3400-\u9fff]", lnk["label"]):
            return zh_span(lnk["label"])
    return esc(lnk["label"])


def action_btn(item: dict, j: int, c: Ctx) -> str:
    lnk = item["links"][j]
    cls = "btn btn-sm btn-primary" if lnk.get("primary") else "btn btn-sm"
    text = link_label(item, j, c)
    if lnk.get("path"):
        href, zh_only = c.href(lnk["path"])
        return f'<a class="{cls}" href="{esc(href)}"{c.zh_attr(zh_only)}>{text}{c.zh_note(zh_only)}</a>'
    return f'<a class="{cls}" href="{esc(lnk["url"])}" target="_blank" rel="noopener">{text}{c.ext()}</a>'


def actions_of(item: dict, c: Ctx) -> str:
    return "".join(action_btn(item, j, c) for j in range(len(item.get("links", []))))


def list_html(item: dict, field: str, c: Ctx, tag: str, cls: str = "") -> list[str]:
    vals, fb = tr(item, field, c.lang)
    attr = f' class="{cls}"' if cls else ""
    return [f'<{tag}{attr}>{zh_span(v) if fb else esc(v)}</{tag}>' for v in (vals or [])]


def project_card(p: dict, c: Ctx) -> str:
    badges = f'<span class="chip chip-neutral">{esc(label(c.lang, p["category"]))}</span>'
    if p.get("highlight"):
        badges += f'<span class="chip chip-hot">{tr_html(p, "highlight", c.lang)}</span>'
    badges += "".join(list_html(p, "badges", c, "span", "chip"))
    actions = actions_of(p, c)
    actions_html = f'<div class="card-actions">{actions}</div>' if actions else ""
    # 中文原標題是純英文（如 claude-queue）時用等寬字型；依中文原標題判斷，外語頁的譯名不受影響
    title_cls = ' class="title-code"' if p["title"].isascii() else ""
    return (f'<article class="panel-card" data-category="{esc(p["category"])}">'
            f'<div class="card-top">{badges}</div>'
            f'<h3{title_cls}>{tr_html(p, "title", c.lang)}</h3>'
            f'<p>{tr_html(p, "summary", c.lang)}</p>'
            f'{actions_html}'
            f'</article>')


def advocacy_card(item: dict, c: Ctx) -> str:
    st = item["status"]
    st_cls = "chip chip-hot" if st == "附議進行中" else ("chip" if st == "政策研商" else "chip chip-neutral")
    upd = item["updated"].replace("-", "/")
    top = (f'<span class="{st_cls}">{esc(label(c.lang, st))}</span>'
           f'<span class="chip">{tr_html(item, "topic", c.lang)}</span>'
           f'<span class="card-date">{esc(t(c.lang, "updated"))}{esc(upd)}</span>')
    ms = "".join(list_html(item, "milestones", c, "li"))
    return (f'<article class="panel-card" data-category="{esc(st)}">'
            f'<div class="card-top">{top}</div>'
            f'<h3>{tr_html(item, "title", c.lang)}</h3>'
            f'<p>{tr_html(item, "summary", c.lang)}</p>'
            f'<ul class="milestone-list">{ms}</ul>'
            f'<div class="card-actions">{actions_of(item, c)}</div>'
            f'</article>')


def timeline_html(items: list, c: Ctx) -> str:
    shown = sorted(items, key=lambda i: i["date"], reverse=True)
    years = list(dict.fromkeys(i["date"][:4] for i in shown))
    parts = []
    for y in years:
        lis = []
        for i in shown:
            if not i["date"].startswith(y):
                continue
            url = i.get("url") or ""
            title = tr_html(i, "title", c.lang)
            if url.startswith("https://"):
                title = f'<a href="{esc(url)}" target="_blank" rel="noopener">{title}{c.ext()}</a>'
            role = f'\n            <div class="tl-role">{tr_html(i, "role", c.lang)}</div>' if i.get("role") else ""
            lis.append(
                f'<li class="tl-item" data-category="{esc(i["category"])}">\n'
                f'            <div class="tl-meta"><span>{esc(i["display"])}</span><span class="chip">{esc(label(c.lang, i["category"]))}</span></div>\n'
                f'            <div class="tl-title">{title}</div>{role}\n'
                f'          </li>'
            )
        # 每年各包一層：年份標題的 sticky 範圍才會止於自己那年，不會跟下一年疊在一起
        parts.append(f'<div class="tl-group"><h2 class="tl-year">{y}</h2><ol class="tl-list">{"".join(lis)}</ol></div>')
    return "".join(parts) or f'<p class="empty">{esc(t(c.lang, "noMatchTimeline"))}</p>'


def _ev_date_obj(iso: str) -> dt.date:
    y, m, d = (int(x) for x in iso.split("-"))
    return dt.date(y, m, d)


def _dp(lang: str, d: dt.date) -> dict:
    return date_parts(lang, d.year, d.month, d.day, (d.weekday() + 1) % 7)


def _ev_time_html(ev: dict, lang: str) -> str:
    d = _ev_date_obj(ev["date"])
    dp = _dp(lang, d)
    base = esc(t(lang, "dateWeek", date=t(lang, "dateFull", **dp), w=dp["w"]))
    if ev.get("endDate") and ev["endDate"] != ev["date"]:
        ed = _ev_date_obj(ev["endDate"])
        ep = _dp(lang, ed)
        part = t(lang, "dateMonthDay" if ed.year == d.year else "dateFull", **ep)
        base += "–" + esc(t(lang, "dateWeek", date=part, w=ep["w"]))
    sep = esc(t(lang, "timeSep"))
    if ev.get("timeNote"):
        return f"{base}{sep}{tr_html(ev, 'timeNote', lang)}"
    if ev.get("startTime") and ev.get("endTime"):
        return f"{base}{sep}{esc(ev['startTime'])}–{esc(ev['endTime'])}"
    if ev.get("startTime"):
        return f"{base}{sep}{esc(t(lang, 'timeStart', t=ev['startTime']))}"
    return base


def _ev_time_text(ev: dict) -> str:
    """中文純文字（單場頁 meta、分享圖、行事曆）。"""
    import html as _h
    return _h.unescape(_ev_time_html(ev, ZH))


def _ev_status_cls(st: str) -> str:
    return "chip chip-hot" if st in ("擺攤駐點", "確定出席") else ("chip chip-teal" if st == "講者／志工" else ("chip chip-neutral" if st in ("非實體活動", "未出席") else "chip"))


def _ev_meetup_html(ev: dict, c: Ctx) -> str:
    """現場交流或未出席說明。未出席時不顯示現場交流（已不成立）。"""
    if ev["status"] == "未出席":
        note = esc(t(c.lang, "srSep")) + tr_html(ev, "absentNote", c.lang) if ev.get("absentNote") else ""
        return f'<p class="event-meetup event-absent"><strong>{esc(t(c.lang, "evAbsent"))}</strong>{note}</p>'
    if ev.get("meetupNote"):
        return f'<p class="event-meetup"><strong>{esc(t(c.lang, "evMeetup"))}</strong>{tr_html(ev, "meetupNote", c.lang)}</p>'
    return ""


def _ev_box(d: dt.date, lang: str) -> list[str]:
    dp = _dp(lang, d)
    return [esc(t(lang, "boxMonth", **dp)), f"{d.day:02d}", esc(t(lang, "boxWeek", **dp))]


def _ev_meta_rows(ev: dict, c: Ctx) -> list[str]:
    rows = [
        f'<div><dt>{esc(t(c.lang, "evTime"))}</dt><dd>{_ev_time_html(ev, c.lang)}</dd></div>',
        f'<div><dt>{esc(t(c.lang, "evPlace"))}</dt><dd>{tr_html(ev, "location", c.lang)}</dd></div>',
    ]
    if ev.get("organizer"):
        rows.append(f'<div><dt>{esc(t(c.lang, "evOrganizer"))}</dt><dd>{tr_html(ev, "organizer", c.lang)}</dd></div>')
    return rows


def event_card(ev: dict, c: Ctx) -> str:
    d = _ev_date_obj(ev["date"])
    st = ev["status"]
    top = (f'<span class="{_ev_status_cls(st)}">{esc(label(c.lang, st))}</span>'
           f'<span class="chip">{esc(label(c.lang, ev["category"]))}</span>'
           f'<span class="card-date">{esc(t(c.lang, "dateSlash", **_dp(c.lang, d)))}</span>')
    meetup = _ev_meetup_html(ev, c)
    share = (f'<a class="btn btn-sm" href="{esc(c.rbase)}events/{esc(ev["slug"])}"{c.zh_attr(c.foreign)} data-event-share>'
             f'{esc(t(c.lang, "evShare"))}{c.zh_note(c.foreign)}'
             f'<span class="sr-only">{esc(t(c.lang, "srSep"))}{tr_html(ev, "title", c.lang)}</span></a>')
    box = _ev_box(d, c.lang)
    return (f'<article class="panel-card event-card" id="event-{esc(ev["slug"])}" data-event-date="{esc(ev["date"])}">'
            f'<div class="event-date-box" aria-hidden="true">'
            f'<span class="event-date-month">{box[0]}</span>'
            f'<span class="event-date-day">{box[1]}</span>'
            f'<span class="event-date-week">{box[2]}</span>'
            f'</div>'
            f'<div class="event-body">'
            f'<div class="card-top">{top}</div>'
            f'<h3>{tr_html(ev, "title", c.lang)}</h3>'
            f'<dl class="event-meta">{"".join(_ev_meta_rows(ev, c))}</dl>'
            f'<p>{tr_html(ev, "summary", c.lang)}</p>'
            f'{meetup}'
            f'<div class="card-actions">{actions_of(ev, c)}{share}</div>'
            f'</div></article>')


def _ics_esc(s: str) -> str:
    return str(s).replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _ics_fold(line: str) -> str:
    out, cur = [], ""
    for ch in line:
        if len((cur + ch).encode("utf-8")) > 75:
            out.append(cur)
            cur = " " + ch
        else:
            cur += ch
    out.append(cur)
    return "\r\n".join(out)


def build_ics(events: list, site_name: str, domain: str) -> str:
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:-//{domain}//Events//ZH-TW",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{_ics_esc(site_name)}｜公開行程",
        "X-WR-TIMEZONE:Asia/Taipei",
        "BEGIN:VTIMEZONE",
        "TZID:Asia/Taipei",
        "BEGIN:STANDARD",
        "TZOFFSETFROM:+0800",
        "TZOFFSETTO:+0800",
        "TZNAME:CST",
        "DTSTART:19700101T000000",
        "END:STANDARD",
        "END:VTIMEZONE",
    ]
    for ev in sorted(events, key=lambda e: (e["date"], e.get("startTime") or "")):
        d_start = ev["date"].replace("-", "")
        d_end_iso = ev.get("endDate") or ev["date"]
        desc_parts = [f"出席狀態：{ev['status']}", ev["summary"]]
        if ev.get("timeNote"):
            desc_parts.insert(1, f"時間備註：{ev['timeNote']}")
        if ev["status"] == "未出席":
            desc_parts.append(f"未出席：{ev['absentNote']}" if ev.get("absentNote") else "當天未出席")
        elif ev.get("meetupNote"):
            desc_parts.append(f"現場交流：{ev['meetupNote']}")
        url = f"https://{domain}/events/{ev['slug']}"
        desc_parts.append(f"活動頁：{url}")
        lines.extend([
            "BEGIN:VEVENT",
            f"UID:{ev['slug']}@{domain}",
            f"DTSTAMP:{d_start}T000000Z",
        ])
        if ev.get("startTime"):
            sh, sm = ev["startTime"].split(":")
            lines.append(f"DTSTART;TZID=Asia/Taipei:{d_start}T{sh}{sm}00")
            if ev.get("endTime"):
                eh, em = ev["endTime"].split(":")
                lines.append(f"DTEND;TZID=Asia/Taipei:{d_end_iso.replace('-', '')}T{eh}{em}00")
            else:
                end_dt = dt.datetime.strptime(f"{d_end_iso} {ev['startTime']}", "%Y-%m-%d %H:%M") + dt.timedelta(hours=2)
                lines.append(f"DTEND;TZID=Asia/Taipei:{end_dt.strftime('%Y%m%dT%H%M%S')}")
        else:
            next_day = (_ev_date_obj(d_end_iso) + dt.timedelta(days=1)).strftime("%Y%m%d")
            lines.append(f"DTSTART;VALUE=DATE:{d_start}")
            lines.append(f"DTEND;VALUE=DATE:{next_day}")
        lines.extend([
            f"SUMMARY:{_ics_esc(ev['title'])}",
            f"LOCATION:{_ics_esc(ev['location'])}",
            f"DESCRIPTION:{_ics_esc(chr(10).join(desc_parts))}",
            f"URL:{url}",
        ] + (["TRANSP:TRANSPARENT"] if ev["status"] == "未出席" else []) + [
            "END:VEVENT",
        ])
    lines.append("END:VCALENDAR")
    return "\r\n".join(_ics_fold(l) for l in lines) + "\r\n"


def _asset_ver(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()[:8]


def _ld_json(obj: dict) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def event_page(ev: dict, site: dict, domain: str, year: str, css_ver: str, js_ver: str) -> str:
    c = Ctx(ZH, "../", "../")
    d = _ev_date_obj(ev["date"])
    slug = ev["slug"]
    title = ev["title"]
    site_name = ml(site["name"], ZH)[0]
    time_text = _ev_time_text(ev)
    short_loc = ev.get("shortLocation") or ev["location"]
    desc = f"{time_text}｜{short_loc}。{ev['summary']}"
    url = f"https://{domain}/events/{slug}"
    img = f"https://{domain}/images/og/events/{slug}.jpg"
    img_alt = f"{title}｜{time_text}（{short_loc}）"

    st = ev["status"]
    top = (f'<span class="{_ev_status_cls(st)}">{esc(st)}</span>'
           f'<span class="chip">{esc(ev["category"])}</span>'
           f'<span class="card-date">{esc(t(ZH, "dateSlash", **_dp(ZH, d)))}</span>')
    meetup = _ev_meetup_html(ev, c)
    meetup = f"\n            {meetup}" if meetup else ""
    actions = actions_of(ev, c)
    share = (f'<a class="btn btn-sm" href="{esc(slug)}" data-event-share>複製分享連結'
             f'<span class="sr-only">：{esc(title)}</span></a>')
    back_btn = f'<a class="btn btn-sm" href="../events#event-{esc(slug)}">查看全部行程</a>'
    box = _ev_box(d, ZH)

    # noindex：不開放大眾參加的個人行程（面試、放榜）。頁面照常可分享，但不進搜尋結果，也不宣告成 Event
    robots = "noindex, follow" if ev.get("noindex") else "index, follow, max-image-preview:large"
    ld_event: dict = {
        "@context": "https://schema.org",
        "@type": "Event",
        "name": title,
        "startDate": f"{ev['date']}T{ev['startTime']}:00+08:00" if ev.get("startTime") else ev["date"],
        "description": ev["summary"],
        "inLanguage": "zh-Hant-TW",
        "url": url,
        "image": [img],
        "location": ({"@type": "VirtualLocation", "url": url}
                     if st == "非實體活動" else {"@type": "Place", "name": ev["location"]}),
    }
    if ev.get("endTime"):
        ld_event["endDate"] = f"{ev.get('endDate') or ev['date']}T{ev['endTime']}:00+08:00"
    elif ev.get("endDate"):
        ld_event["endDate"] = ev["endDate"]
    if ev.get("organizer"):
        ld_event["organizer"] = {"@type": "Organization", "name": ev["organizer"]}

    ld_crumb = {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "首頁", "item": f"https://{domain}/"},
            {"@type": "ListItem", "position": 2, "name": "公開行程", "item": f"https://{domain}/events"},
            {"@type": "ListItem", "position": 3, "name": title},
        ],
    }

    rel = f"events/{slug}.html"
    head_html = header(site, c, rel, "events.html", True)
    foot_html = footer(site, c, year)
    return (
        f'<!doctype html>\n'
        f'<html lang="zh-Hant-TW">\n'
        f'<head>\n'
        f'  <meta charset="utf-8">\n'
        f'  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f'  <title>{esc(title)}｜公開行程｜{esc(site_name)}</title>\n'
        f'  <meta name="description" content="{esc(desc)}">\n'
        f'  <link rel="canonical" href="{esc(url)}">\n'
        f'  <meta name="author" content="{esc(site_name)}">\n'
        f'  <meta name="robots" content="{robots}">\n'
        f'  <meta name="theme-color" content="#f8f6ec" media="(prefers-color-scheme: light)">\n'
        f'  <meta name="theme-color" content="#1a1612" media="(prefers-color-scheme: dark)">\n'
        f'  <meta property="og:site_name" content="{esc(site_name)}">\n'
        f'  <meta property="og:locale" content="zh_TW">\n'
        f'  <meta property="og:type" content="website">\n'
        f'  <meta property="og:url" content="{esc(url)}">\n'
        f'  <meta property="og:title" content="{esc(title)}">\n'
        f'  <meta property="og:description" content="{esc(desc)}">\n'
        f'  <meta property="og:image" content="{esc(img)}">\n'
        f'  <meta property="og:image:type" content="image/jpeg">\n'
        f'  <meta property="og:image:width" content="1200">\n'
        f'  <meta property="og:image:height" content="630">\n'
        f'  <meta property="og:image:alt" content="{esc(img_alt)}">\n'
        f'  <meta name="twitter:card" content="summary_large_image">\n'
        f'  <meta name="twitter:title" content="{esc(title)}">\n'
        f'  <meta name="twitter:description" content="{esc(desc)}">\n'
        f'  <meta name="twitter:image" content="{esc(img)}">\n'
        f'  <meta name="twitter:image:alt" content="{esc(img_alt)}">\n'
        + ("" if ev.get("noindex") else f'  <script type="application/ld+json">{_ld_json(ld_event)}</script>\n') +
        f'  <script type="application/ld+json">{_ld_json(ld_crumb)}</script>\n'
        f'  <link rel="alternate" type="application/atom+xml" title="{esc(site_name)}｜文章" href="https://{esc(domain)}/feed.xml">\n'
        f'  <link rel="icon" href="../favicon.ico" sizes="48x48">\n'
        f'  <link rel="icon" href="../assets/img/favicon.png">\n'
        f'  <link rel="apple-touch-icon" href="../assets/img/apple-touch-icon.png">\n'
        f'  <link rel="manifest" href="/manifest.webmanifest">\n'
        f'  <link rel="stylesheet" href="../assets/fonts/fonts.css?v={_asset_ver("assets/fonts/fonts.css")}">\n'
        f'  <link rel="stylesheet" href="../assets/css/style.css?v={css_ver}">\n'
        f'  <script>try{{var t=localStorage.getItem(\'theme\');if(t)document.documentElement.setAttribute(\'data-theme\',t)}}catch(e){{}}</script>\n'
        f'</head>\n'
        f'<body>\n'
        f'  <a class="skip" href="#main">跳到主要內容</a>\n'
        f'  {head_html}\n'
        f'\n'
        f'  <main id="main">\n'
        f'    <div class="wrap">\n'
        f'      <div class="page-head">\n'
        f'        <h1 class="page-title">{esc(title)}</h1>\n'
        f'      </div>\n'
        f'\n'
        f'      <section class="section section--tight" aria-label="活動詳情">\n'
        f'        <article class="panel-card event-card" data-event-date="{esc(ev["date"])}">\n'
        f'          <div class="event-date-box" aria-hidden="true">\n'
        f'            <span class="event-date-month">{box[0]}</span>\n'
        f'            <span class="event-date-day">{box[1]}</span>\n'
        f'            <span class="event-date-week">{box[2]}</span>\n'
        f'          </div>\n'
        f'          <div class="event-body">\n'
        f'            <div class="card-top">{top}</div>\n'
        f'            <dl class="event-meta">{"".join(_ev_meta_rows(ev, c))}</dl>\n'
        f'            <p>{esc(ev["summary"])}</p>{meetup}\n'
        f'            <div class="card-actions">{actions}{share}{back_btn}</div>\n'
        f'          </div>\n'
        f'        </article>\n'
        f'      </section>\n'
        f'    </div>\n'
        f'  </main>\n'
        f'\n'
        f'  {foot_html}\n'
        f'  <script src="../assets/js/site.js?v={js_ver}"></script>\n'
        f'</body>\n'
        f'</html>\n'
    )


def redirect_page(a: dict) -> str:
    """搬走的文章在舊網址留下的轉址頁。GitHub Pages 不能設 301；0 秒的 meta refresh 加 canonical，Google 視同永久轉址。"""
    url, title, where = esc(a["externalUrl"]), esc(a["title"]), esc(a.get("externalSite") or "新網址")
    return (f'<!doctype html>\n<html lang="{ZH}">\n<head>\n  <meta charset="utf-8">\n'
            f'  <meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f'  <title>{title}</title>\n'
            f'  <meta http-equiv="refresh" content="0; url={url}">\n'
            f'  <link rel="canonical" href="{url}">\n</head>\n<body>\n'
            f'  <main id="main">\n    <h1>{title}</h1>\n'
            f'    <p>這篇文章已移到{where}：<a href="{url}">{url}</a></p>\n  </main>\n</body>\n</html>\n')


def apply_marker_block(text: str, attr: str, inner: str, start_m: str = START, end_m: str = END) -> str:
    block = f"{start_m}{inner}{end_m}"
    a = re.escape(attr) + r"(?=[\s>=])"
    rx = re.compile(rf"({a}[^>]*>){re.escape(start_m)}.*?{re.escape(end_m)}", re.S)
    if rx.search(text):
        return rx.sub(lambda m: m.group(1) + block, text, count=1)
    new, n = re.subn(rf"({a}[^>]*>).*?(</div>)",
                     lambda m: m.group(1) + block + m.group(2), text, count=1, flags=re.S)
    if not n:
        sys.exit(f"找不到 {attr} 掛載點")
    return new


def main() -> None:
    check = "--check" in sys.argv
    site = json.loads((ROOT / "authoring" / "site.json").read_text(encoding="utf-8"))
    domain = (ROOT / "CNAME").read_text(encoding="utf-8").strip()
    data = json.loads((ROOT / "data" / "articles.json").read_text(encoding="utf-8"))
    timeline_data = json.loads((ROOT / "data" / "timeline.json").read_text(encoding="utf-8"))
    projects_data = json.loads((ROOT / "data" / "projects.json").read_text(encoding="utf-8"))
    advocacy_data = json.loads((ROOT / "data" / "advocacy.json").read_text(encoding="utf-8"))
    events_data = json.loads((ROOT / "data" / "events.json").read_text(encoding="utf-8"))
    events_sorted = sorted(events_data, key=lambda e: (e["date"], e.get("startTime") or ""))

    articles = sorted((a for a in data if not a.get("draft")), key=lambda a: a["date"], reverse=True)
    # 只看已發布的文章：排程中的草稿日期在未來，不能讓頁尾年份提前跳到明年
    year = max((a.get("updated") or a["date"] for a in articles), default="2026")[:4]
    local = [a for a in articles if not a.get("externalUrl")]

    def rendered_lists(c: Ctx) -> dict:
        empty = f'<p class="empty">{esc(t(c.lang, "noArticles"))}</p>'
        return {
            "index.html": ("data-latest-articles", "".join(card(a, c) for a in articles[:3]) or empty),
            "articles.html": ("data-article-list", "".join(card(a, c) for a in articles) or empty),
            "timeline.html": ("data-timeline", timeline_html(timeline_data, c)),
            "projects.html": ("data-project-list", "".join(project_card(p, c) for p in projects_data)),
            "advocacy.html": ("data-advocacy-list", "".join(advocacy_card(it, c) for it in advocacy_data)),
            "events.html": ("data-events-list", "".join(event_card(ev, c) for ev in events_sorted)
                            or f'<p class="empty">{esc(t(c.lang, "evEmpty"))}</p>'),
        }

    stale = []
    ics_path = ROOT / "events.ics"
    ics_new = build_ics(events_sorted, ml(site["name"], ZH)[0], domain).encode("utf-8")
    ics_old = ics_path.read_bytes() if ics_path.exists() else b""
    if ics_new != ics_old:
        stale.append("events.ics")
        if not check:
            ics_path.write_bytes(ics_new)
            print("events.ics")

    # 單場公開行程頁（events/<slug>.html）：讓每場行程的分享連結都有專屬 meta 與 OG 圖
    css_ver = _asset_ver("assets/css/style.css")
    js_ver = _asset_ver("assets/js/site.js")
    ev_dir = ROOT / "events"
    valid_ev_files = {f"{ev['slug']}.html" for ev in events_sorted}
    for ev in events_sorted:
        rel = f"events/{ev['slug']}.html"
        p = ROOT / rel
        new = event_page(ev, site, domain, year, css_ver, js_ver)
        old = p.read_text(encoding="utf-8") if p.exists() else ""
        if new != old:
            stale.append(rel)
            if not check:
                ev_dir.mkdir(parents=True, exist_ok=True)
                p.write_text(new, encoding="utf-8")
                print(rel)
    if ev_dir.exists():
        for existing in sorted(ev_dir.glob("*.html")):
            if existing.name not in valid_ev_files:
                rel = f"events/{existing.name}"
                stale.append(rel)
                if not check:
                    existing.unlink()
                    print(rel)

    for a in moved_articles():
        rel = f"articles/{a['slug']}.html"
        p = ROOT / rel
        new = redirect_page(a)
        if not p.exists() or p.read_text(encoding="utf-8") != new:
            stale.append(rel)
            if not check:
                p.write_text(new, encoding="utf-8")
                print(rel)

    lists_by_lang = {}
    for rel, c, current, is_art in shell_pages():
        p = ROOT / rel
        old = p.read_text(encoding="utf-8")
        sub = None if is_art else subnav_for(site, c, current)
        new = apply_shell(rel, old, header(site, c, rel, current, is_art), sub, footer(site, c, year))
        if is_art:
            block = article_nav(p.stem, local)
            new, n = NAV_RE.subn(lambda m: block, new, count=1)
            if not n:
                sys.exit(f"{rel}：找不到 data-article-nav 掛載點")
        new = apply_alert(new, alert_block(site, c) if current and not is_art else None)
        if not is_art and current:
            new = apply_hreflang(rel, new, hreflang_block(current, domain))
            if c.lang not in lists_by_lang:
                lists_by_lang[c.lang] = rendered_lists(c)
            if current in lists_by_lang[c.lang]:
                attr, inner = lists_by_lang[c.lang][current]
                new = apply_marker_block(new, attr, inner)
            if current == "articles.html" and "data-tag-index" in new:
                new = apply_marker_block(new, "data-tag-index", tag_index_html(articles, c), TSTART, TEND)
        if new != old:
            stale.append(rel)
            if not check:
                p.write_text(new, encoding="utf-8")
                print(rel)
    if check and stale:
        print("靜態頁首頁尾或預渲染清單過期：", "、".join(stale), "（請執行 python3 authoring/build-static.py）", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
