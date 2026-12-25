#!/usr/bin/env python3
"""網站品質與 WCAG 2.1 AA 無障礙檢查（只用標準函式庫）。本機 pre-commit hook 與 CI 都會執行。

用法：python3 authoring/check.py
有任何錯誤會以非 0 狀態結束。
"""
from __future__ import annotations
import html
import json
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "authoring"))
from i18n import ZH, LANGS, PREFIX, OG_LOCALE, TRANSLATABLE, esc, fmt_date, label, lang_of, t as tx, tr  # noqa: E402
from siteurl import article_exists, article_pages, locale_article_pages  # noqa: E402

errors: list[str] = []
# 多語頁面：英文 en/、日文 ja/，檔名與根目錄中文頁相同
LOCALE_PAGES = [p for lg in LANGS if lg != ZH for p in sorted((ROOT / PREFIX[lg]).glob("*.html"))]
# 中文文章與手寫的譯文（en/articles/、ja/articles/）
LOCALE_ARTICLES = locale_article_pages()
ARTICLE_FILES = article_pages() + LOCALE_ARTICLES


def err(msg: str) -> None:
    errors.append(msg)


def load_json(rel: str):
    try:
        return json.loads((ROOT / rel).read_text(encoding="utf-8"))
    except FileNotFoundError:
        err(f"{rel}：檔案不存在")
    except json.JSONDecodeError as e:
        err(f"{rel}：JSON 格式錯誤（{e}）")
    return []


SLUG = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME = re.compile(r"^(?:[01]\d|2[0-3]):[0-5]\d$")
PUBLISH_AT = re.compile(r"^(\d{4}-\d{2}-\d{2})T(?:[01]\d|2[0-3]):[0-5]\d\+08:00$")
ARTICLE_CATEGORIES = {"心得分享", "技術教學", "Podcast"}
CATEGORIES = {"社會倡議", "政策參與", "社會服務", "研習", "研究", "組織參與"}
PROJECT_CATEGORIES = {"開源工具", "社群與機器人", "網站建置"}
ADVOCACY_STATUSES = {"附議進行中", "政策研商", "持續倡議"}
EVENT_STATUSES = {"確定出席", "預計前往", "擺攤駐點", "講者／志工", "非實體活動", "未出席"}
EVENT_CATEGORIES = {"市集與擺攤", "集會遊行", "座談講座", "社群聚會", "其他活動"}

# ---------- 1. 資料檔 ----------
articles = load_json("data/articles.json")
timeline = load_json("data/timeline.json")
projects = load_json("data/projects.json")
advocacy = load_json("data/advocacy.json")
events = load_json("data/events.json")

seen = set()
for i, a in enumerate(articles):
    where = f"data/articles.json[{i}]"
    for k in ("slug", "title", "date", "tags", "summary"):
        if not a.get(k):
            err(f"{where}：缺少欄位 {k}")
    slug = a.get("slug", "")
    if slug and not SLUG.match(slug):
        err(f"{where}：slug「{slug}」只能用小寫英數與連字號")
    if slug in seen:
        err(f"{where}：slug「{slug}」重複")
    seen.add(slug)
    if a.get("date") and not DATE.match(a["date"]):
        err(f"{where}：date 格式必須是 YYYY-MM-DD")
    if a.get("category") not in ARTICLE_CATEGORIES:
        err(f"{where}：category「{a.get('category')}」不在允許清單 {sorted(ARTICLE_CATEGORIES)}")
    if not isinstance(a.get("tags", []), list):
        err(f"{where}：tags 必須是陣列")
    if a.get("updated"):
        if not DATE.match(a["updated"]):
            err(f"{where}：updated 格式必須是 YYYY-MM-DD")
        elif a.get("date") and a["updated"] < a["date"]:
            err(f"{where}：updated 不能早於 date")
    if a.get("cover") and not (ROOT / a["cover"]).exists():
        err(f"{where}：cover 檔案不存在（{a['cover']}）")
    if a.get("externalUrl") and not str(a["externalUrl"]).startswith("https://"):
        err(f"{where}：externalUrl 必須以 https:// 開頭")
    if "moved" in a and (a["moved"] is not True or not a.get("externalUrl")):
        err(f"{where}：moved 只能是 true，而且要有 externalUrl（文章搬去的網址）")
    if "publishAt" in a:  # 排程發布：到期前等同草稿，由 scheduled-publish.yml 公開（已過期但尚未公開不算錯）
        pa = str(a["publishAt"])
        m = PUBLISH_AT.match(pa)
        if not m:
            err(f"{where}：publishAt「{pa}」格式必須是 YYYY-MM-DDTHH:MM+08:00")
        elif a.get("date") and a["date"] != m.group(1):
            err(f"{where}：date 必須等於 publishAt 的日期（{m.group(1)}），公開時才不必重產分享圖")
        if not a.get("draft"):
            err(f"{where}：有 publishAt 的文章必須同時是 draft: true（公開後兩者會一起移除）")
        if a.get("externalUrl"):
            err(f"{where}：外連卡片（externalUrl）不支援排程發布")

for i, t in enumerate(timeline):
    where = f"data/timeline.json[{i}]"
    for k in ("date", "display", "category", "title"):
        if not t.get(k):
            err(f"{where}：缺少欄位 {k}")
    if t.get("date") and not DATE.match(t["date"]):
        err(f"{where}：date 格式必須是 YYYY-MM-DD")
    if t.get("category") and t["category"] not in CATEGORIES:
        err(f"{where}：category「{t['category']}」不在允許清單 {sorted(CATEGORIES)}")
    if t.get("url") and not t["url"].startswith("https://"):
        err(f"{where}：url 必須以 https:// 開頭")

draft_slugs = {a["slug"] for a in articles if a.get("draft")}


def check_item_links(where: str, links: list, allow_empty: bool = False) -> None:
    if not isinstance(links, list) or (not allow_empty and not links):
        err(f"{where}：links 必須是{'陣列' if allow_empty else '非空陣列'}")
        return
    for j, lnk in enumerate(links):
        lw = f"{where}.links[{j}]"
        if not lnk.get("label"):
            err(f"{lw}：缺少 label")
        if lnk.get("url"):
            if not str(lnk["url"]).startswith("https://"):
                err(f"{lw}：url 必須以 https:// 開頭")
        elif lnk.get("path"):
            p = re.split(r"[?#]", str(lnk["path"]))[0]
            if not (ROOT / p).exists():
                err(f"{lw}：找不到站內路徑「{lnk['path']}」")
            if p.startswith("articles/") and pathlib.Path(p).stem in draft_slugs:
                err(f"{lw}：不可連結到草稿文章「{p}」")
        else:
            err(f"{lw}：必須提供 url 或 path")


