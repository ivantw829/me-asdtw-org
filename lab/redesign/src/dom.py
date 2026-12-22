"""極小的 HTML 解析與輸出工具（只用標準函式庫），用來從站上既有頁面取出內容。"""
from html.parser import HTMLParser
from html import escape

VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}


class Node:
    __slots__ = ('tag', 'attrs', 'kids', 'parent')

    def __init__(self, tag, attrs=None, parent=None):
        self.tag, self.attrs, self.kids, self.parent = tag, dict(attrs or {}), [], parent

    # ---- 查詢 ----
    @property
    def cls(self):
        return (self.attrs.get('class') or '').split()

    def has(self, name):
        return name in self.cls

    def walk(self):
        for k in self.kids:
            if isinstance(k, Node):
                yield k
                yield from k.walk()

    def match(self, sel):
        """sel：'tag'、'.class'、'tag.class'、'#id'、'[attr]'，逗號代表或。"""
        for s in sel.split(','):
            s = s.strip()
            if s.startswith('['):
                if s[1:-1] in self.attrs:
                    return True
                continue
            if s.startswith('#'):
                if self.attrs.get('id') == s[1:]:
                    return True
                continue
            tag, _, cl = s.partition('.')
            if (not tag or tag == self.tag) and all(c in self.cls for c in cl.split('.') if c):
                return True
        return False

    def all(self, sel):
        return [n for n in self.walk() if n.match(sel)]

    def one(self, sel):
        for n in self.walk():
            if n.match(sel):
                return n
        return None

    def children(self, sel=None):
        return [k for k in self.kids if isinstance(k, Node) and (sel is None or k.match(sel))]

    # ---- 輸出 ----
    def text(self, sep=''):
        out = []
        for k in self.kids:
            if isinstance(k, str):
                out.append(k)
            elif k.tag == 'br':
                out.append(sep)
            elif k.tag not in ('script', 'style', 'svg'):
                out.append(k.text(sep))
        return ''.join(out)

    def inner(self):
        return ''.join(escape(k, quote=False) if isinstance(k, str) else k.html() for k in self.kids)

    def html(self):
        a = ''.join(f' {k}' if v is None else f' {k}="{escape(v)}"' for k, v in self.attrs.items())
        if self.tag in VOID:
            return f'<{self.tag}{a}>'
        return f'<{self.tag}{a}>{self.inner()}</{self.tag}>'

    # ---- 修改 ----
    def remove(self):
        self.parent.kids.remove(self)

    def set_class(self, *names):
        if names:
            self.attrs['class'] = ' '.join(names)
        else:
            self.attrs.pop('class', None)


class _P(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node('#root')
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        n = Node(tag, attrs, self.cur)
        self.cur.kids.append(n)
        if tag not in VOID:
            self.cur = n

    def handle_startendtag(self, tag, attrs):
        # SVG 的自閉合標籤：當成沒有子節點的元素
        self.cur.kids.append(Node(tag, attrs, self.cur))

    def handle_endtag(self, tag):
        n = self.cur
        while n is not self.root and n.tag != tag:
            n = n.parent
        if n is not self.root:
            self.cur = n.parent

    def handle_data(self, data):
        self.cur.kids.append(data)


def parse(html):
    p = _P()
    p.feed(html)
    p.close()
    return p.root
