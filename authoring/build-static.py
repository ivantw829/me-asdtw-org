#!/usr/bin/env python3
"""把「不需要 JS 也該看得到」的共用區塊與清單靜態寫進 HTML，讓爬蟲、閱讀模式、Freego 無障礙掃描與不執行 JS 的讀者都看得到完整內容。

1. 頁首、次導覽與頁尾：
   - 每個根目錄頁面與 articles/*.html 的 <header data-site-header>…</header>、<footer data-site-footer>…</footer>
     依 authoring/site.json 重寫（主導覽、多欄頁尾網站地圖、社群連結、友站、聲明）。
   - 屬於群組頁面的 <nav data-site-subnav …>…</nav> 依 authoring/site.json 的 subnavs 重寫。
   - 各寫成單行，讓 merge-main.py 能從衝突區塊辨認出它們是產物。
2. 靜態預渲染清單（<!--lists:start--> … <!--lists:end-->）：
   - index.html（最新 3 篇文章）
   - articles.html（全部文章卡片 + <!--tags:start-->…<!--tags:end--> 全部主題標籤索引）
   - timeline.html（完整經歷時間軸）
   - projects.html（完整專案與作品卡片）
   - advocacy.html（完整倡議議題追蹤卡片）
   卡片結構與 assets/js/site.js 完全一致：JS 載入後接手篩選與搜尋，畫面不會跳動。
3. 上一篇／下一篇：articles/*.html 的 data-article-nav 元素（僅限本站全文文章）。

用法：python3 authoring/build-static.py [--check]   （--check 只檢查是否最新，過期回傳 1）
"""
from __future__ import annotations
from collections import Counter
import datetime as dt
import hashlib
import json
import pathlib
import re
import sys
import urllib.parse

from siteurl import clean

ROOT = pathlib.Path(__file__).resolve().parent.parent
START, END = "<!--lists:start-->", "<!--lists:end-->"
TSTART, TEND = "<!--tags:start-->", "<!--tags:end-->"
EMPTY = '<p class="empty">還沒有文章，敬請期待。</p>'
HEADER_RE = re.compile(r"<header\b[^>]*\bdata-site-header\b[^>]*>.*?</header>", re.S)
SUBNAV_RE = re.compile(r"<nav\b[^>]*\bdata-site-subnav\b[^>]*>.*?</nav>", re.S)
FOOTER_RE = re.compile(r"<footer\b[^>]*\bdata-site-footer\b[^>]*>.*?</footer>", re.S)
NAV_RE = re.compile(r"<(nav|div)\b[^>]*\bdata-article-nav\b[^>]*>.*?</\1>", re.S)


def esc(s: str) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&#39;"))


# ---------- 頁首／次導覽／頁尾 ----------

def link(item: dict, base: str) -> str:
    if item.get("path"):
        return f'<a href="{esc(clean(base + item["path"]))}">{esc(item["label"])}</a>'
    return f'<a href="{esc(item["href"])}" target="_blank" rel="noopener">{esc(item["label"])}</a>'


def header(site: dict, base: str, current: str | None, is_detail: bool = False) -> str:
    nav_parts = []
    for n in site["nav"]:
        attr = ""
        if not is_detail and n["path"] == current:
            attr = ' aria-current="page"'
        elif (is_detail and n["path"] == current) or (current and current in n.get("children", [])):
            attr = ' class="is-section"'
        nav_parts.append(f'<a href="{esc(clean(base + n["path"]))}"{attr}>{esc(n["label"])}</a>')
    nav = "".join(nav_parts)
    return (f'<header class="site-header" data-site-header><div class="wrap">'
            f'<a class="brand" href="{esc(clean(base + "index.html"))}">{esc(site["name"])}</a>'
            f'<nav class="nav" aria-label="主要導覽">{nav}</nav>'
            f'<button class="theme-toggle" type="button" aria-label="切換深色模式"></button>'
            f'</div></header>')