seen_proj = set()
for i, p in enumerate(projects):
    where = f"data/projects.json[{i}]"
    for k in ("slug", "title", "category", "summary"):
        if not p.get(k):
            err(f"{where}：缺少欄位 {k}")
    pslug = p.get("slug", "")
    if pslug and not SLUG.match(pslug):
        err(f"{where}：slug「{pslug}」只能用小寫英數與連字號")
    if pslug in seen_proj:
        err(f"{where}：slug「{pslug}」重複")
    seen_proj.add(pslug)
    if p.get("category") not in PROJECT_CATEGORIES:
        err(f"{where}：category「{p.get('category')}」不在允許清單 {sorted(PROJECT_CATEGORIES)}")
    check_item_links(where, p.get("links", []), allow_empty=True)

seen_adv = set()
for i, it in enumerate(advocacy):
    where = f"data/advocacy.json[{i}]"
    for k in ("slug", "title", "status", "topic", "updated", "summary", "milestones", "links"):
        if not it.get(k):
            err(f"{where}：缺少欄位 {k}")
    aslug = it.get("slug", "")
    if aslug and not SLUG.match(aslug):
        err(f"{where}：slug「{aslug}」只能用小寫英數與連字號")
    if aslug in seen_adv:
        err(f"{where}：slug「{aslug}」重複")
    seen_adv.add(aslug)
    if it.get("status") not in ADVOCACY_STATUSES:
        err(f"{where}：status「{it.get('status')}」不在允許清單 {sorted(ADVOCACY_STATUSES)}")
    if it.get("updated") and not DATE.match(it["updated"]):
        err(f"{where}：updated 格式必須是 YYYY-MM-DD")
    if not isinstance(it.get("milestones"), list) or not it.get("milestones"):
        err(f"{where}：milestones 必須是非空陣列")
    check_item_links(where, it.get("links", []))

seen_ev = set()
for i, ev in enumerate(events):
    where = f"data/events.json[{i}]"
    for k in ("slug", "title", "date", "status", "category", "location", "summary"):
        if not ev.get(k):
            err(f"{where}：缺少欄位 {k}")
    eslug = ev.get("slug", "")
    if eslug and not SLUG.match(eslug):
        err(f"{where}：slug「{eslug}」只能用小寫英數與連字號")
    if eslug in seen_ev:
        err(f"{where}：slug「{eslug}」重複")
    seen_ev.add(eslug)
    if ev.get("date") and not DATE.match(ev["date"]):
        err(f"{where}：date 格式必須是 YYYY-MM-DD")
    if ev.get("endDate"):
        if not DATE.match(ev["endDate"]):
            err(f"{where}：endDate 格式必須是 YYYY-MM-DD")
        elif ev.get("date") and ev["endDate"] < ev["date"]:
            err(f"{where}：endDate 不能早於 date")
    for tk in ("startTime", "endTime"):
        if ev.get(tk) and not TIME.match(ev[tk]):
            err(f"{where}：{tk} 格式必須是 HH:MM")
    if ev.get("status") not in EVENT_STATUSES:
        err(f"{where}：status「{ev.get('status')}」不在允許清單 {sorted(EVENT_STATUSES)}")
    if ev.get("absentNote") and ev.get("status") != "未出席":
        err(f"{where}：absentNote 只能用在 status「未出席」的行程")
    if ev.get("category") not in EVENT_CATEGORIES:
        err(f"{where}：category「{ev.get('category')}」不在允許清單 {sorted(EVENT_CATEGORIES)}")
    if "noindex" in ev and ev["noindex"] is not True:
        err(f"{where}：noindex 只能是 true（不開放大眾參加的個人行程）；不需要時請拿掉整個欄位")
    if "links" in ev:
        check_item_links(where, ev.get("links", []), allow_empty=True)

# ---------- 1.5 多語字串與資料翻譯 ----------
i18n_strings = load_json("data/i18n.json")
if isinstance(i18n_strings, dict):
    if set(i18n_strings) != set(LANGS):
        err(f"data/i18n.json：語言必須恰好是 {list(LANGS)}")
    else:
        keys = set(i18n_strings[ZH])
        for lg in LANGS:
            if set(i18n_strings[lg]) != keys:
                err(f"data/i18n.json：{lg} 的字串鍵與中文不一致（缺 {sorted(keys - set(i18n_strings[lg]))}，多 {sorted(set(i18n_strings[lg]) - keys)}）")
            if len(i18n_strings[lg].get("months", [])) != 12 or len(i18n_strings[lg].get("weekdays", [])) != 7:
                err(f"data/i18n.json：{lg} 的 months 必須 12 個、weekdays 必須 7 個（週日開始）")
        fixed = ARTICLE_CATEGORIES | CATEGORIES | PROJECT_CATEGORIES | ADVOCACY_STATUSES | EVENT_STATUSES | EVENT_CATEGORIES
        for lg in LANGS:
            if lg == ZH:
                continue
            missing = sorted(fixed - set(i18n_strings[lg].get("labels", {})))
            if missing:
                err(f"data/i18n.json：{lg}.labels 缺少固定分類／狀態的譯名 {missing}")

for name, items in (("articles", articles), ("timeline", timeline), ("projects", projects), ("advocacy", advocacy), ("events", events)):
    for i, it in enumerate(items):
        tr_ = it.get("i18n")
        if tr_ is None:
            continue
        where = f"data/{name}.json[{i}].i18n"
        if not isinstance(tr_, dict) or set(tr_) - (set(LANGS) - {ZH}):
            err(f"{where}：只能有 {sorted(set(LANGS) - {ZH})} 這些語言")
            continue
        for lg, fields in tr_.items():
            bad = set(fields) - TRANSLATABLE[name]
            if bad:
                err(f"{where}.{lg}：不可翻譯的欄位 {sorted(bad)}（允許 {sorted(TRANSLATABLE[name])}）")
            for f, v in fields.items():
                orig = it.get(f)
                if isinstance(orig, list) and (not isinstance(v, list) or len(v) != len(orig)):
                    err(f"{where}.{lg}.{f}：必須是與原欄位等長的陣列（{len(orig)} 項；不翻的項目填 null）")
                elif f == "links" and isinstance(v, list):
                    pass
                elif orig is None:
                    err(f"{where}.{lg}.{f}：原資料沒有這個欄位")
                elif isinstance(orig, str) and not (isinstance(v, str) and v.strip()):
                    err(f"{where}.{lg}.{f}：必須是非空字串")

