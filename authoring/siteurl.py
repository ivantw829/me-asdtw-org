"""對外網址不帶 .html（GitHub Pages 會把 /about 對到 about.html）。

檔名與 authoring/*.json、data/*.json 裡的站內 path 仍寫 .html，輸出成連結時才用 clean() 轉換。
assets/js/site.js 有同樣規則的 clean()，兩邊要一致。
"""
import re


def clean(url: str) -> str:
    """只用於站內網址：about.html → about；index.html → ./；../index.html → ../。保留 ?query 與 #hash。"""
    path, sep, rest = re.match(r"([^?#]*)([?#]?)(.*)", url, re.S).groups()
    if path == "index.html" or path.endswith("/index.html"):
        path = path[: -len("index.html")] or "./"
    elif path.endswith(".html"):
        path = path[: -len(".html")]
    return path + sep + rest
