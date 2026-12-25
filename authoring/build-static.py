#!/usr/bin/env python3
"""把「不需要 JS 也該看得到」的共用區塊與清單靜態寫進 HTML，讓爬蟲、閱讀模式、Freego 無障礙掃描與不執行 JS 的讀者都看得到完整內容。

1. 頁首、語言切換、顯示設定、主導覽、次導覽與頁尾：
   - 每個根目錄頁面、en/*.html、ja/*.html、articles/*.html 與有翻譯的 en/articles/*.html、ja/articles/*.html 的 <header data-site-header>…</header>（連同緊接的主導覽
     <nav class="ballot">）、<footer data-site-footer>…</footer> 依 authoring/site.json 與 data/i18n.json 重寫。
   - 屬於群組頁面的 <nav data-site-subnav …>…</nav> 依 authoring/site.json 的 subnavs 重寫。
   - 三語都有的站台頁，以及有翻譯的文章，在 <head> 寫入 <!--hreflang:start-->…<!--hreflang:end-->（互相對應的 hreflang）。
   - 各寫成單行，讓 merge-main.py 能從衝突區塊辨認出它們是產物。
2. 靜態預渲染清單（<!--lists:start--> … <!--lists:end-->）與篩選表單（<!--filter:start--> … <!--filter:end-->），三種語言各一份：
   - index.html（最新 3 篇文章）
   - articles.html（全部文章，依月份分組）、timeline.html（依年份分組）、projects.html、advocacy.html、events.html（依月份分組）
   標記只在這裡產生；assets/js/site.js 只切換顯示與搬動既有節點，不重畫。
3. 文章頁：上一篇／下一篇（data-article-nav）、段落目錄（data-article-toc）與 h2 的錨點。
4. 標題的換行點、直排數字與字級（見 authoring/wrap.py）。
5. 公開行程：events.ics 與 events/<slug>.html（只有中文）。
6. 搬到別的網站的文章（articles.json 的 moved: true）：在舊網址 articles/<slug>.html 放轉址頁。

用法：python3 authoring/build-static.py [--check]   （--check 只檢查是否最新，過期回傳 1）
"""
from __future__ import annotations
from collections import Counter
import datetime as dt
from html import unescape as html_unescape
import hashlib
import json
import os
import pathlib
import re
import sys
import urllib.parse

import wrap
from siteurl import article_exists, article_pages, clean, locale_article_pages, moved_articles
from i18n import (ZH, LANGS, PREFIX, esc, lang_of, t, label, ml, ml_html, zh_span, tr, tr_html,
                  date_parts, fmt_date)

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE_URL = f"https://{(ROOT / 'CNAME').read_text(encoding='utf-8').strip()}/"
START, END = "<!--lists:start-->", "<!--lists:end-->"
FSTART, FEND = "<!--filter:start-->", "<!--filter:end-->"
HSTART, HEND = "<!--hreflang:start-->", "<!--hreflang:end-->"
ASTART, AEND = "<!--alert:start-->", "<!--alert:end-->"
ALERT_RE = re.compile(r"\n?[ \t]*" + re.escape(ASTART) + r".*?" + re.escape(AEND), re.S)
HEADER_RE = re.compile(r'<header\b[^>]*\bdata-site-header\b[^>]*>.*?</header>(?:\s*<nav class="ballot".*?</nav>)?', re.S)
SUBNAV_RE = re.compile(r"<nav\b[^>]*\bdata-site-subnav\b[^>]*>.*?</nav>", re.S)
FOOTER_RE = re.compile(r"<footer\b[^>]*\bdata-site-footer\b[^>]*>.*?</footer>", re.S)
NAV_RE = re.compile(r"<(nav|div)\b[^>]*\bdata-article-nav\b[^>]*>.*?</\1>", re.S)
HREFLANG_RE = re.compile(re.escape(HSTART) + r".*?" + re.escape(HEND), re.S)
TOC_RE = re.compile(r"<(nav|div)\b[^>]*\bdata-article-toc\b[^>]*>.*?</\1>", re.S)
FEED_LINK_RE = re.compile(r'^([ \t]*)(<link rel="alternate" type="application/atom\+xml")', re.M)

# 每頁 <head> 的內嵌 script：在第一次繪製前套用讀者的顯示設定，並標記「有 JavaScript」（check.py 逐頁比對）
HEAD_SCRIPT = ("<script>(function(r){r.setAttribute('data-js','');try{['theme','size','face','dir'].forEach(function(k){"
               "var v=localStorage.getItem(k);if(v)r.setAttribute('data-'+k,v)})}catch(e){}})(document.documentElement)</script>")


