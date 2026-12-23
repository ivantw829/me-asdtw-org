"""對外網址不帶 .html（GitHub Pages 會把 /about 對到 about.html）。

檔名與 authoring/*.json、data/*.json 裡的站內 path 仍寫 .html，輸出成連結時才用 clean() 轉換。
assets/js/site.js 有同樣規則的 clean()，兩邊要一致。
"""
import json
import pathlib
import re

from i18n import LANGS, PREFIX, ZH

ROOT = pathlib.Path(__file__).resolve().parent.parent


def clean(url: str) -> str:
    """只用於站內網址：about.html → about；index.html → ./；../index.html → ../。保留 ?query 與 #hash。"""
    path, sep, rest = re.match(r"([^?#]*)([?#]?)(.*)", url, re.S).groups()
    if path == "index.html" or path.endswith("/index.html"):
        path = path[: -len("index.html")] or "./"
    elif path.endswith(".html"):
        path = path[: -len(".html")]
    return path + sep + rest


def moved_articles() -> list:
    """曾經刊在本站、後來搬到別的網站的文章（data/articles.json 的 moved: true）。"""
    data = json.loads((ROOT / "data" / "articles.json").read_text(encoding="utf-8"))
    return [a for a in data if a.get("moved")]


def article_pages() -> list:
    """articles/*.html 裡真正的文章頁；不含 build-static.py 為搬走的文章產生的轉址頁。"""
    skip = {a["slug"] for a in moved_articles()}
    return [p for p in sorted((ROOT / "articles").glob("*.html")) if p.stem not in skip]


def locale_article_pages() -> list:
    """有翻譯的文章：en/articles/*.html 與 ja/articles/*.html（手寫翻譯，檔名與中文版相同）。"""
    return [p for lg in LANGS if lg != ZH for p in sorted((ROOT / PREFIX[lg] / "articles").glob("*.html"))]


def article_exists(slug: str, lang: str) -> bool:
    """這篇文章有沒有這個語言的版本。"""
    return (ROOT / PREFIX[lang] / "articles" / f"{slug}.html").is_file()