def subnav_for(site: dict, base: str, current: str | None) -> str | None:
    if not current:
        return None
    cur = ' aria-current="page"'
    for group in site.get("subnavs", []):
        paths = [it["path"] for it in group["items"]]
        if current in paths:
            items = "".join(
                f'<a href="{esc(clean(base + it["path"]))}"{cur if it["path"] == current else ""}>{esc(it["label"])}</a>'
                for it in group["items"]
            )
            return f'<nav class="subnav" data-site-subnav aria-label="{esc(group["label"])}">{items}</nav>'
    return None


def footer(site: dict, base: str, year: str) -> str:
    cols = []
    email = site.get("email", "ouob@duck.com")
    tagline = site.get("tagline", "多元平權倡議者")
    cols.append(
        f'<div class="footer-col">'
        f'<p class="footer-brand-name">{esc(site["name"])}</p>'
        f'<p class="footer-tagline">{esc(tagline)}</p>'
        f'<div class="footer-cta">'
        f'<a class="btn btn-sm btn-primary" href="{base}sponsor">贊助行動</a>'
        f'<a class="btn btn-sm" href="mailto:{esc(email)}">寄信聯絡</a>'
        f'</div></div>'
    )
    for idx, group in enumerate(site.get("footerNav", [])):
        hid = f"footer-nav-{idx}"
        lis = "".join(f'<li>{link(it, base)}</li>' for it in group["items"])
        cols.append(
            f'<nav class="footer-col" aria-labelledby="{hid}">'
            f'<h2 class="footer-heading" id="{hid}">{esc(group["title"])}</h2>'
            f'<ul class="footer-list">{lis}</ul></nav>'
        )
    social_lis = "".join(f'<li>{link(l, base)}</li>' for l in site["links"])
    cols.append(
        f'<div class="footer-col">'
        f'<h2 class="footer-heading">社群與訂閱</h2>'
        f'<ul class="footer-list">{social_lis}</ul></div>'
    )
    friends = "".join(link(l, base) for l in site["friends"])
    lic = "".join(esc(x) if isinstance(x, str) else link(x, base) for x in site["license"])
    return (f'<footer class="site-footer" data-site-footer><div class="wrap">'
            f'<div class="footer-grid">{"".join(cols)}</div>'
            f'<div class="footer-friends"><span class="footer-label">友站</span>{friends}</div>'
            f'<div class="footer-legal">'
            f'<small>{esc(site["disclaimer"])}</small>'
            f'<small>{lic}</small>'
            f'<small>© <span data-year>{year}</span> {esc(site["name"])}</small>'
            f'</div></div></footer>')


def shell_pages():
    """(相對路徑, 連結前綴, 目前頁面檔名, 是否為文章內頁)"""
    for p in sorted(ROOT.glob("*.html")):
        if p.name == "404.html":
            yield p.name, "/", None, False
        else:
            yield p.name, "", p.name, False
    for p in sorted((ROOT / "articles").glob("*.html")):
        yield f"articles/{p.name}", "../", "articles.html", True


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


# ---------- 上一篇／下一篇 ----------

def article_nav(slug: str, local: list) -> str:
    """local：本站全文文章（新到舊）。沒有可連的文章時用空的 <div>：空的 <nav> 過不了無障礙檢測。"""
    i = next((n for n, a in enumerate(local) if a["slug"] == slug), None)
    links = ""
    if i is not None:
        for cls, label, j in (("prev", "← 上一篇", i + 1), ("next", "下一篇 →", i - 1)):
            if 0 <= j < len(local):
                links += (f'<a class="{cls}" href="../articles/{esc(local[j]["slug"])}">'
                          f'<small>{label}</small>{esc(local[j]["title"])}</a>')
    if not links:
        return "<div data-article-nav></div>"
    return f'<nav class="article-nav" data-article-nav aria-label="上一篇與下一篇">{links}</nav>'


# ---------- 卡片與清單渲染（與 site.js 結構一致） ----------