# ---------- 2. 文章頁 ----------
published = [a for a in articles if not a.get("draft")]
adult_slugs = {a["slug"] for a in articles if a.get("adult")}
for a in articles:
    slug = a.get("slug")
    page = ROOT / "articles" / f"{slug}.html"
    if a.get("externalUrl"):
        if page.exists() and not a.get("moved"):
            err(f"articles/{slug}.html：跨站文章（externalUrl）不應有站內文章頁（從本站搬走的文章請在 articles.json 加 \"moved\": true，舊網址會變成轉址頁）")
    elif not page.exists():
        err(f"articles/{slug}.html：articles.json 有登錄但檔案不存在")

for page in ARTICLE_FILES:
    rel = page.relative_to(ROOT).as_posix()
    text = page.read_text(encoding="utf-8")
    slug = page.stem
    if slug not in seen:
        err(f"{rel}：檔案存在但沒有登錄在 data/articles.json")
    gated = "data-age-gate" in text
    if slug in adult_slugs:
        if not gated:
            err(f"{rel}：articles.json 標為 adult，但缺少 <article data-age-gate>（請執行 python3 authoring/mark-adult.py {slug}）")
        if "age-noscript" not in text:
            err(f"{rel}：成人文章缺少 noscript 說明")
        if not re.search(r'<meta name="robots" content="[^"]*noindex', text):
            err(f"{rel}：成人文章必須 noindex")
        if 'name="rating" content="adult"' not in text or "RTA-5042-1996-1400-1577-RTA" not in text:
            err(f"{rel}：成人文章缺少分級標籤（rating: adult 與 RTA）")
    if slug in draft_slugs and not re.search(r'<meta name="robots" content="[^"]*noindex', text):
        err(f"{rel}：草稿（draft）頁面必須 noindex")
    if gated and slug not in adult_slugs:
        err(f"{rel}：有 data-age-gate 但 articles.json 沒標 adult（請在 data/articles.json 加 \"adult\": true，或用 mark-adult.py）")
    if f'data-slug="{slug}"' not in text:
        err(f'{rel}：缺少 data-slug="{slug}"（必須與檔名一致）')
    if re.search(r"\{\{.+?\}\}", text):
        err(f"{rel}：還有範本占位符 {{{{…}}}} 沒有替換")
    if re.search(r"\sstyle\s*=", text) or "<style" in text:
        err(f"{rel}：文章不得使用 style 屬性或 <style>（見 authoring/DESIGN-SPEC.md）")
    if len(re.findall(r"<script\b(?![^>]*application/ld\+json)", text)) != 2:
        err(f"{rel}：<script> 只能有範本中的 2 個（結構化資料 ld+json 不計）")
    for m in re.finditer(r"<img\b[^>]*>", text):
        tag = m.group(0)
        if not re.search(r'\salt="[^"]+"', tag):
            err(f"{rel}：<img> 缺少非空的 alt：{tag[:60]}")

# ---------- 3. 站內連結與資源 ----------
SKIP = ("http://", "https://", "mailto:", "tel:", "#", "data:", "javascript:")
event_pages = sorted((ROOT / "events").glob("*.html")) if (ROOT / "events").exists() else []
for ev in events:
    ep = ROOT / "events" / f"{ev['slug']}.html"
    if not ep.exists():
        err(f"events/{ev['slug']}.html：events.json 有登錄但檔案不存在（請執行 python3 authoring/build-static.py）")
for ep in event_pages:
    if ep.stem not in seen_ev:
        err(f"events/{ep.name}：檔案存在但沒有登錄在 data/events.json（請執行 python3 authoring/build-static.py）")

pages = [p for p in ROOT.glob("*.html")] + LOCALE_PAGES + ARTICLE_FILES + event_pages
for page in sorted(pages):
    rel = page.relative_to(ROOT).as_posix()
    text = page.read_text(encoding="utf-8")
    for ref in re.findall(r'(?:href|src)="([^"]*)"', text):
        if not ref or ref.startswith(SKIP) or "{{" in ref:
            continue
        path = re.split(r"[?#]", ref)[0]
        if path.endswith(".html"):
            err(f"{rel}：站內連結不帶 .html「{ref}」")
            continue
        target = (ROOT / path.lstrip("/")) if path.startswith("/") else (page.parent / path)
        if path.endswith("/") or path == "":
            target = target / "index.html"
        elif not target.suffix:  # 對外網址省略 .html
            target = target.with_name(target.name + ".html")
        if not target.resolve().is_file():
            err(f"{rel}：找不到連結目標「{ref}」")
    own = (ROOT / "CNAME").read_text(encoding="utf-8").strip()
    for url in re.findall(rf"https://{re.escape(own)}/[\w\-./]*\.html\b", text):
        err(f"{rel}：站內網址不帶 .html「{url}」")

# build-static.py 不能直接 import（檔名有連字號），從原始碼取出 HEAD_SCRIPT 的內容
HEAD_SCRIPT = "".join(re.findall(r'"([^"]*)"', re.search(r"^HEAD_SCRIPT = \((.*?)\)\n\n", (ROOT / "authoring" / "build-static.py").read_text(encoding="utf-8"), re.S | re.M).group(1)))

