#!/usr/bin/env python3
"""依 data/articles.json 重新產生 sitemap.xml（只用標準函式庫）。

lastmod 規則（可重現，沒改內容就不會變）：
  - 文章：更新日期（updated），沒有就用文章日期
  - 一般頁面：相關檔案最後一次 commit 的日期；若檔案正在被修改或已 staged，則為今天
本機 pre-commit hook 會自動執行本腳本，一般不需要手動跑。
用法：python3 authoring/build-sitemap.py
"""
import datetime
import json
import pathlib
import subprocess

root = pathlib.Path(__file__).resolve().parent.parent
today = datetime.date.today().isoformat()
domain = (root / "CNAME").read_text(encoding="utf-8").strip()
DOMAIN = f"https://{domain}"


def git(*args: str) -> str:
    try:
        return subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, check=True).stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError):
        return ""


# 有未提交變更（工作區或 staged）的檔案視為「今天修改」
dirty = {line[3:].strip().strip('"') for line in git("status", "--porcelain").splitlines()}


def lastmod(*files: str) -> str:
    dates = []
    for f in files:
        d = today if f in dirty else git("log", "-1", "--format=%cs", "--", f)
        dates.append(d or today)
    return max(dates)


# 頁面清單的單一來源：authoring/pages.json（path、priority、會影響 lastmod 的檔案）
pages = [(pg["path"], pg["priority"], pg["lastmod"])
         for pg in json.loads((root / "authoring" / "pages.json").read_text(encoding="utf-8"))]
urls = [(f"{DOMAIN}/{p}", lastmod(*files), pr) for p, pr, files in pages]

articles = json.loads((root / "data" / "articles.json").read_text(encoding="utf-8"))
for a in sorted(articles, key=lambda a: a["date"], reverse=True):
    if a.get("draft") or a.get("adult") or a.get("externalUrl"):
        continue
    urls.append((f"{DOMAIN}/articles/{a['slug']}.html", a.get("updated") or a["date"], "0.7"))

events = json.loads((root / "data" / "events.json").read_text(encoding="utf-8"))
ev_mod = lastmod("data/events.json")
for ev in sorted(events, key=lambda e: (e["date"], e.get("startTime") or ""), reverse=True):
    urls.append((f"{DOMAIN}/events/{ev['slug']}.html", ev_mod, "0.6"))

out = ['<?xml version="1.0" encoding="UTF-8"?>',
       '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
for loc, mod, pr in urls:
    out.append(f"  <url><loc>{loc}</loc><lastmod>{mod}</lastmod><priority>{pr}</priority></url>")
out.append("</urlset>")
(root / "sitemap.xml").write_text("\n".join(out) + "\n", encoding="utf-8")
print(f"sitemap.xml：{len(urls)} 個網址")