class Ctx:
    """一個輸出頁面的語言與相對路徑。lbase：到同語言根目錄；rbase：到網站根目錄。"""

    def __init__(self, lang: str, lbase: str, rbase: str):
        self.lang, self.lbase, self.rbase = lang, lbase, rbase

    @property
    def foreign(self) -> bool:
        return self.lang != ZH

    def href(self, path: str) -> tuple[str, bool]:
        """站內 path（檔名）→ (連結, 是否為只有中文的頁面)。根目錄頁面與有翻譯的文章連到同語言版本。"""
        p = re.split(r"[?#]", path)[0]
        translated = p.startswith("articles/") and self.has_article(pathlib.PurePath(p).stem)
        localized = translated or ("/" not in p and p.endswith(".html") and p != "404.html")
        zh_only = self.foreign and not translated and p.startswith(("articles/", "events/"))
        return clean((self.lbase if localized else self.rbase) + path), zh_only

    def has_article(self, slug: str) -> bool:
        """外語頁：這篇文章有沒有本頁語言的翻譯。"""
        return self.foreign and article_exists(slug, self.lang)

    def zh_attr(self, zh_only: bool) -> str:
        return f' hreflang="{ZH}"' if zh_only else ""

    def zh_note(self, zh_only: bool) -> str:
        return f'<span class="lang-note">{esc(t(self.lang, "inChinese"))}</span>' if zh_only else ""

    def ext(self) -> str:
        """外連箭頭由 style.css 依 target="_blank" 畫出，這裡只補給報讀器的說明。"""
        return f'<span class="sr-only">{esc(t(self.lang, "newWindow"))}</span>'


# ---------- 頁首／語言切換／次導覽／頁尾 ----------

def link(item: dict, c: Ctx) -> str:
    text = ml_html(item["label"], c.lang)
    if item.get("path"):
        href, zh_only = c.href(item["path"])
        return f'<a href="{esc(href)}"{c.zh_attr(zh_only)}>{text}{c.zh_note(zh_only)}</a>'
    href = item["href"]
    if isinstance(href, dict):
        href = href.get(c.lang) or href[ZH]
    new = t(c.lang, "newWindow")
    ext = "" if new.strip() in text else c.ext()   # 授權連結的文字自己寫了「另開新視窗」
    return f'<a href="{esc(href)}" target="_blank" rel="noopener">{text}{ext}</a>'


def lang_switch(rel: str, c: Ctx) -> str:
    """連到同一頁的其他語言版本；沒有該語言版本的文章與單場行程連到該語言的列表頁。"""
    cur = rel[len(PREFIX[c.lang]):] if c.lang != ZH else rel
    if cur.startswith("events/"):
        cur = "events.html"
    elif cur == "404.html":
        cur = "index.html"
    parts = []
    for lg in LANGS:
        if lg == c.lang:
            continue
        target = PREFIX[lg] + cur
        if cur.startswith("articles/") and not (ROOT / target).exists():
            target = PREFIX[lg] + "articles.html"
        if not (ROOT / target).exists():
            target = PREFIX[lg] + "index.html"
        if rel == "404.html":
            href = "/" + clean(target).lstrip("./")
        else:
            href = clean(os.path.relpath(target, os.path.dirname(rel) or ".").replace(os.sep, "/"))
        parts.append(f'<a href="{esc(href)}" lang="{lg}" hreflang="{lg}">{esc(t(lg, "langName"))}</a>')
    return f'<nav class="lang-switch" aria-label="{esc(t(c.lang, "navLang"))}">{"".join(parts)}</nav>'


def vote(name: str, value: str, inner: str, on: bool = False) -> str:
    """圈選格（單選鈕）。inner 是已跳脫的 HTML。<label> 要放在 <input> 後面，不能包住它（Freego HM1130104C）。"""
    fid = f"{name}-{hashlib.sha256(value.encode()).hexdigest()[:6]}" if value else f"{name}-all"
    return (f'<span class="vote"><input type="radio" id="{fid}" name="{name}" value="{esc(value)}"{" checked" if on else ""}>'
            f'<label for="{fid}">{inner}</label></span>')


def prefs(c: Ctx) -> str:
    """「顯示」設定：明暗、字級、內文字體、標題方向。英文頁標題固定橫排，不放標題方向。"""
    groups = [("theme", "prefTheme", (("auto", "prefAuto"), ("light", "prefLight"), ("dark", "prefDark"))),
              ("size", "prefSize", (("auto", "prefSizeM"), ("l", "prefSizeL"), ("xl", "prefSizeXL"))),
              ("face", "prefFace", (("auto", "prefSerif"), ("sans", "prefSans"))),
              ("dir", "prefDir", (("auto", "prefVertical"), ("h", "prefHorizontal")))]
    out = ""
    for name, legend, opts in groups:
        if name == "dir" and c.lang == "en":
            continue
        votes = "".join(vote(f"pref-{name}", v, esc(t(c.lang, k)), v == "auto") for v, k in opts)
        out += (f'<fieldset data-pref="{name}"{' class="wide-only"' if name == "dir" else ""}>'
                f'<legend>{esc(t(c.lang, legend))}</legend><div class="votes">{votes}</div></fieldset>')
    return f'<details class="prefs"><summary>{esc(t(c.lang, "prefs"))}</summary><div class="panel">{out}</div></details>'


def header(site: dict, c: Ctx, rel: str, current: str | None, is_detail: bool = False) -> str:
    items = ""
    for n in site["nav"]:
        attr = ""
        if not is_detail and n["path"] == current:
            attr = ' aria-current="page"'
        elif (is_detail and n["path"] == current) or (current and current in n.get("children", [])):
            attr = ' aria-current="true"'   # 子頁或內頁：目前所在的區塊
        items += f'<li><a class="vote" href="{esc(clean(c.lbase + n["path"]))}"{attr}><span>{ml_html(n["label"], c.lang)}</span></a></li>'
    return (f'<header class="mast" data-site-header>'
            f'<p class="brand"><a href="{esc(clean(c.lbase + "index.html"))}">{ml_html(site["name"], c.lang)}</a></p>'
            f'<p class="tag">{ml_html(site["tagline"], c.lang)}</p>{lang_switch(rel, c)}{prefs(c)}</header>'
            f'<nav class="ballot" aria-label="{esc(t(c.lang, "navMain"))}"><ul>{items}</ul></nav>')


