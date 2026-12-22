"""公報。照臺灣選舉公報的體例排：粗外框、格線、直排標題、由右讀到左，用圈選欄當導覽與篩選。

寬螢幕標題直排在右邊，內容在左；窄螢幕全部改橫排。程式碼順序就是閱讀順序，位置只由 CSS 安排。
"""
import re

from gazette import art
from kit import CATS, a, act, esc, groups, license_html, nav_items, phr, shell, subnav_items, time_tag, share, tag_select

NAME = 'gazette'
FONT_FACES = {'gazette-heavy': 'Gazette Heavy', 'gazette-bold': 'Gazette Bold', 'gazette-text': 'Gazette', 'gazette-label': 'Gazette Label',
              'sans-400': 'Lab Sans', 'sans-700': 'Lab Sans'}
CN = '〇一二三四五六七八九'


def css(src):
    return src.replace('/*DAY-ART*/', art.css_vars('#3b6c70')).replace('/*NIGHT-ART*/', art.css_vars('#8fc3c0'))


def cn(n):
    """1–31 的中文數字。"""
    t, o = divmod(n, 10)
    return ('' if t == 0 else '十' if t == 1 else CN[t] + '十') + (CN[o] if o or not t else '')


def cy(y):
    return ''.join(CN[int(x)] for x in str(y))


def tcy(t):
    """直排時，一、二位數橫擺在一格裡，三位數逐字直立（樣式見 .tcy、.up）。
    不用 text-combine-upright：Chrome 在網頁字型載入後不會重算位置，數字會撞到隔壁行。"""
    return re.sub(r'(?<![\dA-Za-z/.,])(\d{1,3})(?![\dA-Za-z/.,])', lambda m: f'<span class="{"up" if len(m[1]) == 3 else "tcy"}">{m[1]}</span>', phr(t))


# ---------- 外殼 ----------
def pref(name, title, opts):
    return (f'<fieldset data-pref="{name}"><legend>{title}</legend><div class="votes">' + ''.join(
        f'<label class="vote"><input type="radio" name="{name}" value="{v}"{" checked" if v == "auto" else ""}><span>{t}</span></label>' for v, t in opts) + '</div></fieldset>')


def mast(c, page):
    s = c.site
    lang = 'index.html' if page == 'index' else page + '.html'
    has = lambda k: (c.root / k / lang).exists()
    langs = ''.join(f'<li><a href="@s/{k}/{lang if has(k) else "index.html"}" lang="{k}" hreflang="{k}">{t}</a></li>' for k, t in (('en', 'English'), ('ja', '日本語')))
    items = nav_items(s)
    on = next((n for n, _, kids in items if n == page or page in kids or (n == 'articles' and page.startswith('articles/'))), None)
    li = ''.join(f'<li><a class="vote" href="@p/{n}.html"{" aria-current=page" if n == page else " aria-current=true" if n == on else ""}><span>{label}</span></a></li>' for n, label, _ in items)
    return f'''<header class="mast"><p class="brand"><a href="@p/index.html">{s['name']}</a></p><p class="tag">{s['tagline']['zh-Hant-TW']}</p>
<nav aria-label="切換語言"><ul class="langs">{langs}</ul></nav>
<details class="prefs" data-menu data-js hidden><summary>顯示</summary><div class="panel">{pref('theme', '明暗', [('auto', '跟隨系統'), ('light', '日間'), ('dark', '夜間')])}{pref('size', '字級', [('auto', '標準'), ('l', '大'), ('xl', '特大')])}{pref('face', '內文字體', [('auto', '明體'), ('sans', '黑體')])}<div class="wide-only">{pref('dir', '標題方向', [('auto', '直排'), ('h', '橫排')])}</div></div></details></header>
<nav class="ballot" aria-label="主要導覽"><ul>{li}</ul></nav>
'''