def fmt_date(iso: str) -> str:
    y, m, d = iso.split("-")
    return f"{y} 年 {int(m)} 月 {int(d)} 日"


def card(a: dict) -> str:
    cover = f'<img class="card-cover" src="{esc(a["cover"])}" alt="" aria-hidden="true" loading="lazy">' if a.get("cover") and not a.get("adult") else ""
    rt = f' · 約 {a["readingTime"]} 分鐘' if a.get("readingTime") else ""
    site = f' · {esc(a["externalSite"])}' if a.get("externalSite") else ""
    summary = "此文章含成人內容，需年滿 18 歲才能閱讀。" if a.get("adult") else esc(a.get("summary", ""))
    chips = ""
    if a.get("adult"):
        chips += '<span class="tag tag-adult">18+</span>'
    if a.get("category"):
        chips += f'<a class="tag" href="articles?category={urllib.parse.quote(a["category"], safe="")}">{esc(a["category"])}</a>'
    cover = f"\n    {cover}" if cover else ""
    title_link = (f'<a href="{esc(a["externalUrl"])}" target="_blank" rel="noopener">{esc(a["title"])} <span aria-hidden="true">↗</span><span class="sr-only">（另開新視窗）</span></a>'
                  if a.get("externalUrl") else f'<a href="articles/{esc(a["slug"])}">{esc(a["title"])}</a>')
    return (f'<article class="card">{cover}\n    <div class="meta">{fmt_date(a["date"])}{rt}{site}</div>\n'
            f'    <h3>{title_link}</h3>\n    <p>{summary}</p>\n'
            f'    <div class="chips">{chips}</div>\n  </article>')


def tag_index_html(articles: list) -> str:
    counts = Counter(t for a in articles if not a.get("adult") for t in a.get("tags", []))
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return "".join(
        f'<a class="tag" href="articles?tag={urllib.parse.quote(tag, safe="")}">{esc(tag)} <span class="tag-count">{cnt}</span></a>'
        for tag, cnt in ordered
    )


def action_btn(lnk: dict, base: str = "") -> str:
    cls = "btn btn-sm btn-primary" if lnk.get("primary") else "btn btn-sm"
    if lnk.get("path"):
        return f'<a class="{cls}" href="{esc(clean(base + lnk["path"]))}">{esc(lnk["label"])}</a>'
    return (f'<a class="{cls}" href="{esc(lnk["url"])}" target="_blank" rel="noopener">'
            f'{esc(lnk["label"])} <span aria-hidden="true">↗</span><span class="sr-only">（另開新視窗）</span></a>')


def project_card(p: dict) -> str:
    badges = f'<span class="chip chip-neutral">{esc(p["category"])}</span>'
    if p.get("highlight"):
        badges += f'<span class="chip chip-hot">{esc(p["highlight"])}</span>'
    for b in p.get("badges", []):
        badges += f'<span class="chip">{esc(b)}</span>'
    actions = "".join(action_btn(l) for l in p.get("links", []))
    actions_html = f'<div class="card-actions">{actions}</div>' if actions else ""
    return (f'<article class="panel-card">'
            f'<div class="card-top">{badges}</div>'
            f'<h3>{esc(p["title"])}</h3>'
            f'<p>{esc(p["summary"])}</p>'
            f'{actions_html}'
            f'</article>')


def advocacy_card(item: dict) -> str:
    st = item["status"]
    st_cls = "chip chip-hot" if st == "附議進行中" else ("chip" if st == "政策研商" else "chip chip-neutral")
    upd = item["updated"].replace("-", "/")
    top = (f'<span class="{st_cls}">{esc(st)}</span>'
           f'<span class="chip">{esc(item["topic"])}</span>'
           f'<span class="card-date">更新：{esc(upd)}</span>')
    ms = "".join(f'<li>{esc(m)}</li>' for m in item.get("milestones", []))
    actions = "".join(action_btn(l) for l in item.get("links", []))
    return (f'<article class="panel-card">'
            f'<div class="card-top">{top}</div>'
            f'<h3>{esc(item["title"])}</h3>'
            f'<p>{esc(item["summary"])}</p>'
            f'<ul class="milestone-list">{ms}</ul>'
            f'<div class="card-actions">{actions}</div>'
            f'</article>')