def alert_block(site: dict, c: Ctx) -> str | None:
    """site.json 的 alert：一級頁面（根目錄與 en/、ja/ 的站台頁）頁首下方的緊急公告。拿掉該欄位即全站移除。"""
    a = site.get("alert")
    if not a:
        return None
    btn = a.get("button")
    btn_html = (f'<a class="btn main" href="{esc(btn["url"])}" rel="noopener">{ml_html(btn["label"], c.lang)}</a>'
                if btn else "")
    return (f'{ASTART}<aside class="alert" aria-label="{esc(ml(a["label"], c.lang)[0])}">'
            f'<p class="alert-time">{ml_html(a["time"], c.lang)}</p>'
            f'<p class="alert-text">{ml_html(a["text"], c.lang)}</p>'
            f'{btn_html}</aside>{AEND}')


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
                f'<li><a class="vote" href="{esc(clean(c.lbase + it["path"]))}"{cur if it["path"] == current else ""}><span>{ml_html(it["label"], c.lang)}</span></a></li>'
                for it in group["items"]
            )
            return f'<nav class="votes" data-site-subnav aria-label="{esc(ml(group["label"], c.lang)[0])}"><ul>{items}</ul></nav>'
    return None


def footer(site: dict, c: Ctx, year: str) -> str:
    def col(i, title, lis):
        return f'<nav aria-labelledby="fn{i}"><h2 id="fn{i}">{title}</h2><ul>{lis}</ul></nav>'

    groups = [(ml_html(g["title"], c.lang), g["items"]) for g in site.get("footerNav", [])]
    groups += [(esc(t(c.lang, "footerSocial")), site["links"]), (esc(t(c.lang, "footerFriends")), site["friends"])]
    cols = "".join(col(i, title, "".join(f"<li>{link(it, c)}</li>" for it in items)) for i, (title, items) in enumerate(groups))
    lic = "".join(link(x, c) if isinstance(x, dict) and "label" in x else ml_html(x, c.lang) for x in site["license"])
    return (f'<footer class="foot" data-site-footer>{cols}<div class="fine"><p class="acts">'
            f'<a class="btn main" href="{esc(clean(c.lbase + "sponsor.html"))}">{esc(t(c.lang, "footerSponsor"))}</a>'
            f'<a class="btn" href="mailto:{esc(site["email"])}">{esc(t(c.lang, "footerEmail"))}</a></p>'
            f'<p>{ml_html(site["disclaimer"], c.lang)}</p><p>{lic}</p>'
            f'<p>© <span data-year>{year}</span> {ml_html(site["name"], c.lang)}</p></div></footer>')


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
    for p in locale_article_pages():
        rel = p.relative_to(ROOT).as_posix()
        yield rel, Ctx(lang_of(rel), "../", "../../"), "articles.html", True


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
    """name：中文版的相對路徑。站台頁三語都有才輸出；文章有任何一種翻譯就輸出（x-default 指向中文）。"""
    langs = [lg for lg in LANGS if (ROOT / (PREFIX[lg] + name)).exists()]
    if len(langs) < (2 if name.startswith("articles/") else len(LANGS)):
        return None
    def url(lg):
        return f"https://{domain}/" + ("" if clean(PREFIX[lg] + name) == "./" else clean(PREFIX[lg] + name))
    links = [f'<link rel="alternate" hreflang="{lg}" href="{esc(url(lg))}">' for lg in langs]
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

def article_nav(slug: str, local: list, c: Ctx) -> str:
    """local：本站全文文章（新到舊）。沒有可連的文章時用空的 <div>：空的 <nav> 過不了無障礙檢測。"""
    i = next((n for n, a in enumerate(local) if a["slug"] == slug), None)
    links = ""
    if i is not None:
        for key, j in (("artPrev", i + 1), ("artNext", i - 1)):
            if 0 <= j < len(local):
                href, zh_only = c.href(f'articles/{local[j]["slug"]}.html')
                title = zh_span(local[j]["title"]) if zh_only else esc(tr(local[j], "title", c.lang)[0])
                links += f'<li><a href="{esc(href)}"{c.zh_attr(zh_only)}><span>{esc(t(c.lang, key))}</span>{title}{c.zh_note(zh_only)}</a></li>'
    if not links:
        return "<div data-article-nav></div>"
    return f'<nav class="nbs" data-article-nav aria-label="{esc(t(c.lang, "artNav"))}"><ul>{links}</ul></nav>'


H2_RE = re.compile(r"<h2\b([^>]*)>(.*?)</h2>", re.S)