def foot(c):
    s = c.site
    row = ''
    for i, col in enumerate(s['footerNav']):
        row += (f'<nav aria-labelledby="fn{i}"><h2 id="fn{i}">{col["title"]["zh-Hant-TW"]}</h2><ul>'
                + ''.join(f'<li><a href="@p/{x["path"]}">{x["label"]["zh-Hant-TW"]}</a></li>' for x in col['items']) + '</ul></nav>')
    links = ''
    for x in s['links']:
        lab = x['label'] if isinstance(x['label'], str) else x['label']['zh-Hant-TW']
        links += f'<li>{a(lab, x["href"], True) if "href" in x else a(lab, "@s/" + x["path"])}</li>'
    fr = ''.join(f'<li>{a(x["label"], x["href"], True)}</li>' for x in s['friends'])
    return f'''<footer class="foot">{row}<nav aria-labelledby="fn8"><h2 id="fn8">社群與訂閱</h2><ul>{links}</ul></nav>
<nav aria-labelledby="fn9"><h2 id="fn9">友站</h2><ul>{fr}</ul></nav>
<div class="fine"><p class="acts"><a class="btn main" href="@p/sponsor.html">贊助行動</a><a class="btn" href="mailto:{s['email']}">寄信聯絡</a></p>
<p>{s['disclaimer']['zh-Hant-TW']}</p><p>{license_html(s)}</p><p>© 2026 {s['name']}</p></div></footer>
'''


def page(c, name, title, desc, main, depth=0, cls=''):
    body = f'<div class="frame">{mast(c, name)}<main id="main" class="{cls}">{main}</main>\n{foot(c)}</div>'
    return shell(NAME, name, title, desc, body, depth, theme=('#f8f6ec', '#1a1b13'))


def spine(t, extra=''):
    n = len(t)
    size = 't-s' if n <= 5 else 't-m' if n <= 9 else 't-l' if n <= 20 else 't-x'
    return f'<header class="spine {size}"><h1>{tcy(t)}</h1>{extra}</header>'


def acts(xs, of=''):
    return '<p class="acts">' + ''.join(act(x, of=of) for x in xs) + '</p>' if xs else ''


def box(id_, title, body, sub='', top='', cls='', attrs=''):
    s = f'<p class="sub">{sub}</p>' if sub else ''
    if not title:
        return f'<section class="box bare {cls}"><div class="cell">{s}{top}{body}</div></section>'
    return f'<section class="box {cls}" aria-labelledby="{id_}"{attrs}><h2 id="{id_}"><span>{tcy(title)}</span></h2><div class="cell">{s}{top}{body}</div></section>'


def subnav(c, name):
    lab, items = subnav_items(c.site, name)
    if not items:
        return ''
    return f'<nav class="votes" aria-label="{lab}"><ul>' + ''.join(
        f'<li><a class="vote" href="@p/{n}.html"{" aria-current=page" if n == name else ""}><span>{t}</span></a></li>' for n, t in items) + '</ul></nav>'


def more(c, name):
    m = c.pages[name]['more']
    return box('more', '', f'<h2 class="flat">{phr(m["title"])}</h2><p class="sub">{m["sub"]}</p>' + blocks(m['blocks']), cls='wood')   # 內容很短，標題不直排


def blocks(bs, h=3):
    out = []
    for b in bs:
        t = b['t']
        if t == 'p':
            out.append(f'<p>{b["html"]}</p>')
        elif t in ('ul', 'ol'):
            out.append(f'<{t} class="list">' + ''.join(f'<li>{x}</li>' for x in b['items']) + f'</{t}>')
        elif t == 'actions':
            out.append(acts(b['items']))
        elif t == 'note':
            ti = (f'<h2>{esc(b["title"])}</h2>' if b['h2'] else f'<p class="note-t">{esc(b["title"])}</p>') if b['title'] else ''
            out.append(f'<div class="note">{ti}{blocks(b["blocks"], h)}</div>')
        elif t == 'rows':
            out.append('<ul class="rows">' + ''.join(row(x) for x in b['items']) + '</ul>')
        elif t == 'cards':
            out.append('<div class="cells">' + ''.join(
                f'<article><h{h}>{phr(x["title"])}</h{h}>' + ''.join(f'<p>{y}</p>' for y in x['body']) + acts(x['actions']) + '</article>' for x in b['items']) + '</div>')
        elif t == 'names':
            out.append('<ul class="names">' + ''.join(f'<li>{esc(x)}</li>' for x in b['items']) + '</ul>')
        elif t == 'bio':
            out.append(f'<article class="bio"><h{h}>{esc(b["title"])}</h{h}><p id="{b["id"]}">{esc(b["text"])}</p>'
                       f'<p class="acts"><button class="btn" type="button" data-copy="{b["id"]}" hidden>複製文字<span class="sr">：{esc(b["title"])}</span></button></p></article>')
        elif t == 'portrait':
            out.append(f'<div class="portrait"><img src="{b["src"]}" alt="{esc(b["alt"])}" width="512" height="512" loading="lazy"><div>{blocks(b["blocks"], h)}</div></div>')
        elif t == 'steps':
            out.append('<ol class="steps">' + ''.join(f'<li><h{h}>{esc(x["title"])}</h{h}>' + ''.join(f'<p>{y}</p>' for y in x['body'])
                       + f'<figure>{x["svg"]}</figure></li>' for x in b['items']) + '</ol>')
        elif t == 'bank':
            out.append('<dl class="form">' + ''.join(f'<div><dt>{k}</dt><dd{" id=bank-no" if k == "帳號" else ""}>{v}</dd></div>' for k, v in b['items'])
                       + '</dl><p class="acts"><button class="btn" type="button" data-copy="bank-no" hidden>複製帳號</button></p>')
    return ''.join(out)


