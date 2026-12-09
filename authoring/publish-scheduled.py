#!/usr/bin/env python3
"""排程發布：把 publishAt 已到期的文章正式公開。只用標準函式庫。

排程中的文章在 data/articles.json 同時有 "draft": true 與 "publishAt": "YYYY-MM-DDTHH:MM+08:00"
（由 md2article.py 的 frontmatter「publish:」寫入），所以到期前和草稿一樣：頁面上線但 noindex，
不進列表、sitemap、feed 與 IndexNow。到期後這支腳本：
  1. 移除該筆的 draft 與 publishAt
  2. 把 articles/<slug>.html 的 robots 從 noindex 改回可索引（18+ 文章維持 noindex）
之後要再跑 build-static.py、build-sitemap.py、build-feed.py 讓列表等產物跟上，
.github/workflows/scheduled-publish.yml 每 15 分鐘執行一次並推上 main。
沒有到期的文章時什麼都不改，可重複執行。date 已等於公開日，所以分享圖不必重產。

用法：
  python3 authoring/publish-scheduled.py            公開所有已到期的文章
  python3 authoring/publish-scheduled.py --dry-run  只列出會公開哪些
  python3 authoring/publish-scheduled.py --list     列出所有排程中的文章
"""
import json
import os
import pathlib
import sys
from datetime import datetime, timedelta, timezone

ROOT = pathlib.Path(__file__).resolve().parent.parent
ARTICLES = ROOT / "data" / "articles.json"
TAIPEI = timezone(timedelta(hours=8))
NOINDEX = '<meta name="robots" content="noindex, nofollow">'
INDEX = '<meta name="robots" content="index, follow, max-image-preview:large">'  # 與 article-template.html 一致


def main() -> None:
    dry, listing = "--dry-run" in sys.argv, "--list" in sys.argv
    data = json.loads(ARTICLES.read_text(encoding="utf-8"))
    now = datetime.now(TAIPEI)
    scheduled = sorted((a for a in data if a.get("publishAt")), key=lambda a: a["publishAt"])

    if listing:
        if not scheduled:
            print("目前沒有排程中的文章。")
        for a in scheduled:
            when = datetime.fromisoformat(a["publishAt"])
            state = "已到期，等待公開" if when <= now else "排程中"
            print(f"{when:%Y-%m-%d %H:%M}（{state}）{a['slug']}〈{a['title']}〉")
        return

    due = [a for a in scheduled if a.get("draft") and datetime.fromisoformat(a["publishAt"]) <= now]
    if not due:
        print("沒有到期的排程文章。")
        return
    for a in due:
        print(f"公開 {a['slug']}〈{a['title']}〉（排程 {a['publishAt']}）")
    if dry:
        return

    for a in due:
        del a["draft"], a["publishAt"]
        if a.get("adult"):  # 18+ 文章本來就必須 noindex
            continue
        page = ROOT / "articles" / f"{a['slug']}.html"
        text = page.read_text(encoding="utf-8")
        if NOINDEX not in text:
            sys.exit(f"✗ {page.relative_to(ROOT)}：找不到 {NOINDEX}，無法改回可索引")
        page.write_text(text.replace(NOINDEX, INDEX, 1), encoding="utf-8")
    ARTICLES.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    out = os.environ.get("GITHUB_OUTPUT")
    if out:  # 給 workflow 組 commit 訊息
        with open(out, "a", encoding="utf-8") as f:
            f.write("published=" + "、".join(f"〈{a['title']}〉" for a in due) + "\n")


if __name__ == "__main__":
    main()