def apply_toc(rel: str, text: str, lang: str) -> str:
    """文章的段落目錄：替 .prose 裡沒有 id 的 h2 補上錨點，並把兩個以上的 h2 列進 data-article-toc。"""
    a = text.find('<div class="prose">')
    b = text.find("</article>", a)
    b = text.find('<aside class="article-sources"', a, b) if '<aside class="article-sources"' in text[a:b] else b
    if a < 0 or b < 0:
        sys.exit(f"{rel}：找不到 <div class=\"prose\">")
    body, used, items = text[a:b], set(re.findall(r'\sid="([^"]+)"', text)), []

    def lang_at(pos: int) -> str:
        """這個位置在哪個 <div lang> 裡；都不在就是空字串。"""
        stack = []
        for m in re.finditer(r"<div\b([^>]*)>|</div>", body[:pos]):
            if m[0] == "</div>":
                stack.pop()
            else:
                stack.append(re.search(r'\slang="([^"]+)"', m[1]))
        return next((x[1] for x in reversed(stack) if x), "")

    def one(m):
        attrs, inner = m[1], m[2]
        found = re.search(r'\sid="([^"]+)"', attrs)
        if found:
            hid = found[1]
        else:
            n = len(items) + 1
            while f"s{n}" in used:
                n += 1
            hid = f"s{n}"
            used.add(hid)
            attrs += f' id="{hid}"'
        items.append((hid, re.sub(r"<[^>]+>", "", wrap.strip(inner)).strip(), lang_at(m.start())))
        return f"<h2{attrs}>{inner}</h2>"

    text = text[:a] + H2_RE.sub(one, body) + text[b:]
    toc = "<div data-article-toc></div>"
    if len(items) > 1:
        lis = "".join(f'<li><a href="#{hid}"{f" lang={chr(34)}{lg}{chr(34)}" if lg else ""}>{title}</a></li>' for hid, title, lg in items)
        toc = f'<nav class="toc" data-article-toc aria-labelledby="toc-title"><details data-fold><summary id="toc-title">{esc(t(lang, "artToc"))}</summary><ol>{lis}</ol></details></nav>'
    text, n = TOC_RE.subn(lambda m: toc, text, count=1)
    if not n:
        sys.exit(f"{rel}：找不到 data-article-toc 掛載點")
    return text


# ---------- 標題 ----------
CN = "〇一二三四五六七八九"


def cn(n: int) -> str:
    """1–31 的中文數字。"""
    tens, ones = divmod(n, 10)
    return ("" if not tens else "十" if tens == 1 else CN[tens] + "十") + (CN[ones] if ones or not tens else "")


def cy(y) -> str:
    return "".join(CN[int(x)] for x in str(y))


def period(lang: str, y: int, m: int | None = None) -> str:
    """分組標題：中日文用漢字數字（直排好讀），英文照一般寫法。"""
    if lang == "en":
        return t(lang, "dateMonthYear", **date_parts(lang, y, m, 1)) if m else str(y)
    return f"{cy(y)}年" + (f"{cn(m)}月" if m else "")


def spine_size(text: str, lang: str) -> str:
    n = len(text) / (2 if lang == "en" else 1)
    return "t-s" if n <= 5 else "t-m" if n <= 9 else "t-l" if n <= 20 else "t-x"


def spine(title: str, lang: str) -> str:
    return f'<header class="spine {spine_size(title, lang)}"><h1>{esc(title)}</h1></header>'


HEAD_RE = re.compile(r'<(h[1-4]|a class="btn)\b[^>]*>(.*?)</(?:h[1-4]|a)>', re.S)


def polish(text: str, lang: str) -> str:
    """<main> 裡的標題與按鈕：加換行點、處理直排數字、依長度決定直排標題的字級。重複執行結果不變。"""
    a, b = text.find("<main"), text.find("</main>")
    if a < 0:
        return text
    body = text[a:b]

    def fix(inner: str, vertical: bool) -> str:
        if lang == ZH:
            return wrap.apply(inner, vertical)
        if vertical:
            inner = wrap.numbers(inner)
        # 外語頁只處理夾在裡面的中文；日文由瀏覽器斷詞
        return re.sub(r'(<span lang="zh-Hant-TW">)(.*?)(</span>)', lambda m: m[1] + wrap.apply(m[2]) + m[3], inner, flags=re.S)

    def spine_fix(m):
        plain = html_unescape(re.sub(r"<[^>]+>", "", wrap.strip(m[2]))).strip()
        return f'<header class="spine {spine_size(plain, lang)}"><h1{m[1]}>{fix(m[2], lang != "en")}</h1>'

    def head_fix(m):
        vertical = lang != "en" and (m[3].startswith("<span>") or 'class="tcy"' in m[3] or 'class="up"' in m[3])
        return f"<{m[1]}{m[2]}>{fix(m[3], vertical)}</{m[1]}>"

    body = re.sub(r'<header class="spine[^"]*">\s*<h1([^>]*)>(.*?)</h1>', spine_fix, body, flags=re.S)
    body = re.sub(r"<(h[2-4])\b([^>]*)>(.*?)</\1>", head_fix, body, flags=re.S)
    if lang == ZH:
        body = re.sub(r'(<a class="btn[^>]*>)(.*?)(</a>)', lambda m: m[1] + wrap.apply(m[2]) + m[3], body, flags=re.S)
    return text[:a] + body + text[b:]


# ---------- 清單 ----------
# 標記只在這裡產生；site.js 依 data-category／data-tags／data-search 等切換顯示，行程頁則搬動既有節點，都不重畫。