def timeline_html(items: list) -> str:
    shown = sorted(items, key=lambda i: i["date"], reverse=True)
    years = list(dict.fromkeys(i["date"][:4] for i in shown))
    parts = []
    for y in years:
        lis = []
        for i in shown:
            if not i["date"].startswith(y):
                continue
            url = i.get("url") or ""
            title = (f'<a href="{esc(url)}" target="_blank" rel="noopener">{esc(i["title"])} <span aria-hidden="true">↗</span><span class="sr-only">（另開新視窗）</span></a>'
                     if url.startswith("https://") else esc(i["title"]))
            role = f'\n            <div class="tl-role">{esc(i["role"])}</div>' if i.get("role") else ""
            lis.append(
                f'<li class="tl-item">\n'
                f'            <div class="tl-meta"><span>{esc(i["display"])}</span><span class="chip">{esc(i["category"])}</span></div>\n'
                f'            <div class="tl-title">{title}</div>{role}\n'
                f'          </li>'
            )
        parts.append(f'<h2 class="tl-year">{y}</h2><ol class="tl-list">{"".join(lis)}</ol>')
    return "".join(parts) or '<p class="empty">沒有符合的項目。</p>'


WEEKDAYS = "一二三四五六日"


def _ev_date_obj(iso: str) -> dt.date:
    y, m, d = (int(x) for x in iso.split("-"))
    return dt.date(y, m, d)


def _ev_weekday(iso: str) -> str:
    return WEEKDAYS[_ev_date_obj(iso).weekday()]


def _ev_time_text(ev: dict) -> str:
    d = _ev_date_obj(ev["date"])
    w = WEEKDAYS[d.weekday()]
    base = f"{d.year} 年 {d.month} 月 {d.day} 日（{w}）"
    if ev.get("endDate") and ev["endDate"] != ev["date"]:
        ed = _ev_date_obj(ev["endDate"])
        ew = WEEKDAYS[ed.weekday()]
        if ed.year == d.year:
            base += f"–{ed.month} 月 {ed.day} 日（{ew}）"
        else:
            base += f"–{ed.year} 年 {ed.month} 月 {ed.day} 日（{ew}）"
    if ev.get("timeNote"):
        return f"{base}{ev['timeNote']}"
    if ev.get("startTime") and ev.get("endTime"):
        return f"{base}{ev['startTime']}–{ev['endTime']}"
    if ev.get("startTime"):
        return f"{base}{ev['startTime']} 開始"
    return base


