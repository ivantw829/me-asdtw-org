#!/usr/bin/env python3
"""重新產生 sitemap.xml，並維護各頁「內容最後更新日」的紀錄 data/lastmod.json（只用標準函式庫）。

lastmod 只反映內容更新。Google 只在 lastmod 持續準確時才採用，所以改版面、CSS／JS 版本碼、
共用頁首頁尾都不算更新：
  - 文章：更新日期（updated），沒有就用文章日期
  - 站台頁面、文章的譯文與單場行程：data/lastmod.json 記著每頁的內容雜湊與日期。雜湊取自標題、摘要、結構化資料，
    以及 <main> 裡的文字、連結與圖片；雜湊變了才把日期改成今天（台灣時間）
不看 git 歷史，所以 CI 的淺層 clone 也能得到相同結果。
要在 build-static.py 之後執行（各頁清單由它寫入）；pre-commit 會自動跑，一般不需要手動跑。
用法：python3 authoring/build-sitemap.py [--check]   （--check 只檢查是否最新，過期回傳 1）
"""
import datetime
import hashlib
import json
import pathlib
import re
import sys

import wrap
from siteurl import locale_article_pages

ROOT = pathlib.Path(__file__).resolve().parent.parent
RECORD = ROOT / "data" / "lastmod.json"
SITEMAP = ROOT / "sitemap.xml"
TAIPEI = datetime.timezone(datetime.timedelta(hours=8))

SHELL = re.compile(r"<nav\b[^>]*\bdata-(?:site-subnav|article-toc|article-nav)\b.*?</nav>|<!--filter:start-->.*?<!--filter:end-->", re.S)
KEEP_ATTR = re.compile(r'\s(?:href|src|alt)="([^"]*)"')


def fingerprint(text: str) -> str:
    """一頁的內容雜湊：只看讀者與搜尋引擎在意的內容，不看標記、class、換行點、篩選表單與共用外框。"""
    parts = re.findall(r"<title>.*?</title>", text, re.S)[:1]
    parts += re.findall(r'<meta name="description" content="[^"]*"', text)
    parts += re.findall(r'<script type="application/ld\+json">.*?</script>', text, re.S)
    main = re.search(r"<main\b.*?</main>", text, re.S)
    body = SHELL.sub("", wrap.strip(main.group(0))) if main else ""
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    body = re.sub(r"<[^>]*>", lambda m: " ".join(["", *KEEP_ATTR.findall(m.group(0)), ""]), body)
    parts.append(re.sub(r"\s+", " ", body).strip())
    return hashlib.sha256("\n".join(parts).encode("utf-8")).hexdigest()[:16]


def load(rel: str):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def main() -> None:
    check = "--check" in sys.argv[1:]
    today = datetime.datetime.now(TAIPEI).date().isoformat()
    base = f"https://{(ROOT / 'CNAME').read_text(encoding='utf-8').strip()}"
    old = json.loads(RECORD.read_text(encoding="utf-8")) if RECORD.exists() else {}
    record, stale = {}, []

    def lastmod(rel: str) -> str:
        h = fingerprint((ROOT / rel).read_text(encoding="utf-8"))
        prev = old.get(rel)
        if not prev or prev["hash"] != h:
            stale.append(rel)
            prev = {"date": today, "hash": h}
        record[rel] = prev
        return prev["date"]

    # 站台頁面的單一來源：authoring/pages.json
    urls = [(pg["path"], lastmod(pg["file"]), pg["priority"]) for pg in load("authoring/pages.json")]
    for a in sorted(load("data/articles.json"), key=lambda a: a["date"], reverse=True):
        if not (a.get("draft") or a.get("adult") or a.get("externalUrl")):
            urls.append((f"articles/{a['slug']}", a.get("updated") or a["date"], "0.7"))
    for p in locale_article_pages():
        rel = p.relative_to(ROOT).as_posix()
        urls.append((rel.removesuffix(".html"), lastmod(rel), "0.6"))
    for ev in sorted(load("data/events.json"), key=lambda e: (e["date"], e.get("startTime") or ""), reverse=True):
        if not ev.get("noindex"):
            urls.append((f"events/{ev['slug']}", lastmod(f"events/{ev['slug']}.html"), "0.6"))

    sitemap = "\n".join(['<?xml version="1.0" encoding="UTF-8"?>',
                         '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
                         *(f"  <url><loc>{base}/{p}</loc><lastmod>{mod}</lastmod><priority>{pr}</priority></url>" for p, mod, pr in urls),
                         "</urlset>"]) + "\n"
    if check:
        if stale or record.keys() != old.keys():
            what = "、".join(stale) or "有頁面已移除"
            sys.exit(f"data/lastmod.json 不是最新（{what}），請執行 python3 authoring/build-sitemap.py")
        if not SITEMAP.exists() or SITEMAP.read_text(encoding="utf-8") != sitemap:
            sys.exit("sitemap.xml 不是最新，請執行 python3 authoring/build-sitemap.py")
        return
    RECORD.write_text(json.dumps(record, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    SITEMAP.write_text(sitemap, encoding="utf-8")
    print(f"sitemap.xml：{len(urls)} 個網址" + (f"；內容有更新：{'、'.join(stale)}" if stale else ""))


if __name__ == "__main__":
    main()