ARTICLE_ORDER = ["心得分享", "技術教學", "Podcast"]
TIMELINE_ORDER = ["社會倡議", "政策參與", "社會服務", "研習", "研究", "組織參與"]
PROJECT_ORDER = ["開源工具", "社群與機器人", "網站建置"]
ADVOCACY_ORDER = ["附議進行中", "政策研商", "持續倡議"]
EVENT_ORDER = ["擺攤駐點", "確定出席", "預計前往", "講者／志工", "非實體活動", "未出席"]


def box(hid: str, title: str, body: str, cls: str = "", attrs: str = "", tag: str = "section") -> str:
    """欄名＋內容。title 是已跳脫的 HTML。"""
    return (f'<{tag} class="box{" " + cls if cls else ""}" aria-labelledby="{hid}"{attrs}><h2 id="{hid}"><span>{title}</span></h2>'
            f'<div class="cell">{body}</div></{tag}>')


def table(caption: str, heads: list, rows: list, cls: str) -> str:
    """真正的表格；窄螢幕會用 CSS 改排成一筆一塊，所以把角色寫明，報讀器仍當表格讀。"""
    th = "".join(f'<th scope="col" role="columnheader">{esc(h)}</th>' for h in heads)
    return (f'<table class="reg {cls}" role="table"><caption class="sr-only">{caption}</caption>'
            f'<thead role="rowgroup"><tr role="row">{th}</tr></thead><tbody role="rowgroup">{"".join(rows)}</tbody></table>')


def td(inner: str, cls: str = "") -> str:
    return f'<td role="cell"{f" class={chr(34)}{cls}{chr(34)}" if cls else ""}>{inner}</td>'


def grouped(items: list, key) -> list:
    """保留順序分組。"""
    out = []
    for x in items:
        k = key(x)
        if not out or out[-1][0] != k:
            out.append((k, []))
        out[-1][1].append(x)
    return out


def chooser(c: Ctx, legend: str, items: list, field: str, order: list, more: str = "") -> str:
    """篩選表單：圈選格附筆數。沒有 JavaScript 時由 style.css 隱藏（見 HEAD_SCRIPT 的 data-js）。"""
    counts = Counter(x[field] for x in items if x.get(field))
    opts = vote(field, "", f'{esc(t(c.lang, "all"))} <b>{len(items)}</b>', True)
    opts += "".join(vote(field, v, f"{esc(label(c.lang, v))} <b>{counts[v]}</b>") for v in order if counts[v])
    return (f'<form class="choose" data-filter autocomplete="off"><fieldset><legend>{esc(t(c.lang, legend))}</legend><div class="votes">{opts}</div></fieldset>'
            f'{more}<p class="count" data-count></p></form>')


def article_chooser(articles: list, c: Ctx) -> str:
    counts = Counter(tg for a in articles if not a.get("adult") for tg in a.get("tags", []))
    zh = f' lang="{ZH}"' if c.foreign else ""
    opts = "".join(f'<option value="{esc(tag)}"{zh}>{esc(tag)}（{n}）</option>' for tag, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])))
    more = (f'<p class="find"><label for="article-search">{esc(t(c.lang, "searchArticles"))}</label>'
            f'<input id="article-search" name="q" type="search" autocomplete="off"></p>'
            f'<p class="find"><label for="article-tag">{esc(t(c.lang, "tagLabel"))}</label>'
            f'<select id="article-tag" name="tag"><option value="">{esc(t(c.lang, "tagAll"))}</option>{opts}</select></p>')
    return chooser(c, "filterArticles", articles, "category", ARTICLE_ORDER, more)


def article_link(a: dict, c: Ctx, vertical: bool = False) -> str:
    """外語版：有翻譯的文章用譯名並連到譯文；其餘標題維持中文（包 lang），並附「（中文）」提示。"""
    if not a.get("externalUrl") and c.has_article(a["slug"]):
        return f'<a href="{esc(c.lbase)}articles/{esc(a["slug"])}">{esc(tr(a, "title", c.lang)[0])}</a>'
    title = f'<span lang="{ZH}">{esc(a["title"])}</span>' if c.foreign else wrap.apply(esc(a["title"]), vertical)
    note = c.zh_note(c.foreign)
    if a.get("externalUrl"):
        return f'<a href="{esc(a["externalUrl"])}" target="_blank" rel="noopener"{c.zh_attr(c.foreign)}>{title}{note}{c.ext()}</a>'
    return f'<a href="{esc(c.rbase)}articles/{esc(a["slug"])}"{c.zh_attr(c.foreign)}>{title}{note}</a>'


def article_summary(a: dict, c: Ctx) -> str:
    if a.get("adult"):
        return f'<strong>18+</strong> {esc(t(c.lang, "adultSummary"))}'
    if c.has_article(a["slug"]):
        return tr_html(a, "summary", c.lang)
    return zh_span(a["summary"]) if c.foreign else esc(a["summary"])


def article_length(a: dict, c: Ctx) -> str:
    parts = []
    if a.get("readingTime"):
        parts.append(esc(t(c.lang, "readingTime", n=a["readingTime"])))
    if a.get("externalSite"):
        parts.append(tr_html(a, "externalSite", c.lang))
    return "<br>".join(parts)