def event_card(ev: dict) -> str:
    d = _ev_date_obj(ev["date"])
    w = WEEKDAYS[d.weekday()]
    st = ev["status"]
    st_cls = "chip chip-hot" if st in ("擺攤駐點", "確定出席") else ("chip chip-teal" if st == "講者／志工" else ("chip chip-neutral" if st == "非實體活動" else "chip"))
    top = (f'<span class="{st_cls}">{esc(st)}</span>'
           f'<span class="chip">{esc(ev["category"])}</span>'
           f'<span class="card-date">{d.year}/{d.month:02d}/{d.day:02d}（{w}）</span>')
    meta_rows = [
        f'<div><dt>時間</dt><dd>{esc(_ev_time_text(ev))}</dd></div>',
        f'<div><dt>地點</dt><dd>{esc(ev["location"])}</dd></div>',
    ]
    if ev.get("organizer"):
        meta_rows.append(f'<div><dt>主辦</dt><dd>{esc(ev["organizer"])}</dd></div>')
    meetup = f'<p class="event-meetup"><strong>現場交流：</strong>{esc(ev["meetupNote"])}</p>' if ev.get("meetupNote") else ""
    actions = "".join(action_btn(l) for l in ev.get("links", []))
    share = (f'<a class="btn btn-sm" href="events/{esc(ev["slug"])}" data-event-share>分享連結'
             f'<span class="sr-only">：{esc(ev["title"])}</span></a>')
    return (f'<article class="panel-card event-card" id="event-{esc(ev["slug"])}" data-event-date="{esc(ev["date"])}">'
            f'<div class="event-date-box" aria-hidden="true">'
            f'<span class="event-date-month">{d.month} 月</span>'
            f'<span class="event-date-day">{d.day:02d}</span>'
            f'<span class="event-date-week">週{w}</span>'
            f'</div>'
            f'<div class="event-body">'
            f'<div class="card-top">{top}</div>'
            f'<h3>{esc(ev["title"])}</h3>'
            f'<dl class="event-meta">{"".join(meta_rows)}</dl>'
            f'<p>{esc(ev["summary"])}</p>'
            f'{meetup}'
            f'<div class="card-actions">{actions}{share}</div>'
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
        if ev.get("meetupNote"):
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
            "END:VEVENT",
        ])
    lines.append("END:VCALENDAR")
    return "\r\n".join(_ics_fold(l) for l in lines) + "\r\n"


def _asset_ver(rel: str) -> str:
    return hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()[:8]


def _ld_json(obj: dict) -> str:
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def event_page(ev: dict, site: dict, domain: str, year: str, css_ver: str, js_ver: str) -> str:
    d = _ev_date_obj(ev["date"])
    w = WEEKDAYS[d.weekday()]
    slug = ev["slug"]
    title = ev["title"]
    site_name = site["name"]
    time_text = _ev_time_text(ev)
    short_loc = ev.get("shortLocation") or ev["location"]
    desc = f"{time_text}｜{short_loc}。{ev['summary']}"
    url = f"https://{domain}/events/{slug}"
    img = f"https://{domain}/images/og/events/{slug}.jpg"
    img_alt = f"{title}｜{time_text}（{short_loc}）"

    st = ev["status"]
    st_cls = "chip chip-hot" if st in ("擺攤駐點", "確定出席") else ("chip chip-teal" if st == "講者／志工" else ("chip chip-neutral" if st == "非實體活動" else "chip"))
    top = (f'<span class="{st_cls}">{esc(st)}</span>'
           f'<span class="chip">{esc(ev["category"])}</span>'
           f'<span class="card-date">{d.year}/{d.month:02d}/{d.day:02d}（{w}）</span>')
    meta_rows = [
        f'<div><dt>時間</dt><dd>{esc(time_text)}</dd></div>',
        f'<div><dt>地點</dt><dd>{esc(ev["location"])}</dd></div>',
    ]
    if ev.get("organizer"):
        meta_rows.append(f'<div><dt>主辦</dt><dd>{esc(ev["organizer"])}</dd></div>')
    meetup = f'\n            <p class="event-meetup"><strong>現場交流：</strong>{esc(ev["meetupNote"])}</p>' if ev.get("meetupNote") else ""
    actions = "".join(action_btn(l, "../") for l in ev.get("links", []))
    share = (f'<a class="btn btn-sm" href="{esc(slug)}" data-event-share>複製分享連結'
             f'<span class="sr-only">：{esc(title)}</span></a>')
    back_btn = f'<a class="btn btn-sm" href="../events#event-{esc(slug)}">查看全部行程</a>'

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

    head_html = header(site, "../", "events.html", True)
    foot_html = footer(site, "../", year)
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
        f'  <meta name="robots" content="index, follow, max-image-preview:large">\n'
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
        f'  <script type="application/ld+json">{_ld_json(ld_event)}</script>\n'
        f'  <script type="application/ld+json">{_ld_json(ld_crumb)}</script>\n'
        f'  <link rel="alternate" type="application/atom+xml" title="{esc(site_name)}｜文章" href="https://{esc(domain)}/feed.xml">\n'
        f'  <link rel="icon" href="../favicon.ico" sizes="48x48">\n'
        f'  <link rel="icon" href="../assets/img/favicon.png">\n'
        f'  <link rel="apple-touch-icon" href="../assets/img/apple-touch-icon.png">\n'
        f'  <link rel="preconnect" href="https://fonts.googleapis.com">\n'
        f'  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>\n'
        f'  <link href="https://fonts.googleapis.com/css2?family=Noto+Sans+TC:wght@400;500;700&family=Noto+Serif+TC:wght@500;700&display=swap" rel="stylesheet">\n'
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
        f'        <p class="eyebrow">EVENT</p>\n'
        f'        <h1 class="page-title">{esc(title)}</h1>\n'
        f'      </div>\n'
        f'\n'
        f'      <section class="section section--tight" aria-label="活動詳情">\n'
        f'        <article class="panel-card event-card" data-event-date="{esc(ev["date"])}">\n'
        f'          <div class="event-date-box" aria-hidden="true">\n'
        f'            <span class="event-date-month">{d.month} 月</span>\n'
        f'            <span class="event-date-day">{d.day:02d}</span>\n'
        f'            <span class="event-date-week">週{w}</span>\n'
        f'          </div>\n'
        f'          <div class="event-body">\n'
        f'            <div class="card-top">{top}</div>\n'
        f'            <dl class="event-meta">{"".join(meta_rows)}</dl>\n'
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