# ---------- 3.4 無障礙（WCAG 2.1 AA 與 Freego 靜態規則） ----------
for page in sorted(pages):
    rel = page.relative_to(ROOT).as_posix()
    text = page.read_text(encoding="utf-8")
    want_lang = lang_of(rel)
    if f'<html lang="{want_lang}">' not in text:
        err(f"{rel}：缺少 <html lang=\"{want_lang}\">（WCAG 3.1.1）")
    if HEAD_SCRIPT not in text:
        err(f"{rel}：<head> 的顯示設定 script 與 build-static.py 的 HEAD_SCRIPT 不同（少了它，深色模式會閃爍、篩選與顯示設定不會出現）")
    if 'class="lang-switch"' not in text:
        err(f"{rel}：缺少語言切換（請執行 python3 authoring/build-static.py）")
    body = text[text.find("<html"):].split(">", 1)[-1]
    if m := re.search(rf'<[a-z][^>]*\slang="{re.escape(want_lang)}"[^>]*>', body):
        err(f"{rel}：內文元素的 lang 與網頁相同（Freego HM2310200C，同語系不要另標）：{m.group(0)[:90]}")
    if want_lang != ZH:
        # 外語頁連到只有中文的文章或行程時，連結要標 hreflang，讓使用者事先知道（WCAG 2.4.4）
        for m in re.finditer(r'<a\b[^>]*\bhref="([^"#?:]+)[^"]*"[^>]*>', text):
            href = m.group(1)
            dest = (ROOT / href.lstrip("/")) if href.startswith("/") else (page.parent / href)
            dest = pathlib.Path(os.path.normpath(dest))
            if dest.parent not in (ROOT / "articles", ROOT / "events") or f' lang="{ZH}"' in m.group(0):
                continue   # 帶 lang 的是頁首的語言切換
            if dest.parent.name == "articles" and article_exists(dest.name, want_lang):
                err(f"{rel}：這篇文章已有本頁語言的譯文，連結應改成 {PREFIX[want_lang]}articles/{dest.name}，並拿掉「中文」提示：{m.group(0)[:90]}")
            elif f'hreflang="{ZH}"' not in m.group(0):
                err(f"{rel}：連到中文內容的連結缺少 hreflang=\"{ZH}\"：{m.group(0)[:90]}")
    if 'class="skip" href="#main"' not in text or '<main id="main">' not in text:
        err(f"{rel}：缺少「跳到主要內容」連結或 <main id=\"main\"> 目標（WCAG 2.4.1）")
    if re.search(r"<nav\b[^>]*>\s*</nav>", text):
        err(f"{rel}：不得有空的 <nav> 元素（Freego HM1240102C）")
    # 多個 <nav> 地標必須各有可區分的無障礙名稱
    nav_tags = re.findall(r"<nav\b[^>]*>", text)
    if len(nav_tags) > 1:
        nav_names = []
        for nt in nav_tags:
            lbl = re.search(r'\s(?:aria-label|aria-labelledby)="([^"]+)"', nt)
            if not lbl:
                err(f"{rel}：頁面有多個 <nav>，每個都必須有 aria-label 或 aria-labelledby：{nt}")
            else:
                nav_names.append(lbl.group(1))
        if len(nav_names) != len(set(nav_names)):
            err(f"{rel}：多個 <nav> 使用了重複的名稱 {nav_names}")
    # 標題階層：恰好一個 <h1>，且不得往下跳級（如 h1→h3 或 h2→h4）
    hs = [int(h) for h in re.findall(r"<h([1-6])\b", text)]
    if hs.count(1) != 1:
        err(f"{rel}：必須恰好有一個 <h1>（目前 {hs.count(1)} 個）")
    for prev_h, next_h in zip(hs, hs[1:]):
        if next_h > prev_h + 1:
            err(f"{rel}：標題階層不可跳級（出現 h{prev_h} 直接跳到 h{next_h}）")
    # 表格表頭
    if re.search(r"<th(?![a-z])(?![^>]*\sscope=)[^>]*>", text):
        err(f"{rel}：<th> 缺少 scope（col 或 row）")
    # 圖片替代文字：所有 <img> 必須有 alt；若為空字串（純裝飾）須標 aria-hidden="true" 或 role="presentation"
    for m in re.finditer(r"<img\b[^>]*>", text):
        tag = m.group(0)
        alt_m = re.search(r'\salt="([^"]*)"', tag)
        if alt_m is None:
            err(f"{rel}：<img> 缺少 alt 屬性：{tag[:70]}")
        elif alt_m.group(1) == "" and 'aria-hidden="true"' not in tag and 'role="presentation"' not in tag:
            err(f"{rel}：裝飾用空 alt=\"\" 的 <img> 應加上 aria-hidden=\"true\"：{tag[:70]}")
    # 表單欄位名稱
    for m in re.finditer(r"<(?:input|select|textarea)\b[^>]*>", text):
        tag = m.group(0)
        if 'type="hidden"' in tag:
            continue
        has_aria = bool(re.search(r'\s(?:aria-label|aria-labelledby)="[^"]+"', tag))
        id_m = re.search(r'\sid="([^"]+)"', tag)
        has_label = bool(id_m and re.search(rf'<label\b[^>]*\bfor="{re.escape(id_m.group(1))}"', text))
        if not (has_aria or has_label):
            err(f"{rel}：表單欄位缺少對應的 <label for> 或 aria-label：{tag[:70]}")
        # 單選鈕與核取方塊：<label> 要在欄位後面，包住欄位也算在前面
        if id_m and re.search(r'\stype="(?:radio|checkbox)"', tag) and re.search(rf'<label\b[^>]*\bfor="{re.escape(id_m.group(1))}"', text[:m.start()]):
            err(f"{rel}：單選鈕或核取方塊的 <label> 必須放在 <input> 後面，不能包住它（Freego HM1130104C）：{tag[:70]}")
    # 按鈕無障礙名稱
    for m in re.finditer(r"<button\b([^>]*)>(.*?)</button>", text, re.S):
        attrs, inner = m.group(1), re.sub(r"<[^>]+>", "", m.group(2)).strip()
        if not inner and not re.search(r'\s(?:aria-label|aria-labelledby)="[^"]+"', attrs):
            err(f"{rel}：<button> 缺少文字或 aria-label")

# 字級不得用絕對單位，列印樣式也一樣。font 簡寫只看開頭的字級，min()／clamp() 裡的 px 不算
for sheet in sorted((ROOT / "assets").glob("*/*.css")):
    rules = re.sub(r"/\*.*?\*/", "", sheet.read_text(encoding="utf-8"), flags=re.S)
    for m in re.finditer(r"(?<![\w-])font(?:-size\s*:\s*|\s*:\s*(?:[\w-]+\s+)*)[\d.]+(?:px|pt|pc|cm|mm|in|q)\b[^;}]*", rules, re.I):
        err(f"{sheet.relative_to(ROOT).as_posix()}：字級要用 rem、em 或 %，不可用絕對單位（Freego CS2140401C）：{m.group(0)[:70]}")

# ---------- 3.5 CSS／JS 版本碼（快取） ----------
import hashlib
for rel, pat in (("assets/css/style.css", r'href="[^"?#]*assets/css/style\.css(\?v=[0-9a-f]{8})?"'),
                 ("assets/js/site.js", r'src="[^"?#]*assets/js/site\.js(\?v=[0-9a-f]{8})?"'),
                 ("assets/fonts/fonts.css", r'href="[^"?#]*assets/fonts/fonts\.css(\?v=[0-9a-f]{8})?"')):
    ver = hashlib.sha256((ROOT / rel).read_bytes()).hexdigest()[:8]
    for page in sorted(ROOT.glob("*.html")) + LOCALE_PAGES + ARTICLE_FILES + event_pages:
        for m in re.finditer(pat, page.read_text(encoding="utf-8")):
            if m.group(1) != f"?v={ver}":
                err(f"{page.relative_to(ROOT).as_posix()}：{rel} 的版本碼不是最新（應為 ?v={ver}），請執行 python3 authoring/build-assets.py")

