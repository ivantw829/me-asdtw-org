#!/usr/bin/env python3
"""新增一集 Podcast 到文章列表（不建站內頁面，卡片直接連到該集網址）。

  python3 authoring/add-episode.py https://… --title "集數標題" --summary "本集介紹" [--date YYYY-MM-DD]

同一網址重跑會更新該筆。之後照常用 authoring/ship.sh 發布。
"""
import argparse
import datetime
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ARTICLES = ROOT / "data" / "articles.json"
SHOW = "不是社工的社工"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("url", help="該集的 https:// 網址")
    p.add_argument("--title", required=True)
    p.add_argument("--summary", required=True)
    p.add_argument("--date", default=datetime.date.today().isoformat(), help="上架日期，預設今天")
    for lg, name in (("en", "英文"), ("ja", "日文")):
        p.add_argument(f"--title-{lg}", help=f"選填：{name}版列表顯示的標題")
        p.add_argument(f"--summary-{lg}", help=f"選填：{name}版列表顯示的摘要")
    args = p.parse_args()
    if not args.url.startswith("https://"):
        sys.exit("網址必須以 https:// 開頭")
    try:
        datetime.date.fromisoformat(args.date)
    except ValueError:
        sys.exit("日期格式必須是 YYYY-MM-DD")

    data = json.loads(ARTICLES.read_text(encoding="utf-8"))
    old = next((a for a in data if a.get("externalUrl") == args.url), None)
    slugs = {a["slug"] for a in data}
    base = slug = "podcast-" + args.date.replace("-", "")
    n = 2
    while slug in slugs:
        slug, n = f"{base}-{n}", n + 1
    entry = {"slug": old["slug"] if old else slug, "title": args.title, "date": args.date, "category": "Podcast",
             "tags": ["Podcast"], "summary": args.summary, "externalUrl": args.url, "externalSite": SHOW}
    i18n = dict((old or {}).get("i18n") or {})
    for lg in ("en", "ja"):
        tx = {k: v for k, v in (("title", getattr(args, f"title_{lg}")), ("summary", getattr(args, f"summary_{lg}"))) if v}
        if tx:
            i18n[lg] = {**i18n.get(lg, {}), **tx}
    if i18n:
        entry["i18n"] = i18n
    if old:
        data[data.index(old)] = entry
    else:
        data.append(entry)
    ARTICLES.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{'更新' if old else '新增'} {entry['slug']}：{args.title}")

    for script in ("build-static.py", "build-sitemap.py", "build-feed.py"):
        subprocess.run([sys.executable, str(ROOT / "authoring" / script)], check=True, stdout=subprocess.DEVNULL)
    sys.exit(subprocess.run([sys.executable, str(ROOT / "authoring" / "check.py")]).returncode)


if __name__ == "__main__":
    main()