def apply_marker_block(text: str, attr: str, inner: str, start_m: str = START, end_m: str = END) -> str:
    block = f"{start_m}{inner}{end_m}"
    rx = re.compile(rf"({re.escape(attr)}[^>]*>){re.escape(start_m)}.*?{re.escape(end_m)}", re.S)
    if rx.search(text):
        return rx.sub(lambda m: m.group(1) + block, text, count=1)
    new, n = re.subn(rf"({re.escape(attr)}[^>]*>).*?(</div>)",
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
    year = max((a.get("updated") or a["date"] for a in data), default="2026")[:4]
    local = [a for a in articles if not a.get("externalUrl")]

    EMPTY_EVENTS = '<p class="empty">目前沒有排定的公開線下活動，歡迎先追蹤社群接收最新動態。</p>'
    rendered_lists = {
        "index.html": ("data-latest-articles", "".join(card(a) for a in articles[:3]) or EMPTY),
        "articles.html": ("data-article-list", "".join(card(a) for a in articles) or EMPTY),
        "timeline.html": ("data-timeline", timeline_html(timeline_data)),
        "projects.html": ("data-project-list", "".join(project_card(p) for p in projects_data)),
        "advocacy.html": ("data-advocacy-list", "".join(advocacy_card(it) for it in advocacy_data)),
        "events.html": ("data-events-list", "".join(event_card(ev) for ev in events_sorted) or EMPTY_EVENTS),
    }
    tags_html = tag_index_html(articles)

    stale = []
    ics_path = ROOT / "events.ics"
    ics_new = build_ics(events_sorted, site["name"], domain).encode("utf-8")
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

    for rel, base, current, is_art in shell_pages():
        p = ROOT / rel
        old = p.read_text(encoding="utf-8")
        sub = None if is_art else subnav_for(site, base, current)
        new = apply_shell(rel, old, header(site, base, current, is_art), sub, footer(site, base, year))
        if is_art:
            block = article_nav(p.stem, local)
            new, n = NAV_RE.subn(lambda m: block, new, count=1)
            if not n:
                sys.exit(f"{rel}：找不到 data-article-nav 掛載點")
        if rel in rendered_lists:
            attr, inner = rendered_lists[rel]
            new = apply_marker_block(new, attr, inner)
        if rel == "articles.html" and "data-tag-index" in new:
            new = apply_marker_block(new, "data-tag-index", tags_html, TSTART, TEND)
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