# ---------- 3.55 文章圖片的響應式版本（srcset） ----------
_r = subprocess.run([sys.executable, str(ROOT / "authoring" / "build-srcset.py"), "--check"], capture_output=True, text=True)
if _r.returncode != 0:
    err(_r.stderr.strip() or _r.stdout.strip() or "build-srcset.py --check 失敗")
for page in ARTICLE_FILES:
    for _set in re.findall(r'\bsrcset="([^"]*)"', page.read_text(encoding="utf-8")):
        for _cand in _set.split(","):
            _url = _cand.strip().split(" ")[0]
            if _url and not _url.startswith(SKIP) and not (page.parent / _url).resolve().is_file():
                err(f"{page.relative_to(ROOT).as_posix()}：找不到 srcset 指到的圖片「{_url}」")

# ---------- 3.6 字型子集（emfont） ----------
# 中文、英文頁與文章、行程頁的源流明體與思源黑體由 emfont 依全站用字切出（authoring/build-fonts.py）；日文頁維持 Google Fonts。
_r = subprocess.run([sys.executable, str(ROOT / "authoring" / "build-fonts.py"), "--check"], capture_output=True, text=True)
if _r.returncode != 0:
    _msg = _r.stderr.strip() or _r.stdout.strip() or "build-fonts.py --check 失敗"
    if os.environ.get("ALLOW_STALE_FONTS"):
        print(f"⚠ {_msg}\n  （ALLOW_STALE_FONTS：先放行，缺的字會以系統字型顯示）", file=sys.stderr)
    else:
        err(_msg)
_ja_dir = ROOT / PREFIX["ja"]
for page in sorted(ROOT.glob("*.html")) + LOCALE_PAGES + ARTICLE_FILES + event_pages + [ROOT / "authoring" / "article-template.html"]:
    if _ja_dir in page.parents:
        continue
    _text = page.read_text(encoding="utf-8")
    _rel = page.relative_to(ROOT).as_posix()
    if "assets/fonts/fonts.css" not in _text:
        err(f"{_rel}：<head> 缺少字型樣式表 assets/fonts/fonts.css 的 <link>（照既有頁面寫）")
    if "fonts.googleapis.com" in _text or "fonts.gstatic.com" in _text:
        err(f"{_rel}：不應再引用 Google Fonts（只有日文頁 ja/ 保留）")

# ---------- 4. 網域、robots、sitemap ----------
PAGE_LIST = json.loads((ROOT / "authoring" / "pages.json").read_text(encoding="utf-8"))
listed = {pg["file"] for pg in PAGE_LIST}
for f in sorted(ROOT.glob("*.html")) + LOCALE_PAGES:
    frel = f.relative_to(ROOT).as_posix()
    if f.name != "404.html" and frel not in listed:
        err(f"{frel}：尚未登錄在 authoring/pages.json（sitemap 與分享圖會漏掉它）")
# 每個中文站台頁都要有英文與日文版（文章與單場行程只有中文）
for f in sorted(ROOT.glob("*.html")):
    if f.name == "404.html":
        continue
    for lg in LANGS:
        if lg != ZH and not (ROOT / PREFIX[lg] / f.name).exists():
            err(f"{f.name}：缺少 {lg} 版本 {PREFIX[lg]}{f.name}")
for f in LOCALE_PAGES:
    if not (ROOT / f.name).exists():
        err(f"{f.relative_to(ROOT).as_posix()}：沒有對應的中文頁 {f.name}")
for pg in PAGE_LIST:
    if not (ROOT / pg["file"]).exists():
        err(f"authoring/pages.json：{pg['file']} 不存在")

cname_file = ROOT / "CNAME"
domain = cname_file.read_text(encoding="utf-8").strip() if cname_file.exists() else ""
if not domain:
    err("CNAME：缺少或是空的")
else:
    robots = (ROOT / "robots.txt").read_text(encoding="utf-8") if (ROOT / "robots.txt").exists() else ""
    if f"Sitemap: https://{domain}/sitemap.xml" not in robots:
        err(f"robots.txt：Sitemap 網域與 CNAME（{domain}）不一致")
    sm_file = ROOT / "sitemap.xml"
    if not sm_file.exists():
        err("sitemap.xml：不存在，請執行 python3 authoring/build-sitemap.py")
    else:
        sitemap = sm_file.read_text(encoding="utf-8")
        need = [f"https://{domain}/{pg['path']}" for pg in PAGE_LIST]
        need += [f"https://{domain}/articles/{a['slug']}" for a in published if not a.get("adult") and not a.get("externalUrl")]
        need += [f"https://{domain}/events/{ev['slug']}" for ev in events if not ev.get("noindex")]
        for a in published:
            if a.get("adult") and f"/articles/{a['slug']}</loc>" in sitemap:
                err(f"sitemap.xml：成人文章 {a['slug']} 不應出現在 sitemap")
        for url in need:
            if f"<loc>{url}</loc>" not in sitemap:
                err(f"sitemap.xml：缺少 {url}（請執行 python3 authoring/build-sitemap.py）")
        _r = subprocess.run([sys.executable, str(ROOT / "authoring" / "build-sitemap.py"), "--check"], capture_output=True, text=True)
        if _r.returncode != 0:
            err(_r.stderr.strip() or "build-sitemap.py --check 失敗")

# ---------- 4.5 IndexNow 金鑰檔 ----------
keys = [f for f in ROOT.glob("*.txt") if re.fullmatch(r"[0-9a-f]{32}", f.stem)]
if len(keys) != 1:
    err(f"IndexNow 金鑰檔：根目錄應該恰好有 1 個 <32 位十六進位>.txt（目前 {len(keys)} 個）")
elif keys[0].read_text(encoding="utf-8").strip() != keys[0].stem:
    err(f"{keys[0].name}：內容必須等於檔名（金鑰本身）")