def row(x):
    k, v = esc(x['label']), esc(x['value'])
    m = re.match(r'(\d{4}/\d\d/\d\d)｜(.*)', x['label'])
    if m:
        k = f'<span class="date">{m[1]}</span><span>{esc(m[2])}</span>'
    goal = re.match(r'(\d+) / (\d+|∞)', x['value'])
    tally = ''
    if goal:   # 募款進度：十格，募到一成蓋一格
        n = 0 if goal[2] == '∞' else round(10 * int(goal[1]) / int(goal[2]))
        tally = '<span class="tally" aria-hidden="true">' + ''.join(f'<i{" class=y" if i < n else ""}></i>' for i in range(10)) + '</span>'
    inner = f'<span class="k">{k}</span><span class="v">{v}</span>{tally}'
    return f'<li>{a(inner, x["href"], x["ext"], html=True) if x.get("href") else f"<div>{inner}</div>"}</li>'


def dialogs(p):
    return ''.join(
        f'<dialog class="slip" id="{d["id"]}" popover aria-labelledby="{d["id"]}-t"><h2 id="{d["id"]}-t">{esc(d["title"])}</h2>{blocks(d["blocks"])}'
        f'<p class="acts"><button class="btn" type="button" popovertarget="{d["id"]}" popovertargetaction="hide">關閉</button></p></dialog>' for d in p.get('dialogs', []))


def chooser(unit, cats, counts, total, search='', legend='依分類篩選', more=''):
    opts = [('', '全部', total)] + [(k, k, counts[k]) for k in cats]
    r = ''.join(f'<label class="vote"><input type="radio" name="category" value="{esc(v)}"{" checked" if not v else ""}><span>{esc(t)} <b>{n}</b></span></label>' for v, t, n in opts)
    q = (f'<p class="find"><label for="q">{search}</label><input id="q" name="q" type="search" autocomplete="off"></p>' if search else '')
    return (f'<form class="choose" data-filter="list" data-unit="{unit}" action="" hidden><fieldset><legend>{legend}</legend><div class="votes">{r}</div></fieldset>{q}{more}'
            f'<p class="count" data-count></p></form>')


def table(cap, heads, rows, cls=''):
    """真正的表格；窄螢幕會改排成一筆一塊，所以把角色寫明，報讀器仍當表格讀。"""
    th = ''.join(f'<th scope="col" role="columnheader">{h}</th>' for h in heads)
    return (f'<table class="reg {cls}" role="table"><caption class="sr">{cap}</caption><thead role="rowgroup"><tr role="row">{th}</tr></thead><tbody role="rowgroup">{"".join(rows)}</tbody></table>')


def td(x, cls=''):
    return f'<td role="cell"{f" class={cls}" if cls else ""}>{x}</td>'