def latest_item(a: dict, c: Ctx) -> str:
    """首頁最新文章。中文頁寬螢幕是直排，日期用中文數字。"""
    _y, m, d = (int(x) for x in a["date"].split("-"))
    day = f"{cn(m)}月{cn(d)}日" if c.lang == ZH else esc(t(c.lang, "dateMonthDay", **date_parts(c.lang, _y, m, d)))
    length = article_length(a, c).replace("<br>", "　")
    if c.lang == ZH:
        length = wrap.numbers(length)
    adult = ' data-adult' if a.get("adult") else ""
    return (f'<li{adult}><h3>{article_link(a, c, True)}</h3><p>{article_summary(a, c)}</p>'
            f'<p class="m"><time datetime="{esc(a["date"])}">{day}</time>　{esc(label(c.lang, a["category"]))}'
            f'{"　" + length if length else ""}</p></li>')


def articles_html(articles: list, c: Ctx) -> str:
    heads = [t(c.lang, k) for k in ("thDate", "thCategory", "thArticle", "thLength")]
    out = ""
    for (y, m), xs in grouped(articles, lambda a: tuple(int(x) for x in a["date"].split("-")[:2])):
        rows = []
        for a in xs:
            data = f' data-category="{esc(a["category"])}" data-tags="{esc("|".join(a.get("tags") or []))}"'
            if a.get("adult"):
                data += " data-adult"
            if c.foreign:   # 畫面上沒有的那個語言也要搜尋得到：沒翻譯的文章放譯名，有翻譯的放中文原題
                tx = a if c.has_article(a["slug"]) else (a.get("i18n") or {}).get(c.lang) or {}
                hidden = " ".join(v for v in (tx.get("title"), None if a.get("adult") else tx.get("summary")) if v)
                if hidden:
                    data += f' data-search="{esc(hidden)}"'
            day = f'{int(a["date"][5:7])}/{int(a["date"][8:])}'
            rows.append(f'<tr role="row"{data}>' + td(f'<time datetime="{esc(a["date"])}">{day}</time>', "date")
                        + td(esc(label(c.lang, a["category"])), "kind")
                        + td(f"<h3>{article_link(a, c)}</h3><p>{article_summary(a, c)}</p>", "main")
                        + td(article_length(a, c), "len") + "</tr>")
        title = period(c.lang, y, m)
        out += box(f"m{y}{m:02d}", title, table(esc(t(c.lang, "capArticles", t=t(c.lang, "dateMonthYear", **date_parts(c.lang, y, m, 1)))), heads, rows, "arts"),
                   "flush", " data-group")
    return out or f'<p class="open">{esc(t(c.lang, "noArticles"))}</p>'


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


def action_btn(item: dict, j: int, c: Ctx, of: str = "") -> str:
    """of：同一頁有好幾個同名連結時，補給報讀器聽的對象。"""
    lnk = item["links"][j]
    cls = "btn main" if lnk.get("primary") else "btn"
    text = link_label(item, j, c) + (f'<span class="sr-only">{esc(t(c.lang, "srSep"))}{of}</span>' if of else "")
    if lnk.get("path"):
        href, zh_only = c.href(lnk["path"])
        return f'<a class="{cls}" href="{esc(href)}"{c.zh_attr(zh_only)}>{text}{c.zh_note(zh_only)}</a>'
    return f'<a class="{cls}" href="{esc(lnk["url"])}" target="_blank" rel="noopener">{text}{c.ext()}</a>'


def acts(item: dict, c: Ctx, of: str = "", more: str = "") -> str:
    btns = "".join(action_btn(item, j, c, of) for j in range(len(item.get("links", [])))) + more
    return f'<p class="acts">{btns}</p>' if btns else ""


def list_html(item: dict, field: str, c: Ctx) -> list[str]:
    vals, fb = tr(item, field, c.lang)
    return [zh_span(v) if fb else esc(v) for v in (vals or [])]


def project_item(p: dict, c: Ctx) -> str:
    badges = ([tr_html(p, "highlight", c.lang)] if p.get("highlight") else []) + list_html(p, "badges", c)
    title = tr_html(p, "title", c.lang)
    badge_html = f'<p class="badges">{"　".join(badges)}</p>' if badges else ""
    return (f'<li data-category="{esc(p["category"])}"><p class="kind">{esc(label(c.lang, p["category"]))}</p><h2>{title}</h2>'
            f'{badge_html}<p>{tr_html(p, "summary", c.lang)}</p>{acts(p, c, title)}</li>')


def advocacy_item(item: dict, c: Ctx) -> str:
    slug, title = esc(item["slug"]), tr_html(item, "title", c.lang)
    rows = []
    vals, fb = tr(item, "milestones", c.lang)
    for m in vals:
        when, sep, what = re.match(r"([^：:]{1,24})?(：|: )?(.*)", m, re.S).groups()   # 「2026/09/26：內容」拆成日期與內容兩欄
        if not (when and sep):
            when, what = "", m
        wrap_zh = zh_span if fb else esc
        rows.append(f'<tr role="row">{td(esc(when), "date")}{td(wrap_zh(what))}</tr>')
    facts = [(t(c.lang, "evStage"), esc(label(c.lang, item["status"]))), (t(c.lang, "evTopic"), tr_html(item, "topic", c.lang)),
             (t(c.lang, "thUpdated"), f'<time datetime="{esc(item["updated"])}">{esc(item["updated"].replace("-", "/"))}</time>')]
    dl = "".join(f"<div><dt>{esc(k)}</dt><dd>{v}</dd></div>" for k, v in facts)
    prog = table(re.sub(r"<[^>]+>", "", t(c.lang, "capProgress", t=title)), [t(c.lang, "thDate"), t(c.lang, "thProgress")], rows, "steps-t")
    return box(f"{slug}-title", title, f'<dl class="form three">{dl}</dl><p class="say">{tr_html(item, "summary", c.lang)}</p>{prog}{acts(item, c)}',
               "plank", f' id="{slug}" data-category="{esc(item["status"])}"', "article")