# ---------- 4.6 Atom 訂閱源 ----------
if domain:
    import xml.etree.ElementTree as ET
    ATOM = "{http://www.w3.org/2005/Atom}"
    feed_file = ROOT / "feed.xml"
    if not feed_file.exists():
        err("feed.xml：不存在，請執行 python3 authoring/build-feed.py")
    else:
        try:
            froot = ET.parse(feed_file).getroot()
        except ET.ParseError as e:
            err(f"feed.xml：不是合法 XML（{e}）")
            froot = None
        if froot is not None:
            entries = {e.findtext(f"{ATOM}id"): e for e in froot.findall(f"{ATOM}entry")}
            want = {f"https://{domain}/articles/{a['slug']}.html": a
                    for a in articles if not a.get("draft") and not a.get("adult") and not a.get("externalUrl")}
            for url, a in want.items():
                e = entries.get(url)
                if e is None:
                    err(f"feed.xml：缺少 {url}（請執行 python3 authoring/build-feed.py）")
                elif (e.findtext(f"{ATOM}title") != a["title"] or e.findtext(f"{ATOM}summary") != a["summary"]
                      or not (e.findtext(f"{ATOM}updated") or "").startswith(a.get("updated") or a["date"])):
                    err(f"feed.xml：{a['slug']} 的標題／摘要／更新日期與 articles.json 不一致（請重新執行 build-feed.py）")
            for url in entries.keys() - want.keys():
                err(f"feed.xml：不應出現 {url}（草稿或 18+ 文章必須排除）")
            _r = subprocess.run([sys.executable, str(ROOT / "authoring" / "build-feed.py"), "--check"],
                                capture_output=True, text=True)
            if _r.returncode != 0:
                err(_r.stderr.strip() or _r.stdout.strip() or "build-feed.py --check 失敗")
    FEED_TAG = f'<link rel="alternate" type="application/atom+xml" title="賴奕帆｜文章" href="https://{domain}/feed.xml">'
    for page in sorted(ROOT.glob("*.html")) + LOCALE_PAGES + ARTICLE_FILES + event_pages:
        if FEED_TAG not in page.read_text(encoding="utf-8"):
            err(f"{page.relative_to(ROOT).as_posix()}：缺少 Atom 訂閱源的 autodiscovery <link>（見 index.html 的 <head>）")

# ---------- 4.7 PWA（可安裝成 App）：manifest 與圖示 ----------
MANIFEST_TAG = '<link rel="manifest" href="/manifest.webmanifest">'
manifest_file = ROOT / "manifest.webmanifest"
try:
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
except (OSError, json.JSONDecodeError) as e:
    err(f"manifest.webmanifest：無法讀取或不是合法 JSON（{e}）")
    manifest = None
if manifest is not None:
    for key in ("name", "short_name", "start_url", "display", "icons"):
        if not manifest.get(key):
            err(f"manifest.webmanifest：缺少 {key}")
    for icon in manifest.get("icons", []) + [i for s in manifest.get("shortcuts", []) for i in s.get("icons", [])]:
        ipath = ROOT / icon.get("src", "").lstrip("/")
        if not ipath.is_file():
            err(f"manifest.webmanifest：找不到圖示 {icon.get('src')}")
            continue
        data = ipath.read_bytes()
        if data[:8] != b"\x89PNG\r\n\x1a\n":
            err(f"manifest.webmanifest：{icon['src']} 不是 PNG")
            continue
        w, h = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        if icon.get("sizes") != f"{w}x{h}":
            err(f"manifest.webmanifest：{icon['src']} 實際是 {w}x{h}，與 sizes「{icon.get('sizes')}」不符")
    sizes = {i.get("sizes") for i in manifest.get("icons", []) if "maskable" in i.get("purpose", "any")}
    if "512x512" not in sizes:
        err("manifest.webmanifest：缺少 512x512 的 maskable 圖示（Android 安裝用）")
for page in sorted(ROOT.glob("*.html")) + LOCALE_PAGES + ARTICLE_FILES + event_pages:
    if MANIFEST_TAG not in page.read_text(encoding="utf-8"):
        err(f"{page.relative_to(ROOT).as_posix()}：<head> 缺少 {MANIFEST_TAG}（見 index.html）")

# ---------- 5. 社群分享（Open Graph / Twitter Card / 結構化資料） ----------
def jpeg_size(path: pathlib.Path):
    """讀取 JPEG 尺寸（不依賴外部套件）。"""
    data = path.read_bytes()
    i = 2
    while i + 9 < len(data):
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        length = int.from_bytes(data[i + 2:i + 4], "big")
        if 0xC0 <= marker <= 0xCF and marker not in (0xC4, 0xC8, 0xCC):
            return int.from_bytes(data[i + 7:i + 9], "big"), int.from_bytes(data[i + 5:i + 7], "big")
        i += 2 + length
    return None


def meta(text: str, key: str, attr: str = "property"):
    m = re.search(rf'<meta {attr}="{re.escape(key)}" content="([^"]*)"', text)
    return html.unescape(m.group(1)) if m else None