# ---------- 各頁 ----------
def home(c):
    p = c.pages['index']
    iss = ''.join(f'<li><span>{"<wbr>".join(esc(x) for x in i)}</span></li>' for i in p['issues'])
    front = f'''<div class="front">
<div class="who"><p class="hello"><span lang="en">HELLO</span>，我是</p><h1>{p['h1']}</h1></div>
<div class="photo"><img src="@s/assets/img/hero.webp" alt="{esc(p['alt'])}" width="777" height="1100" fetchpriority="high"></div>
<div class="bill"><p class="role">{p['role']}</p><p class="intro">{p['intro']}</p>{acts(p['actions'])}</div>
<section class="planks" aria-labelledby="issues"><h2 id="issues">{p['issues_title']}</h2><ul>{iss}</ul></section></div>'''
    li = ''
    for x in c.articles[:3]:
        li += (f'<li><h3>{a(tcy(x["title"]), x["href"], x["ext"], html=True)}</h3><p>{esc(x["summary"])}</p>'
               f'<p class="m">{time_tag(x["d"], cn(x["d"].month) + "月" + cn(x["d"].day) + "日")}　{x["category"]}　{tcy(x["length"])}</p></li>')
    l = p['latest']
    news = f'<section class="box news" aria-labelledby="latest"><h2 id="latest"><span>{l["title"]}</span></h2><div class="cell"><p class="sub">{esc(l["sub"])}</p><ol>{li}</ol>{acts([l["more"]])}</div></section>'
    t = p['tree']
    parts = ''
    for b in t['branches']:
        rows = []
        for i in b['issues']:
            n = len(i['leaves'])
            for k, x in enumerate(i['leaves']):
                head = f'<th scope="row" role="rowheader"{f" rowspan={n}" if n > 1 else ""}>{esc(i["title"])}</th>' if k == 0 else ''
                note = f'<p class="aside">{x["note"]}</p>' if x['note'] else ''
                roles = '、'.join(f'<b class="hl">{esc(r["t"])}</b>' if r['hot'] else esc(r['t']) for r in x['roles'])
                rows.append(f'<tr role="row"{" class=first" if k == 0 else ""}>{head}{td(x["html"] + note)}{td(roles, "roles")}</tr>')
        parts += (f'<section class="branch" aria-labelledby="{b["id"]}"><div class="branch-t"><h3 id="{b["id"]}">{esc(b["title"])}</h3>{acts(b["actions"])}</div>'
                  f'{table(b["title"] + "：議題、項目、角色與數據", ["議題", "項目", "角色與數據"], rows, "tree")}</section>')
    tree = box('tree', t['title'], parts, esc(t['sub']), cls='wood')
    k = p['contact']
    contact = box('contact', k['title'], blocks(k['blocks']), k['sub'])
    return page(c, 'index', p['title'], p['desc'], front + news + tree + contact, cls='home')


def inner(c, name, title, first, rest):
    p = c.pages[name]
    sub = f'<p class="lead">{p["sub"]}</p>' if p['sub'] else ''
    main = f'{spine(p["h1"])}<div class="body"><div class="open">{sub}{first}</div>{rest}</div>'
    return page(c, name, p['title'], p['desc'], main, cls='inner')


def plain(c, name):
    p = c.pages[name]
    secs = list(p['sections'])
    first = blocks(p['intro']) + subnav(c, name)
    if name == 'about':   # 沒有標題的第一段就是自我介紹，和角色圖放在一起
        first = f'<div class="hi">{blocks(secs.pop(0)["blocks"])}</div>' + first
    out = ''.join(box(s['id'] or f's{i}', s['title'], blocks(s['blocks']), s['sub'], acts(s.get('acts'))) for i, s in enumerate(secs))
    if name == 'about':
        first += '<div class="photo"><img src="@s/assets/img/hero.webp" alt="賴奕帆的頭像插畫：戴著貓耳帽的短髮角色" width="777" height="1100"></div>'
    return inner(c, name, p['h1'], first, out + dialogs(p)).replace('<div class="open">', '<div class="open with-photo">' if name == 'about' else '<div class="open">', 1)


def articles(c):
    n = {k: sum(x['category'] == k for x in c.articles) for k in CATS}
    out = ''
    for (y, m), xs in groups(c.articles, lambda x: (x['d'].year, x['d'].month)):
        rows = [f'<tr role="row" data-cat="{x["category"]}" data-tags="{esc("|".join(x["tags"]))}" data-text="{esc((x["title"] + " " + x["summary"] + " " + " ".join(x["tags"])).lower())}">'
                + td(time_tag(x['d'], f'{x["d"].month}/{x["d"].day}'), 'date') + td(x['category'], 'kind')
                + td(f'<h3>{a(phr(x["title"]), x["href"], x["ext"], html=True)}</h3><p>{esc(x["summary"])}</p>', 'main') + td(x['length'], 'len') + '</tr>' for x in xs]
        t = f'{cy(y)}年{cn(m)}月'
        out += box(f'm{y}{m:02}', t, table(f'{y} 年 {m} 月的文章', ['日期', '分類', '標題與摘要', '篇幅'], rows, 'arts'), cls='flush', attrs=' data-group')
    out = f'<div id="list">{out}</div><div class="box bare" data-none hidden><div class="cell"><p>沒有符合的文章。換個分類或關鍵字試試。</p></div></div>'
    return inner(c, 'articles', '', chooser('篇', CATS, n, len(c.articles), '搜尋標題、摘要或標籤', more=tag_select(c.pages['articles']['tags'])), out)


