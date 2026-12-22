"""把站上既有的資料與頁面讀成「中性內容」，三個版本各自決定長相。

規則：文字一律取自 data/*.json 與既有頁面，不在這裡改寫。
連結先寫成佔位：@p/ 是試驗版自己的頁面、@s/ 是本站根目錄的素材，輸出時再換成相對路徑。
"""
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit, unquote

from dom import Node, parse

PAGES = ['index', 'about', 'articles', 'advocacy', 'events', 'timeline', 'projects',
         'now', 'uses', 'press', 'sponsor', 'join', '404']
WEEK = '一二三四五六日'
EXT_NOTE = '（另開新視窗）'


def clean(s):
    return re.sub(r'\s+', ' ', s).strip()


class Content:
    def __init__(self, root):
        self.root = Path(root)
        self.site = json.loads((self.root / 'authoring/site.json').read_text('utf-8'))
        self.slugs = {p.stem for p in (self.root / 'articles').glob('*.html')}
        self.articles = self._articles()
        self.events = self._events()
        self.advocacy = self._advocacy()
        self.timeline = self._timeline()
        self.projects = self._projects()
        self.pages = {n: getattr(self, '_page_' + n, lambda n=n: self._page(n))() for n in PAGES if n != '404'}
        self.posts = {a['slug']: self._post(a) for a in self.articles if a['local']}
        order = [a for a in self.articles if a['local']]
        for i, a in enumerate(order):
            self.posts[a['slug']]['newer'] = order[i - 1] if i else None
            self.posts[a['slug']]['older'] = order[i + 1] if i + 1 < len(order) else None

    # ---------- 基本 ----------
    def _json(self, name):
        return json.loads((self.root / f'data/{name}.json').read_text('utf-8'))

    def _main(self, rel):
        return parse((self.root / rel).read_text('utf-8')).one('main')

    def _head(self, rel):
        r = parse((self.root / rel).read_text('utf-8'))
        d = next(m.attrs['content'] for m in r.all('meta') if m.attrs.get('name') == 'description')
        return clean(r.one('title').text()), d

    def link(self, href, base=''):
        """回傳 (新網址, 是否外連)。base 是來源頁所在的資料夾（articles/ 或空）。"""
        if not href or href.startswith('#'):
            return href, False
        if re.match(r'(mailto|tel|webcal):', href):
            return href, False
        u = urlsplit(href)
        if u.scheme in ('http', 'https') and u.netloc != 'me.asdtw.org':
            return href, True
        path = unquote(u.path)
        if not (u.netloc or path.startswith('/')):
            parts = [x for x in (base + path).split('/')]
            out = []
            for x in parts:
                if x == '..':
                    out and out.pop()
                elif x not in ('.', ''):
                    out.append(x)
            path = '/'.join(out) + ('/' if path.endswith('/') and out else '')
        path = path.strip('/') if path.strip('/') not in ('en', 'ja') else path.strip('/') + '/index'
        tail = ('?' + unquote(u.query) if u.query else '') + ('#' + u.fragment if u.fragment else '')
        stem = path[:-5] if path.endswith('.html') else path
        if stem == '':
            return '@p/index.html' + tail, False
        if stem in PAGES:
            return f'@p/{stem}.html' + tail, False
        if stem.startswith('articles/') and stem[9:] in self.slugs:
            return f'@p/{stem}.html' + tail, False
        if (self.root / (stem + '.html')).exists():
            return f'@s/{stem}.html' + tail, False
        return f'@s/{path}' + tail, False

    def rich(self, node, base='', keep=()):
        """清理一段既有 HTML：改寫連結與圖片、拿掉舊 class、把「↗」交給各版的 CSS。"""
        for n in list(node.walk()):
            if n.tag == 'a':
                href, ext = self.link(n.attrs.get('href'), base)
                n.attrs = {'href': href}
                if ext:
                    n.attrs.update(target='_blank', rel='noopener')
                    for k in list(n.walk()):
                        if k.tag == 'span' and k.attrs.get('aria-hidden') == 'true' and clean(k.text()) in ('↗', '→'):
                            k.remove()
                    about, s = self._about(n), next((k for k in n.walk() if k.has('sr-only')), None)
                    if s is None:
                        s = Node('span', {'class': 'sr-only'}, n)
                        s.kids.append(EXT_NOTE)
                        n.kids.append(s)
                    if about:
                        s.kids.insert(0, about)
                    for h in [n, *n.walk()]:
                        h.kids = [re.sub(r'\s*↗\s*', '', k) if isinstance(k, str) else k for k in h.kids]
                    self._trim(n)
            elif n.tag == 'img':
                for a in ('src',):
                    n.attrs[a] = self.link(n.attrs[a], base)[0]
                if n.attrs.get('srcset'):
                    n.attrs['srcset'] = ', '.join(
                        ' '.join([self.link(p.split()[0], base)[0], *p.split()[1:]]) for p in n.attrs['srcset'].split(','))
        for n in node.walk():
            c = [x for x in n.cls if x in keep]
            if n.has('sr-only'):
                c = ['sr']
            n.set_class(*c)
            for a in ('style', 'data-lightbox'):
                n.attrs.pop(a, None)
        return node

    @staticmethod
    def _about(a):
        """「連結」「官方網站」這類單獨聽不出對象的連結：從同一個清單項目找標題，補給報讀器聽（畫面不變）。"""
        li = a
        while li is not None and li.tag != 'li':
            li = li.parent
        if li is None or clean(a.text().replace('↗', '').replace(EXT_NOTE, '')) not in ('連結', '官方網站', '官網', '全文', 'GitHub'):
            return ''
        m, b = re.search('〈([^〉]+)〉', li.text()), li.one('strong')
        t = m[1] if m else clean(b.text()) if b else ''
        return '：' + t if t else ''

    @staticmethod
    def _trim(a):
        """「文字 <span sr>」之間多餘的空白。"""
        for i, k in enumerate(a.kids[:-1]):
            nxt = a.kids[i + 1]
            if isinstance(k, str) and isinstance(nxt, Node) and nxt.has('sr-only'):
                a.kids[i] = k.rstrip()

    def rich_inner(self, node, base='', keep=()):
        return self.rich(node, base, keep).inner().strip()

    def action(self, n):
        """按鈕或連結 → 中性的 action。"""
        if n.tag == 'button':
            return {'label': clean(n.text()), 'dialog': n.attrs.get('data-dialog-open'), 'main': n.has('btn-primary')}
        href, ext = self.link(n.attrs['href'])
        lab = clean(n.text()).replace(EXT_NOTE, '')
        return {'label': re.sub(r'\s*[↗→]\s*$', '', lab).strip(), 'href': href, 'ext': ext, 'main': n.has('btn-primary')}

    def data_links(self, links):
        out = []
        for l in links or []:
            href, ext = self.link(l.get('url') or l.get('path'))
            out.append({'label': re.sub(r'\s*[↗→]\s*$', '', l['label']), 'href': href, 'ext': ext, 'main': bool(l.get('primary'))})
        return out

    # ---------- 資料 ----------
    def _articles(self):
        out = []
        for a in self._json('articles'):
            if a.get('draft'):
                continue
            local = not a.get('externalUrl')
            href = f"@p/articles/{a['slug']}.html" if local else a['externalUrl']
            d = date.fromisoformat(a['date'])
            out.append({**a, 'd': d, 'local': local, 'href': href, 'ext': not local,
                        'length': f"約 {a['readingTime']} 分鐘" if a.get('readingTime') else a.get('externalSite', '')})
        out.sort(key=lambda a: a['date'], reverse=True)
        return out

    def _events(self):
        out = []
        for e in self._json('events'):
            d = date.fromisoformat(e['date'])
            end = date.fromisoformat(e['endDate']) if e.get('endDate') else None
            day = f'{d.year} 年 {d.month} 月 {d.day} 日（{WEEK[d.weekday()]}）'
            if end:
                day += f'至 {end.month} 月 {end.day} 日（{WEEK[end.weekday()]}）'
            clock = e.get('timeNote') or (e['startTime'] + (f"–{e['endTime']}" if e.get('endTime') else '') if e.get('startTime') else '')
            out.append({**e, 'd': d, 'end': end, 'day': day, 'clock': clock, 'wd': WEEK[d.weekday()],
                        'links': self.data_links(e.get('links')), 'id': 'event-' + e['slug'],
                        'page': f"@s/events/{e['slug']}.html", 'url': f"https://me.asdtw.org/events/{e['slug']}"})
        out.sort(key=lambda e: (e['date'], e.get('startTime') or ''))
        return out

    def _advocacy(self):
        out = []
        for a in self._json('advocacy'):
            ms = []
            for m in a['milestones']:
                when, sep, what = m.partition('：')
                ms.append({'when': when if sep else '', 'what': what if sep else m})
            out.append({**a, 'id': a['slug'], 'milestones': ms, 'links': self.data_links(a.get('links')),
                        'upd': a['updated'].replace('-', '/')})
        return out

    def _timeline(self):
        out = []
        for t in self._json('timeline'):
            href, ext = self.link(t['url']) if t.get('url') else (None, False)
            out.append({**t, 'd': date.fromisoformat(t['date']), 'href': href, 'ext': ext})
        # 與站上相同：新到舊，同一天維持資料的相反順序
        return [t for _, t in sorted(enumerate(out), key=lambda x: (x[1]['date'], x[0]), reverse=True)]

    def _projects(self):
        return [{**p, 'links': self.data_links(p.get('links')), 'badges': [x for x in (p.get('highlight'), *p['badges']) if x]}
                for p in self._json('projects')]

    # ---------- 站台頁 ----------
    def _blocks(self, nodes):
        out = []
        for n in nodes:
            if not isinstance(n, Node) or n.tag in ('script', 'noscript', 'nav'):
                continue
            if n.match('.section-sub,p'):
                out.append({'t': 'p', 'html': self.rich_inner(n)})
            elif n.match('.link-list,.contact-list'):
                out.append({'t': 'rows', 'items': [self._row(li) for li in n.children('li')]})
            elif n.has('callout'):
                t = n.one('.callout-title')
                h2 = t is not None and t.tag == 'h2'
                rest = [k for k in n.kids if k is not t]
                out.append({'t': 'note', 'title': clean(t.text()) if t else '', 'h2': h2, 'blocks': self._blocks(rest)})
            elif n.match('.card-actions,.hero-actions'):
                out.append({'t': 'actions', 'items': [self.action(a) for a in n.all('a,button')]})
            elif n.has('join-steps'):
                out.append({'t': 'steps', 'items': [self._step(li) for li in n.children('li')]})
            elif n.match('ul.chips'):
                out.append({'t': 'names', 'items': [clean(c.text()) for c in n.children('li')]})
            elif n.has('panel-card'):
                out.append(self._card(n))
            elif n.has('bio-box'):
                b = n.one('.bio-text')
                out.append({'t': 'bio', 'title': clean(n.one('h3').text()), 'id': b.attrs['id'], 'text': clean(b.text())})
            elif n.has('about'):
                im = n.one('img')
                out.append({'t': 'portrait', 'src': self.link(im.attrs['src'])[0], 'alt': im.attrs['alt'],
                            'blocks': self._blocks(n.one('.prose').kids)})
            elif n.match('.grid,.grid--2,.stack,.prose,div.wrap'):
                kids = self._blocks(n.kids)
                if kids and all(k['t'] == 'card' for k in kids):
                    out.append({'t': 'cards', 'items': kids})
                else:
                    out += kids
            elif n.match('ul,ol'):
                out.append({'t': n.tag, 'items': [self.rich_inner(li) for li in n.children('li')]})
        return out

    def _row(self, li):
        a = li.one('a')
        box = a or li.one('.cert')
        sp = [s for s in box.children('span') if not s.has('sr-only') and not s.has('contact-arrow')]
        lab, val = clean(sp[0].text()), clean(sp[1].text()) if len(sp) > 1 else ''
        val = clean(val.replace(EXT_NOTE, '').replace('↗', ''))
        r = {'label': lab, 'value': val}
        if a:
            r['href'], r['ext'] = self.link(a.attrs['href'])
        return r

    def _card(self, n):
        h = n.one('h3')
        ps = [k for k in n.children('p')]
        acts = n.one('.card-actions')
        return {'t': 'card', 'title': clean(h.text()), 'body': [self.rich_inner(p) for p in ps],
                'actions': [self.action(a) for a in acts.all('a,button')] if acts else []}

    def _step(self, li):
        svg = li.one('svg')
        return {'title': clean(li.one('h3').text()), 'body': [self.rich_inner(p) for p in li.children('p')],
                'svg': svg.html().replace('viewbox=', 'viewBox=')}

    def _page(self, name):
        m = self._main(name + '.html')
        title, desc = self._head(name + '.html')
        head = m.one('.page-head')
        p = {'name': name, 'title': title, 'desc': desc, 'h1': clean(head.one('h1').text()), 'sub': '', 'intro': [], 'sections': []}
        for k in head.children():
            if k.match('.page-title,nav,.chips,.events-toolbar,.me,.filter-bar,.tag-drawer'):
                continue
            if k.has('section-sub') and not p['sub']:
                p['sub'] = self.rich_inner(k)
            else:
                p['intro'] += self._blocks([k])
        wrap = m.one('.wrap')
        for k in wrap.children():
            if k is head:
                continue
            if k.has('prose'):  # 以 h2 切段
                cur = {'id': '', 'title': '', 'sub': '', 'nodes': []}
                secs = [cur]
                for c in k.children():
                    if c.tag == 'h2':
                        cur = {'id': f's{len(secs)}', 'title': clean(c.text()), 'sub': '', 'nodes': []}
                        secs.append(cur)
                    else:
                        cur['nodes'].append(c)
                for s in secs:
                    s['blocks'] = self._blocks(s.pop('nodes'))
                    if s['title'] or s['blocks']:
                        p['sections'].append(s)
            elif k.tag == 'section':
                p['sections'].append(self._section(k))
        p['dialogs'] = [self._dialog(d) for d in m.all('dialog')]
        return p

    def _section(self, k):
        h = k.one('h2')
        kids = [c for c in k.children() if c is not h]
        acts = []
        if kids and kids[0].has('section-head'):
            sh = kids.pop(0)
            acts = [self.action(a) for a in sh.children('a,button')]
            subs = sh.all('.section-sub')
        else:
            subs = [kids.pop(0)] if kids and kids[0].has('section-sub') else []
        return {'id': h.attrs.get('id', '').replace('-title', ''), 'title': clean(h.text()),
                'sub': self.rich_inner(subs[0]) if subs else '', 'acts': acts, 'blocks': self._blocks(kids)}

    def _dialog(self, d):
        blocks = []
        for k in d.one('form').children():
            if k.tag == 'button' or k.tag == 'h2':
                continue
            if k.has('bank-box'):
                blocks.append({'t': 'bank', 'items': [(clean(x.one('dt').text()), clean(x.one('dd').text())) for x in k.all('div')]})
            else:
                blocks += self._blocks([k])
        return {'id': d.attrs['id'], 'title': clean(d.one('h2').text()), 'blocks': blocks}

    def _page_index(self):
        m = self._main('index.html')
        title, desc = self._head('index.html')
        hero = m.one('.hero')
        p = {'name': 'index', 'title': title, 'desc': desc, 'h1': clean(hero.one('h1').text()),
             'hello': clean(hero.one('.hello').text()), 'role': clean(hero.one('.tagline').text()),
             'intro': clean(hero.one('.intro').text()), 'actions': [self.action(a) for a in hero.one('.hero-actions').all('a')],
             'issues_title': clean(m.one('#issues-title').text()),
             'issues': [[clean(x) for x in li.text('\n').split('\n')] for li in m.one('.placards').children('li')],
             'alt': hero.one('img').attrs['alt'], 'dialogs': []}
        lat = m.one('.latest')
        p['latest'] = {'title': clean(lat.one('h2').text()), 'sub': clean(lat.one('.section-sub').text()),
                       'more': self.action(lat.one('.section-head').one('a'))}
        tr = m.one('.tree')
        p['tree'] = {'title': clean(tr.one('h2').text()), 'sub': clean(tr.one('.section-sub').text()),
                     'root': clean(tr.one('.st-root').text()), 'branches': []}
        for b in tr.all('.st-branch'):
            br = {'id': b.one('h3').attrs['id'], 'title': clean(b.one('h3').text()),
                  'actions': [self.action(a) for a in b.one('.st-foot').all('a')], 'issues': []}
            for li in b.all('.st-issue'):
                leaves = []
                for lf in li.all('.st-leaf'):
                    roles = [{'t': clean(r.text()), 'hot': r.has('hot')} for r in lf.all('.st-role')]
                    desc_ = lf.one('.st-desc')
                    note = self.rich_inner(desc_) if desc_ else ''
                    for x in lf.all('.st-role,.st-desc'):
                        x.remove()
                    leaves.append({'html': self.rich_inner(lf), 'roles': roles, 'note': note})
                br['issues'].append({'title': clean(li.one('.st-label').text()), 'leaves': leaves})
            p['tree']['branches'].append(br)
        p['contact'] = self._section(m.one('.contact'))
        return p

    def _page_articles(self):
        p = self._page('articles')
        p['sections'] = []
        box = self._main('articles.html').one('[data-tag-index]')
        p['tags'] = [re.match(r'(.*?)\s*(\d+)$', clean(t.text())).groups() for t in box.all('a')]
        return p

    def _page_events(self):
        m = self._main('events.html')
        p = self._page('events')
        p['tz'] = clean(m.one('.events-toolbar').one('span,p').text())
        mt = m.one('.meetup-card')
        p['meet'] = {'title': clean(mt.one('h2').text()), 'blocks': self._blocks([k for k in mt.kids if not (isinstance(k, Node) and k.tag == 'h2')])}
        p['list_title'] = clean(m.one('#events-list-title').text())
        p['sections'] = []
        return p

    def _page_timeline(self):
        m = self._main('timeline.html')
        p = self._page('timeline')
        s = next(s for s in m.all('section') if s.one('#cert-title'))
        p['certs'] = self._section(s)
        p['sections'] = []
        return p

    def _page_projects(self):
        return {**self._page('projects'), 'sections': [], 'more': self._more('projects')}

    def _page_advocacy(self):
        return {**self._page('advocacy'), 'sections': [], 'more': self._more('advocacy')}

    def _more(self, name):
        """清單最下面的導引：標題、一句說明、按鈕。"""
        b = self._main(name + '.html').one('.cta-band')
        return {'title': clean(b.one('h2').text()), 'sub': self.rich_inner(b.one('.section-sub')),
                'blocks': [{'t': 'actions', 'items': [self.action(a) for a in b.one('.card-actions').all('a,button')]}]}

    # ---------- 文章 ----------
    def _post(self, a):
        rel = f"articles/{a['slug']}.html"
        m = self._main(rel)
        title, desc = self._head(rel)
        art = m.one('article')
        prose = art.one('.prose')
        base = 'articles/'
        toc = []
        for i, h in enumerate(prose.all('h2,h3')):
            h.attrs['id'] = h.attrs.get('id') or f'h{i + 1}'
            toc.append({'id': h.attrs['id'], 'text': clean(h.text()), 'lv': int(h.tag[1])})
        for f in prose.all('figure'):
            fr = f.one('iframe')
            if fr:
                src = fr.attrs['src']
                vid = re.search(r'embed/([\w-]+)', src)
                t = fr.attrs.get('title', '影片')
                url = f'https://www.youtube.com/watch?v={vid[1]}' if vid else src
                cap = f.one('figcaption')
                f.kids = parse(f'<a href="{url}" target="_blank" rel="noopener"><span class="play" aria-hidden="true"></span>'
                               f'<span>播放影片：{t}</span></a>').kids
                for k in f.kids:
                    k.parent = f
                if cap:
                    f.kids.append(cap)
                f.set_class('video')
        for box in [n for n in prose.all('div,nav,section,aside') if n.one('.callout-title') and clean(n.one('.callout-title').text()) == '本文目錄']:
            box.remove()               # 內文自己附的目錄：每一版都會自動產生「本文段落」，內容相同，不重複放
        for t in prose.all('table'):   # 窄螢幕放不下的表格在自己的框裡左右捲，不撐破頁面
            w = Node('div', {'class': 'scroll'}, t.parent)
            t.parent.kids[t.parent.kids.index(t)] = w
            w.kids, t.parent = [t], w
        for n in prose.all('p,li'):    # 整段只有一個連結：不是句子裡的連結，點擊範圍要夠大
            real = [k for k in n.kids if not isinstance(k, str) or k.strip()]
            if len(real) == 1 and isinstance(real[0], Node) and real[0].tag == 'a':
                n.set_class('solo')
        src = art.one('.article-sources')
        body = self.rich_inner(prose, base, keep=('callout', 'callout-title', 'pullquote', 'video', 'play', 'scroll', 'solo'))
        cover = art.one('.article-cover')
        if cover and cover not in prose.all('figure'):
            body = f'<figure>{self.rich_inner(cover, base)}</figure>\n{body}'
        lead = art.one('.article-summary')
        return {'slug': a['slug'], 'a': a, 'title': title, 'desc': desc, 'h1': clean(art.one('h1').text()),
                'summary': clean(lead.text()) if lead else a['summary'], 'toc': toc, 'body': body,
                'sources': self.rich_inner(src, base) if src else ''}