if domain:
    base = f"https://{domain}"
    by_slug = {a.get("slug"): a for a in articles}
    ev_by_slug = {ev.get("slug"): ev for ev in events}
    for page in sorted(pages):
        rel = page.relative_to(ROOT).as_posix()
        if rel == "404.html":
            continue
        text = page.read_text(encoding="utf-8")
        path = rel.removesuffix("index.html") if rel.endswith("index.html") else rel.removesuffix(".html")
        want_url = f"{base}/{path}"
        canon = re.search(r'<link rel="canonical" href="([^"]*)"', text)
        if not canon or canon.group(1) != want_url:
            err(f"{rel}：canonical 應為 {want_url}")
        for key in ("og:title", "og:description", "og:url", "og:image", "og:image:alt", "og:type", "og:site_name", "og:locale"):
            if not meta(text, key):
                err(f"{rel}：缺少 {key}")
        for key in ("twitter:title", "twitter:description", "twitter:image", "twitter:image:alt"):
            if not meta(text, key, "name"):
                err(f"{rel}：缺少 {key}")
        if meta(text, "twitter:card", "name") != "summary_large_image":
            err(f"{rel}：twitter:card 必須是 summary_large_image")
        if meta(text, "og:url") != want_url:
            err(f"{rel}：og:url 應為 {want_url}")
        if meta(text, "og:locale") != OG_LOCALE[lang_of(rel)]:
            err(f"{rel}：og:locale 應為 {OG_LOCALE[lang_of(rel)]}")
        # 三語都有的站台頁，以及有翻譯的文章：hreflang 必須互相對應且含 x-default
        if "/" not in rel or rel.startswith("articles/") or lang_of(rel) != ZH:
            name = rel.removeprefix(PREFIX[lang_of(rel)])
            have = [lg for lg in LANGS if (ROOT / PREFIX[lg] / name).exists()]
            if len(have) >= (2 if name.startswith("articles/") else len(LANGS)):
                for lg in have + ["x-default"]:
                    target = PREFIX[ZH if lg == "x-default" else lg] + name
                    tpath = target.removesuffix("index.html") if target.endswith("index.html") else target.removesuffix(".html")
                    if f'<link rel="alternate" hreflang="{lg}" href="{base}/{tpath}">' not in text:
                        err(f"{rel}：缺少 hreflang=\"{lg}\" 指向 {base}/{tpath}（請執行 python3 authoring/build-static.py）")
        if meta(text, "og:image") != meta(text, "twitter:image", "name"):
            err(f"{rel}：og:image 與 twitter:image 不一致")
        if (meta(text, "og:image:width"), meta(text, "og:image:height")) != ("1200", "630"):
            err(f"{rel}：og:image:width/height 必須是 1200/630")
        desc = re.search(r'<meta name="description" content="([^"]*)"', text)
        if desc and meta(text, "og:description") != html.unescape(desc.group(1)):
            err(f"{rel}：og:description 與 description 不一致")
        img = meta(text, "og:image") or ""
        if not img.startswith(base + "/"):
            err(f"{rel}：og:image 必須是 {base}/ 開頭的完整網址")
        else:
            f = ROOT / img[len(base) + 1:]
            if not f.exists():
                err(f"{rel}：分享圖不存在（{img[len(base) + 1:]}），請執行 python3 authoring/build-og.py")
            elif jpeg_size(f) != (1200, 630):
                err(f"{rel}：分享圖尺寸必須是 1200×630（目前 {jpeg_size(f)}）")
        for blob in re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S):
            try:
                json.loads(blob)
            except json.JSONDecodeError as e:
                err(f"{rel}：結構化資料（ld+json）不是合法 JSON（{e}）")
        # 文章專屬：與 data/articles.json 一致
        if rel.startswith("articles/") and page.stem in by_slug:
            a = by_slug[page.stem]
            if meta(text, "og:type") != "article":
                err(f"{rel}：og:type 必須是 article")
            if meta(text, "og:title") != a.get("title"):
                err(f"{rel}：og:title 與 articles.json 的 title 不一致")
            if meta(text, "og:description") != a.get("summary"):
                err(f"{rel}：og:description 與 articles.json 的 summary 不一致")
            if meta(text, "article:published_time") != a.get("date"):
                err(f"{rel}：article:published_time 與 articles.json 的 date 不一致")
            want_img = f"{base}/images/og/adult.jpg" if a.get("adult") else f"{base}/images/og/{page.stem}.jpg"
            if meta(text, "og:image") != want_img:
                err(f"{rel}：og:image 應為 {want_img}")
            if a.get("updated") and f'<dt>更新</dt><dd><time datetime="{a["updated"]}">' not in text:
                err(f"{rel}：articles.json 有 updated，頁面缺少「更新」日期")
            if not a.get("updated") and "<dt>更新</dt>" in text:
                err(f"{rel}：頁面有「更新」日期但 articles.json 沒有 updated")
            tags = re.findall(r'<meta property="article:tag" content="([^"]*)"', text)
            if [html.unescape(t) for t in tags] != a.get("tags", []):
                err(f"{rel}：article:tag 與 articles.json 的 tags 不一致")
            catlink = re.search(r'<dt>分類</dt><dd><a href="[^"]*\?category=[^"]*">([^<]*)</a>', text)
            if not catlink or html.unescape(catlink.group(1)) != a.get("category"):
                err(f"{rel}：文章頁的分類連結與 articles.json 的 category 不一致")
            ld = re.search(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)
            if not ld:
                err(f"{rel}：缺少文章結構化資料（ld+json）")
            else:
                try:
                    obj = json.loads(ld.group(1))
                    if obj.get("headline") != a.get("title") or obj.get("datePublished") != a.get("date"):
                        err(f"{rel}：ld+json 的 headline／datePublished 與 articles.json 不一致")
                    if obj.get("dateModified") != (a.get("updated") or a.get("date")):
                        err(f"{rel}：ld+json 的 dateModified 應為 updated（沒有就是 date）")
                except json.JSONDecodeError:
                    pass
            if '"@type":"BreadcrumbList"' not in text:
                err(f"{rel}：缺少 BreadcrumbList 結構化資料（ld+json）")
        # 文章譯文專屬：標題、摘要、標籤取自 articles.json 的 i18n，日期與段落結構和中文版一致
        if page in LOCALE_ARTICLES and page.stem in by_slug:
            a, lg = by_slug[page.stem], lang_of(rel)
            if a.get("draft") or a.get("adult") or a.get("externalUrl"):
                err(f"{rel}：草稿、18+ 與外連文章不能有譯文（先公開中文版再加；成年確認目前只有中文）")
            missing = [k for k in ("title", "summary", "tags") if tr(a, k, lg)[1]]
            if missing:
                err(f"{rel}：有譯文的文章，articles.json 的 i18n.{lg} 必須有 {missing}")
                continue
            title, summary, tags = (tr(a, k, lg)[0] for k in ("title", "summary", "tags"))
            url_img = f"{base}/images/og/{lg}/articles/{page.stem}.jpg"
            published_, modified = a["date"], a.get("updated") or a["date"]
            tag_metas = [html.unescape(x) for x in re.findall(r'<meta property="article:tag" content="([^"]*)"', text)]
            for what, got, want in (("og:type", meta(text, "og:type"), "article"), ("og:title", meta(text, "og:title"), title),
                                    ("twitter:title", meta(text, "twitter:title", "name"), title), ("og:description", meta(text, "og:description"), summary),
                                    ("twitter:description", meta(text, "twitter:description", "name"), summary),
                                    ("article:published_time", meta(text, "article:published_time"), published_), ("og:image", meta(text, "og:image"), url_img),
                                    ("article:tag", tag_metas, tags)):
                if got != want:
                    err(f"{rel}：{what} 應為 {want}（取自 articles.json 的 i18n.{lg}）")
            rows = [(tx(lg, "thDate"), f'<time datetime="{published_}">{fmt_date(lg, published_)}</time>')]
            if a.get("updated"):
                rows.append((tx(lg, "thUpdated"), f'<time datetime="{modified}">{fmt_date(lg, modified)}</time>'))
            for k, v in rows:
                if f"<dt>{k}</dt><dd>{v}</dd>" not in text:
                    err(f"{rel}：文章資訊缺少或過期：{k} {v}")
            if f">{esc(label(lg, a['category']))}</a></dd>" not in text:
                err(f"{rel}：分類應顯示為 {label(lg, a['category'])}")
            lds = [json.loads(b) for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', text, re.S)]
            art = next((x for x in lds if x.get("@type") == "Article"), {})
            if (art.get("headline"), art.get("description"), art.get("datePublished"), art.get("dateModified"), art.get("inLanguage")) != (title, summary, published_, modified, lg):
                err(f"{rel}：ld+json 的 headline／description／日期／inLanguage 與 articles.json 不一致")
            if not any(x.get("@type") == "BreadcrumbList" for x in lds):
                err(f"{rel}：缺少 BreadcrumbList 結構化資料（ld+json）")
            # 中文版增刪段落、圖片或連結後，譯文要跟著改；文字修改檢查不出來
            # 圖裡有文字時各語言可用自己的圖，檔名結尾加 -zh／-en／-ja（例如 cover.webp 與 cover-en.webp），視為同一張
            shape = lambda s: re.findall(r"<(h[2-4]|p|li|figure|hr|table)\b", s[s.find('<div class="copy">'):s.find("</article>")]) + [re.sub(r"-(?:zh|en|ja)(?=\.\w+$)", "", x) for x in re.findall(r'\bsrc="(?:\.\./)+(images/[^"]+)"', s)]
            if shape(text) != shape((ROOT / "articles" / page.name).read_text(encoding="utf-8")):
                err(f"{rel}：段落或圖片的結構與 articles/{page.name} 不同（中文版改了，譯文要一起改）")
        # 單場公開行程頁專屬：與 data/events.json 一致
        if rel.startswith("events/") and page.stem in ev_by_slug:
            ev = ev_by_slug[page.stem]
            if meta(text, "og:title") != ev.get("title"):
                err(f"{rel}：og:title 與 events.json 的 title 不一致")
            want_img = f"{base}/images/og/events/{page.stem}.jpg"
            if meta(text, "og:image") != want_img:
                err(f"{rel}：og:image 應為 {want_img}")
            if ('"@type":"Event"' in text) == bool(ev.get("noindex")):
                err(f"{rel}：Event 結構化資料（ld+json）應該{'拿掉（noindex 行程）' if ev.get('noindex') else '存在'}")
            if '"@type":"BreadcrumbList"' not in text:
                err(f"{rel}：缺少 BreadcrumbList 結構化資料（ld+json）")

# 關於頁的 ProfilePage 與同語言首頁描述的是同一個人，姓名、職稱、社群連結等必須一致
def ld_person(rel: str) -> dict:
    for blob in re.findall(r'<script type="application/ld\+json">(.*?)</script>', (ROOT / rel).read_text(encoding="utf-8"), re.S):
        try:
            obj = json.loads(blob)
        except json.JSONDecodeError:
            continue
        for node in obj.get("@graph", [obj.get("mainEntity") or {}]):
            if node.get("@type") == "Person":
                return {k: v for k, v in node.items() if k != "description"}
    return {}


for lg in LANGS:
    if not ld_person(f"{PREFIX[lg]}about.html") or ld_person(f"{PREFIX[lg]}about.html") != ld_person(f"{PREFIX[lg]}index.html"):
        err(f"{PREFIX[lg]}about.html：ProfilePage 的 Person 與 {PREFIX[lg]}index.html 不一致")

# 靜態頁首頁尾（authoring/site.json）與預渲染清單必須是最新產物
_r = subprocess.run([sys.executable, str(ROOT / "authoring" / "build-static.py"), "--check"], capture_output=True, text=True)
if _r.returncode != 0:
    err(_r.stderr.strip() or _r.stdout.strip() or "build-static.py --check 失敗")

# ---------- 6. 樣式數值同步（style.css ⇄ 兩份設計文件） ----------
css = (ROOT / "assets" / "css" / "style.css").read_text(encoding="utf-8")


def css_block(selector: str) -> dict:
    """取出某個選擇器第一個 {…} 內的 --變數（只含色碼與簡單值）。"""
    m = re.search(r"^[ \t]*" + re.escape(selector) + r"\s*\{(.*?)\n\s*\}", css, re.S | re.M)
    return dict(re.findall(r"(--[\w-]+)\s*:\s*(#[0-9a-fA-F]{3,8})\b", m.group(1))) if m else {}


light = css_block(":root")
dark_a = css_block(':root[data-theme="dark"]')
dark_b = css_block(':root:not([data-theme="light"])')
if not (light and dark_a and dark_b):
    err("style.css：找不到 :root 或深色變數區塊，無法檢查樣式同步")
else:
    for k in sorted(set(dark_a) | set(dark_b)):
        if dark_a.get(k, "").lower() != dark_b.get(k, "").lower():
            err(f"style.css：深色變數 {k} 在兩個區塊不一致（{dark_a.get(k)} ≠ {dark_b.get(k)}）")
    DOC_TOKENS = ("--paper", "--tint", "--ink", "--soft", "--line", "--label", "--on-label", "--hl", "--photo", "--teal")
    for doc in ("authoring/DESIGN-SPEC.md", "authoring/STYLE-PROMPT.md"):
        rows = {m.group(1): m.group(0).lower() for m in
                re.finditer(r"^\|\s*`(--[\w-]+)`.*$", (ROOT / doc).read_text(encoding="utf-8"), re.M)}
        for t in DOC_TOKENS:
            row = rows.get(t)
            if row is None:
                err(f"{doc}：色票表缺少 {t} 那一列")
                continue
            for name, vals in (("淺色", light), ("深色", dark_a)):
                v = vals.get(t)
                if v and v.lower() not in row:
                    err(f"{doc}：{t} 的{name}值應為 {v}（style.css 改了色票，這份文件要一併更新）")

    # 留言區的兩份 giscus 主題也用同一組色票
    for name, vals in (("light", light), ("dark", dark_a)):
        rel = f"assets/css/giscus-{name}.css"
        found = dict(re.findall(r"(--[\w-]+)\s*:\s*(#[0-9a-fA-F]{3,8})\b", (ROOT / rel).read_text(encoding="utf-8")))
        for t, v in found.items():
            if vals.get(t, "").lower() != v.lower():
                err(f"{rel}：{t} 應為 {vals.get(t)}（與 style.css 一致）")

# ---------- 結果 ----------
if errors:
    print(f"發現 {len(errors)} 個問題：")
    for e in errors:
        print(f"  ✗ {e}")
    sys.exit(1)
print(f"檢查通過：{len(published)} 篇文章、{len(timeline)} 筆經歷、{len(projects)} 項作品、{len(advocacy)} 項議題、{len(events)} 場行程、{len(pages)} 個頁面。")