def advocacy(c):
    st = ['持續倡議', '政策研商']
    n = {k: sum(x['status'] == k for x in c.advocacy) for k in st}
    out = ''
    for x in c.advocacy:
        rows = [f'<tr role="row">{td(esc(m["when"]) if m["when"] else "", "date")}{td(esc(m["what"]))}</tr>' for m in x['milestones']]
        out += (f'<article class="box plank" data-cat="{x["status"]}" data-text="" id="{x["id"]}" aria-labelledby="{x["id"]}-t"><h2 id="{x["id"]}-t"><span>{tcy(x["title"])}</span></h2><div class="cell">'
                f'<dl class="form three"><div><dt>階段</dt><dd>{x["status"]}</dd></div><div><dt>領域</dt><dd>{esc(x["topic"])}</dd></div><div><dt>更新</dt><dd>{x["upd"]}</dd></div></dl>'
                f'<p class="say">{esc(x["summary"])}</p>{table(x["title"] + "的進度", ["日期", "進度"], rows, "steps-t")}{acts(x["links"])}</div></article>')
    return inner(c, 'advocacy', '', subnav(c, 'advocacy') + chooser('個議題', st, n, len(c.advocacy), legend='依推動階段篩選'), f'<div id="list">{out}</div>' + more(c, 'advocacy'))


STAMP = {'確定出席': 'yes', '擺攤駐點': 'yes', '未出席': 'no', '非實體活動': 'na'}


def events(c):
    p = c.pages['events']
    st = list(dict.fromkeys(e['status'] for e in c.events))
    n = {k: sum(x['status'] == k for x in c.events) for k in st}
    out = ''
    for (y, m), xs in groups(list(reversed(c.events)), lambda x: (x['d'].year, x['d'].month)):
        li = ''
        for e in xs:
            facts = [('時間', e['day'] + ((' ' + e['clock']) if e['clock'] else '')), ('地點', e['location']), ('主辦', e.get('organizer'))]
            dl = ''.join(f'<div><dt>{k}</dt><dd>{esc(v)}</dd></div>' for k, v in facts if v)
            li += (f'<li class="ev" id="{e["id"]}" data-cat="{e["status"]}" data-text="" data-day="{(e["end"] or e["d"]).isoformat()}">'
                   f'<p class="day">{time_tag(e["d"], "%d/%d" % (e["d"].month, e["d"].day))}<span>週{e["wd"]}</span></p>'
                   f'<div class="what"><h3>{phr(e["title"])}</h3><dl class="form">{dl}</dl>'
                   + (f'<p>{esc(e["summary"])}</p>' if e.get('summary') else '') + (f'<p>{esc(e["absentNote"])}</p>' if e.get('absentNote') else '')
                   + '<p class="acts">' + ''.join(act(y_) for y_ in e['links']) + share(e) + '</p></div>'
                   f'<p class="mark {STAMP[e["status"]]}"><span>{e["status"]}</span><span>{e["category"]}</span><span data-rel hidden></span></p></li>')
        out += box(f'm{y}{m:02}', f'{cy(y)}年{cn(m)}月', f'<ol class="evs">{li}</ol>', cls='flush', attrs=' data-group')
    meet = box('meet', p['meet']['title'], blocks(p['meet']['blocks']))
    return inner(c, 'events', '', f'<p>{p["tz"]}</p>' + chooser('場', st, n, len(c.events), legend='依出席狀態篩選'), f'<div id="list">{out}</div>' + meet)


def timeline(c):
    p = c.pages['timeline']
    cats = ['社會倡議', '政策參與', '社會服務', '研習', '研究', '組織參與']
    n = {k: sum(x['category'] == k for x in c.timeline) for k in cats}
    out = ''
    for y, xs in groups(c.timeline, lambda x: x['d'].year):
        rows = [f'<tr role="row" data-cat="{x["category"]}" data-text="">' + td(f'<time datetime="{x["date"]}">{x["display"][5:]}</time>', 'date') + td(x['category'], 'kind')
                + td(a(x['title'], x['href'], x['ext']) if x['href'] else esc(x['title']), 'main') + td(esc(x.get('role') or ''), 'len') + '</tr>' for x in xs]
        out += box(f'y{y}', f'{cy(y)}年', table(f'{y} 年的經歷', ['日期', '類別', '紀錄', '角色'], rows, 'past'), cls='flush year', attrs=' data-group')
    k = p['certs']
    return inner(c, 'timeline', '', subnav(c, 'timeline') + chooser('筆', cats, n, len(c.timeline), legend='依經歷類別篩選'), f'<div id="list">{out}</div>' + box('cert', k['title'], blocks(k['blocks'])))