def timeline_html(items: list, c: Ctx) -> str:
    heads = [t(c.lang, k) for k in ("thDate", "thKind", "thEntry", "thRole")]
    out = ""
    for y, xs in grouped(items, lambda i: int(i["date"][:4])):
        rows = []
        for i in xs:
            title = tr_html(i, "title", c.lang)
            if (i.get("url") or "").startswith("https://"):
                url, art = i["url"], i["url"].removeprefix(SITE_URL + "articles/")
                if art != url and c.has_article(art):
                    url = f"{SITE_URL}{PREFIX[c.lang]}articles/{art}"
                title = f'<a href="{esc(url)}" target="_blank" rel="noopener">{title}{c.ext()}</a>'
            rows.append(f'<tr role="row" data-category="{esc(i["category"])}">'
                        + td(f'<time datetime="{esc(i["date"])}">{esc(re.sub(r"^\d{4}/", "", i["display"]))}</time>', "date")
                        + td(esc(label(c.lang, i["category"])), "kind") + td(title, "main")
                        + td(tr_html(i, "role", c.lang) if i.get("role") else "", "len") + "</tr>")
        out += box(f"y{y}", period(c.lang, y), table(esc(t(c.lang, "capTimeline", y=y)), heads, rows, "past"), "flush year", " data-group")
    return out


# ---------- 行程 ----------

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
    return html_unescape(_ev_time_html(ev, ZH))


# 出席狀態 → 圈選格的樣子：圈選章、橫線、圓點；沒列到的是空格
EV_MARK = {"擺攤駐點": "yes", "確定出席": "yes", "講者／志工": "yes", "未出席": "no", "非實體活動": "na"}


def event_item(ev: dict, c: Ctx, solo: bool = False) -> str:
    """一場行程。solo：單場頁（標題在頁首，不重複；按鈕改連回全部行程）。"""
    d, lang, slug = _ev_date_obj(ev["date"]), c.lang, esc(ev["slug"])
    facts = [("evTime", _ev_time_html(ev, lang)), ("evPlace", tr_html(ev, "location", lang))]
    if ev.get("organizer"):
        facts.append(("evOrganizer", tr_html(ev, "organizer", lang)))
    dl = "".join(f"<div><dt>{esc(t(lang, k))}</dt><dd>{v}</dd></div>" for k, v in facts)
    note = ""   # 現場交流或未出席說明；未出席時不顯示現場交流（已不成立）
    if ev["status"] == "未出席":
        why = esc(t(lang, "srSep")) + tr_html(ev, "absentNote", lang) if ev.get("absentNote") else ""
        note = f'<p class="meetup"><strong>{esc(t(lang, "evAbsent"))}</strong>{why}</p>'
    elif ev.get("meetupNote"):
        note = f'<p class="meetup"><strong>{esc(t(lang, "evMeetup"))}</strong>{tr_html(ev, "meetupNote", lang)}</p>'
    sr = f'<span class="sr-only">{esc(t(lang, "srSep"))}{tr_html(ev, "title", lang)}</span>'
    if solo:
        more = (f'<a class="btn" href="{slug}" data-event-share>複製分享連結{sr}</a>'
                f'<a class="btn" href="../events#event-{slug}">查看全部行程</a>')
    else:
        more = f'<a class="btn" href="{esc(c.rbase)}events/{slug}"{c.zh_attr(c.foreign)} data-event-share>{esc(t(lang, "evShare"))}{c.zh_note(c.foreign)}{sr}</a>'
    title = "" if solo else f'<h3>{tr_html(ev, "title", lang)}</h3>'
    body = (f'<p class="day"><time datetime="{esc(ev["date"])}">{d.month}/{d.day}</time><span>{esc(t(lang, "boxWeek", **_dp(lang, d)))}</span></p>'
            f'<div class="what">{title}<dl class="form">{dl}</dl><p>{tr_html(ev, "summary", lang)}</p>{note}{acts(ev, c, more=more)}</div>'
            f'<p class="mark {EV_MARK.get(ev["status"], "maybe")}"><span>{esc(label(lang, ev["status"]))}</span><span>{esc(label(lang, ev["category"]))}</span><span data-rel hidden></span></p>')
    data = f' data-start="{esc(ev["date"])}" data-end="{esc(ev.get("endDate") or ev["date"])}"'
    if solo:
        return f'<div class="ev solo"{data}>{body}</div>'
    return f'<li class="ev" id="event-{slug}"{data} data-status="{esc(ev["status"])}" data-title="{esc(tr(ev, "title", lang)[0])}">{body}</li>'


