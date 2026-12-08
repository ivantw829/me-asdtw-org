#!/usr/bin/env python3
"""本機預覽伺服器：和 GitHub Pages 一樣，/about 會送出 about.html。只用標準函式庫。

用法：python3 authoring/serve.py [埠號，預設 8000]
"""
import functools
import http.server
import os
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent


class Handler(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        fs = super().translate_path(path)
        # articles.html 與 articles/ 目錄並存時，/articles 要送出前者
        if not path.split("?")[0].split("#")[0].endswith("/") and not os.path.isfile(fs) and os.path.isfile(fs + ".html"):
            return fs + ".html"
        return fs


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    server = http.server.ThreadingHTTPServer(("127.0.0.1", port), functools.partial(Handler, directory=str(ROOT)))
    print(f"預覽：http://localhost:{port}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