def projects(c):
    cats = list(dict.fromkeys(x['category'] for x in c.projects))
    n = {k: sum(x['category'] == k for x in c.projects) for k in cats}
    li = ''.join(
        f'<li data-cat="{x["category"]}" data-text=""><p class="kind">{x["category"]}</p><h2>{phr(x["title"])}</h2><p class="badges">{"　".join(esc(b) for b in x["badges"])}</p>'
        f'<p>{esc(x["summary"])}</p>{acts(x["links"], x["title"])}</li>' for x in c.projects)
    return inner(c, 'projects', '', subnav(c, 'projects') + chooser('件', cats, n, len(c.projects), legend='依作品類型篩選'), f'<ul class="cells works" id="list">{li}</ul>' + more(c, 'projects'))


def notfound(c):
    main = spine('找不到這個頁面') + ('<div class="body"><div class="open"><p class="lead">網址可能打錯了，或文章已經改名、被移除。</p>'
            '<p class="acts"><a class="btn main" href="@p/index.html">回首頁</a><a class="btn" href="@p/articles.html">看全部文章</a></p>'
            '<p lang="en">Page not found. The address may be mistyped, or the page may have moved. <a href="@s/en/index.html">Go to the English home page</a>.</p>'
            '<p lang="ja">ページが見つかりません。URL が間違っているか、ページが移動した可能性があります。<a href="@s/ja/index.html">日本語のトップページへ</a></p></div></div>')
    return page(c, '404', '找不到頁面｜賴奕帆', '找不到這個頁面。', main, cls='inner')


def post(c, x):
    art_ = x['a']
    d = art_['d']
    tags = '、'.join(f'<a href="@p/articles.html?tag={esc(t)}">{esc(t)}</a>' for t in art_['tags'])
    f = [('分類', f'<a href="@p/articles.html?category={art_["category"]}">{art_["category"]}</a>'), ('日期', time_tag(d))]
    if art_.get('updated'):
        f.append(('更新', art_['updated'].replace('-', '/')))
    f += [('篇幅', art_['length']), ('標籤', tags)]
    form = '<dl class="form meta">' + ''.join(f'<div><dt>{k}</dt><dd>{v}</dd></div>' for k, v in f) + '</dl>'
    toc = [t for t in x['toc'] if t['lv'] == 2]
    side = ('<nav class="toc" aria-labelledby="toc"><h2 id="toc">本文段落</h2><ol>' + ''.join(f'<li><a href="#{t["id"]}">{esc(t["text"])}</a></li>' for t in toc) + '</ol></nav>') if len(toc) > 1 else ''
    nb = ''.join(f'<li><a href="{y["href"]}"><span>{lab}</span>{esc(y["title"])}</a></li>' for lab, y in (('較舊的一篇', x['older']), ('較新的一篇', x['newer'])) if y)
    src = f'<aside class="sources" aria-label="參考資料">{x["sources"]}</aside>' if x['sources'] else ''
    main = f'''{spine(x['h1'])}<div class="body"><article class="read"><div class="side"><p class="lead">{esc(x['summary'])}</p>{form}{side}</div>
<div class="copy"><div class="text">{x['body']}</div>{src}</div></article>
<nav class="nbs" aria-label="前後文章"><ul>{nb}</ul></nav></div>'''
    return page(c, 'articles/' + x['slug'], x['title'], x['desc'], main, 1, 'inner post')


def render(c):
    out = {'index': home(c), 'articles': articles(c), 'advocacy': advocacy(c), 'events': events(c), 'timeline': timeline(c), 'projects': projects(c), '404': notfound(c)}
    for n in ('about', 'now', 'uses', 'press', 'sponsor', 'join'):
        out[n] = plain(c, n)
    for s, x in c.posts.items():
        out['articles/' + s] = post(c, x)
    return out
