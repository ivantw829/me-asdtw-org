"""輸出工具：跳脫、連結、頁面外殼。長相由 gazette/render.py 與 style.css 決定。"""
import re
from html import escape

from content import EXT_NOTE

CATS = ['心得分享', '技術教學', 'Podcast']


def esc(s):
    return escape(str(s), quote=True)


def a(label, href, ext=False, cls='', attrs='', html=False):
    """連結。外連一律另開新視窗，並附給報讀器的說明。"""
    lab = label if html else esc(label)
    c = f' class="{cls}"' if cls else ''
    e = ' target="_blank" rel="noopener"' if ext else ''
    n = f'<span class="sr">{EXT_NOTE}</span>' if ext else ''
    return f'<a{c} href="{esc(href)}"{e}{" " + attrs if attrs else ""}>{lab}{n}</a>'


def phr(t):
    """標題只在詞組之間換行：配合 CSS 的 word-break: keep-all，在「的」之後、「與」之前等處給斷行機會。"""
    t = esc(t)
    t = re.sub(r'(?<=[\u4e00-\u9fff]{2}的)(?<!不是社工的)(?=[\u4e00-\u9fff]{2})', '<wbr>', t)
    return re.sub(r'(?<=[\u4e00-\u9fff]{2})(?<!參)(?<!賦)(?=與(?!者|會|權)[\u4e00-\u9fff]{2})', '<wbr>', t)


def act(x, cls='btn', of=''):
    """中性的 action（連結或開啟對話框的按鈕）。of：同一頁有好幾個同名連結時，補給報讀器聽的對象。"""
    c = cls + (' main' if x.get('main') else '')
    if x.get('dialog'):
        return f'<button class="{c} here" type="button" popovertarget="{x["dialog"]}">{esc(x["label"])}</button>'
    lab = esc(x['label']) + (f'<span class="sr">：{esc(of)}</span>' if of else '')
    return a(lab, x['href'], x.get('ext'), c, html=True)


def share(e):
    """行程的分享連結：平常連到該場的專屬頁；瀏覽器能複製時，base.js 會換成「複製網址」的按鈕。"""
    return f'<a class="btn" href="{e["page"]}" data-share="{e["url"]}">分享連結<span class="sr">：{esc(e["title"])}</span></a>'


def tag_select(tags):
    """主題標籤篩選：用原生選單，標籤再多也不佔版面。"""
    return ('<p class="find"><label for="tag">主題標籤</label><select id="tag" name="tag"><option value="">全部標籤</option>'
            + ''.join(f'<option value="{esc(t)}">{esc(t)}（{n}）</option>' for t, n in tags) + '</select></p>')


def when(d, sep=' '):
    return f'{d.year}{sep}年{sep}{d.month}{sep}月{sep}{d.day}{sep}日' if sep else f'{d.year}/{d.month:02}/{d.day:02}'


def time_tag(d, text=None, cls=''):
    c = f' class="{cls}"' if cls else ''
    return f'<time{c} datetime="{d.isoformat()}">{text or when(d)}</time>'


def nav_items(site):
    """主導覽：[(頁名, 文字, [子頁…])]"""
    return [(n['path'][:-5], n['label']['zh-Hant-TW'], [c[:-5] for c in n.get('children', [])]) for n in site['nav']]


def subnav_items(site, page):
    for s in site['subnavs']:
        items = [(i['path'][:-5], i['label']['zh-Hant-TW']) for i in s['items']]
        if page in [i[0] for i in items]:
            return s['label']['zh-Hant-TW'], items
    return None, []


def license_html(site):
    out = []
    for p in site['license']:
        if 'label' in p:
            h = p['href']
            out.append(a(p['label']['zh-Hant-TW'].replace(EXT_NOTE, ''), h['zh-Hant-TW'] if isinstance(h, dict) else h, True))
        else:
            out.append(esc(p['zh-Hant-TW'].strip()))
    return ''.join(out)


def shell(v, page, title, desc, body, depth, css_v='', extra_head='', theme=('#f8f6ec', '#1a1b15')):
    """整頁外殼。depth：這一頁在版本資料夾底下第幾層。"""
    p, s, l = '../' * depth or './', '../' * (depth + 3), '../' * (depth + 1)
    lang = {k: ('@s/%s/' % k) + ('index.html' if page == 'index' else f'{page}.html') for k in ('en', 'ja')}
    html = f'''<!doctype html>
<html lang="zh-Hant-TW" class="no-js" data-page="{esc(page.split('/')[0])}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<meta name="robots" content="noindex, nofollow">
<meta name="theme-color" content="{theme[0]}" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="{theme[1]}" media="(prefers-color-scheme: dark)">
<link rel="icon" href="@s/favicon.ico" sizes="48x48">
<link rel="stylesheet" href="@p/assets/style.css{css_v}">
<script>(function(h){{h.className='js';try{{var s=JSON.parse(localStorage.getItem('lab-{v}')||'{{}}');for(var k in s)h.setAttribute('data-'+k,s[k])}}catch(e){{}}}})(document.documentElement)</script>
<script defer src="@p/assets/app.js{css_v}"></script>{extra_head}
</head>
<body>
<a class="skip" href="#main">跳到主要內容</a>
{body}
<nav class="lab" aria-label="關於這個版本"><p>這是封存的設計試驗，不是正式版，內容停在 2026 年 12 月 22 日。</p><ul><li>{a('前往正式網站', 'https://me.asdtw.org/', True)}</li></ul></nav>
<p class="sr" role="status" data-live></p>
</body>
</html>
'''
    return html.replace('@p/', p if depth else '').replace('@s/', s).replace('@l/', l)


def page_file(page):
    return page + '.html'


def groups(items, key):
    """保留順序分組。"""
    out = []
    for x in items:
        k = key(x)
        if not out or out[-1][0] != k:
            out.append((k, []))
        out[-1][1].append(x)
    return out


def strip_tags(s):
    return re.sub(r'<[^>]+>', '', s)