def events_html(events: list, c: Ctx) -> str:
    """events：新到舊。沒有 JavaScript 時依月份全部列出；site.js 會把已結束的搬進收合區。"""
    out = ""
    for (y, m), xs in grouped(events, lambda e: tuple(int(x) for x in e["date"].split("-")[:2])):
        out += box(f"m{y}{m:02d}", period(c.lang, y, m), f'<ol class="evs">{"".join(event_item(e, c) for e in xs)}</ol>',
                   "flush", f' data-month="{y}-{m:02d}"')
    return out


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
        f'  <meta name="theme-color" content="#1a1b13" media="(prefers-color-scheme: dark)">\n'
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
        f'  <link rel="icon" type="image/svg+xml" href="../assets/img/favicon.svg">\n'
        f'  <link rel="apple-touch-icon" href="../assets/img/apple-touch-icon.png">\n'
        f'  <link rel="manifest" href="/manifest.webmanifest">\n'
        f'  <link rel="stylesheet" href="../assets/fonts/fonts.css?v={_asset_ver("assets/fonts/fonts.css")}">\n'
        f'  <link rel="stylesheet" href="../assets/css/style.css?v={css_ver}">\n'
        f'  {HEAD_SCRIPT}\n'
        f'</head>\n'
        f'<body>\n'
        f'  <a class="skip" href="#main">跳到主要內容</a>\n'
        f'  <div class="frame">\n'
        f'  {head_html}\n'
        f'\n'
        f'  <main id="main">\n'
        f'    <div class="inner">\n'
        f'      {spine(title, ZH)}\n'
        f'      <div class="body">\n'
        f'        {event_item(ev, c, solo=True)}\n'
        f'      </div>\n'
        f'    </div>\n'
        f'  </main>\n'
        f'\n'
        f'  {foot_html}\n'
        f'  </div>\n'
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
    words_before = wrap.CACHE.read_bytes()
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
        """檔名 → [(掛載點, 內容, 起訖標記)]"""
        L, F = (START, END), (FSTART, FEND)
        tl = sorted(timeline_data, key=lambda i: i["date"], reverse=True)
        return {
            "index.html": [("data-latest-articles", "".join(latest_item(a, c) for a in articles[:3]), L)],
            "articles.html": [("data-article-list", articles_html(articles, c), L), ("data-chooser", article_chooser(articles, c), F)],
            "timeline.html": [("data-timeline", timeline_html(tl, c), L), ("data-chooser", chooser(c, "filterTimeline", tl, "category", TIMELINE_ORDER), F)],
            "projects.html": [("data-project-list", "".join(project_item(p, c) for p in projects_data), L),
                              ("data-chooser", chooser(c, "filterProjects", projects_data, "category", PROJECT_ORDER), F)],
            "advocacy.html": [("data-advocacy-list", "".join(advocacy_item(it, c) for it in advocacy_data), L),
                              ("data-chooser", chooser(c, "filterAdvocacy", advocacy_data, "status", ADVOCACY_ORDER), F)],
            "events.html": [("data-events-list", events_html(events_sorted[::-1], c), L),
                            ("data-chooser", chooser(c, "filterEvents", events_sorted, "status", EVENT_ORDER), F)],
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
        if not check:
            wrap.learn(m[2] for m in HEAD_RE.finditer(new))
        new = polish(new, ZH)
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
            block = article_nav(p.stem, local, c)
            new, n = NAV_RE.subn(lambda m: block, new, count=1)
            if not n:
                sys.exit(f"{rel}：找不到 data-article-nav 掛載點")
            new = apply_toc(rel, new, c.lang)
            new = apply_hreflang(rel, new, hreflang_block(f"articles/{p.name}", domain))
            if c.foreign:   # 留言區與複製按鈕由 site.js 畫出，文字放在屬性裡，文章頁就不必另外抓 i18n.json
                new = re.sub(r'(<article class="article" data-slug="[^"]*")[^>]*>',
                             lambda m: f'{m[1]} data-copy="{esc(t(c.lang, "artCopy"))}" data-copied="{esc(t(c.lang, "artCopied"))}">', new, count=1)
                new = re.sub(r"<section data-giscus[^>]*>", f'<section data-giscus data-title="{esc(t(c.lang, "comments"))}">', new, count=1)
        new = apply_alert(new, alert_block(site, c) if current and not is_art else None)
        if not is_art and current:
            new = apply_hreflang(rel, new, hreflang_block(current, domain))
            if c.lang not in lists_by_lang:
                lists_by_lang[c.lang] = rendered_lists(c)
            for attr, inner, marks in lists_by_lang[c.lang].get(current, []):
                new = apply_marker_block(new, attr, inner, *marks)
        if not check:
            wrap.learn(m[2] for m in HEAD_RE.finditer(new))
        new = polish(new, c.lang)
        if new != old:
            stale.append(rel)
            if not check:
                p.write_text(new, encoding="utf-8")
                print(rel)
    if words_before != wrap.CACHE.read_bytes():
        print(wrap.CACHE.relative_to(ROOT).as_posix())
    if check and stale:
        print("靜態頁首頁尾或預渲染清單過期：", "、".join(stale), "（請執行 python3 authoring/build-static.py）", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
