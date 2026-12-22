#!/usr/bin/env python3
"""產生公報版（封存的設計試驗，只用標準函式庫）。

用法：python3 lab/redesign/build.py
內容讀自 data/*.json 與站上既有頁面；長相在 src/<版本>/。字型另用 src/fonts.mjs 產生（見 README）。
"""
import re
import sys
from importlib import import_module
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'src'))
sys.dont_write_bytecode = True

import wrap  # noqa: E402
from content import Content  # noqa: E402


def night(css):
    """@night{…} → 系統深色與手動選深色兩份，避免兩處各改各的。"""
    out, i = [], 0
    while (j := css.find('@night{', i)) >= 0:
        k, depth = j + 7, 1
        while depth:
            depth += {'{': 1, '}': -1}.get(css[k], 0)
            k += 1
        body = css[j + 7:k - 1]
        out.append(css[i:j] + '@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){' + body + '}}\n:root[data-theme="dark"]{' + body + '}')
        i = k
    return ''.join(out) + css[i:]


def faces(mod):
    out = []
    for f, fam in mod.FONT_FACES.items():
        w = re.search(r'\d+$', f)
        out.append(f'@font-face{{font-family:"{fam}";src:url("fonts/{f}.woff2") format("woff2");font-weight:{w[0] if w else "normal"};font-display:swap}}')
    return '\n'.join(out) + '\n'


def main():
    c = Content(HERE.parent.parent)
    want = ['gazette']
    base = (HERE / 'src/base.js').read_text('utf-8')
    for v in want:
        mod = import_module(v + '.render')
        out = HERE / v
        (out / 'assets').mkdir(parents=True, exist_ok=True)
        (out / 'articles').mkdir(exist_ok=True)
        css = night(mod.css((HERE / f'src/{v}/style.css').read_text('utf-8')))
        (out / 'assets/style.css').write_text('/* 由 lab/redesign/build.py 產生，請改 src/ */\n' + faces(mod) + css, 'utf-8')
        (out / 'assets/app.js').write_text(base + (HERE / f'src/{v}/app.js').read_text('utf-8'), 'utf-8')
        pages = mod.render(c)
        wrap.learn(pages.values())
        for name, html in pages.items():
            (out / (name + '.html')).write_text(wrap.apply(html), 'utf-8')
        print(f'{v}：{len(pages)} 頁')


if __name__ == '__main__':
    main()
