#!/usr/bin/env python3
"""靜態規則（比照正式站 authoring/check.py 的無障礙一節再加嚴）與內容完整性。

用法：python3 lab/redesign/test/static.py
內容完整性：把正式站每一頁 <main> 裡的文字逐段拿出來，確認三個版本的同一頁都找得到。
"""
import re
import sys
from collections import Counter
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

LAB = Path(__file__).resolve().parent.parent
ROOT = LAB.parent.parent
VERS = ['gazette']
VOID = {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'source', 'track', 'wbr'}
errs = []


class Doc(HTMLParser):
    """收集標籤、id、可見文字，並檢查巢狀。"""
    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.tags, self.ids, self.stack, self.bad, self.links = [], [], [], [], []
        self.main, self.leaf, self.cur = [], [], None
        self.feed(text)

    def handle_starttag(self, t, attrs):
        d = {k: v if v is not None else '' for k, v in attrs}
        self.tags.append((t, d))
        if 'id' in d:
            self.ids.append(d['id'])
        if t not in VOID:
            self.stack.append(t)
        if t == 'a':
            self.links.append([d, ''])

    def handle_endtag(self, t):
        if t in VOID:
            return
        if not self.stack or self.stack[-1] != t:
            self.bad.append(t)
            if t in self.stack:
                while self.stack and self.stack.pop() != t:
                    pass
        else:
            self.stack.pop()

    def handle_data(self, s):
        if 'a' in self.stack and self.links:
            self.links[-1][1] += s


def check(rel):
    f = LAB / rel
    text = f.read_text('utf-8')
    d = Doc(text)
    e = lambda m: errs.append(f'{rel}：{m}')
    if not re.search(r'<html lang="zh-Hant-TW"', text):
        e('缺 lang')
    if re.search(r'<[a-z][^>]*\slang="zh-Hant-TW"', text[text.index('<body'):]):
        e('內文重複標示與網頁相同的 lang')
    if d.bad or d.stack:
        e(f'標籤巢狀有誤：{d.bad[:4]} 未關閉 {d.stack[:4]}')
    if m := [k for k, n in Counter(d.ids).items() if n > 1]:
        e(f'id 重複：{m[:5]}')
    if 'class="skip" href="#main"' not in text or not re.search(r'<main id="main"', text):
        e('缺跳到主要內容')
    if 'noindex' not in text:
        e('試驗頁要 noindex')
    if re.search(r'\sstyle="|<style', text):
        e('有行內樣式')
    hs = [int(t[1]) for t, _ in d.tags if re.fullmatch('h[1-6]', t)]
    if hs.count(1) != 1:
        e(f'h1 有 {hs.count(1)} 個')
    for p, n in zip(hs, hs[1:]):
        if n > p + 1:
            e(f'標題跳級 h{p}→h{n}')
    navs = [a.get('aria-label') or a.get('aria-labelledby') for t, a in d.tags if t == 'nav']
    if None in navs or len(set(navs)) != len(navs):
        e(f'nav 名稱缺漏或重複：{navs}')
    if re.search(r'<nav\b[^>]*>\s*</nav>', text):
        e('空的 nav')
    labels = {a.get('for') for t, a in d.tags if t == 'label'}
    for t, a in d.tags:
        if t == 'img':
            if 'alt' not in a:
                e(f'img 缺 alt：{a.get("src")}')
            elif not a['alt'] and a.get('aria-hidden') != 'true':
                e(f'裝飾圖缺 aria-hidden：{a.get("src")}')
            if not (a.get('width') and a.get('height')):
                e(f'img 缺寬高：{a.get("src")}')
        if t == 'th' and 'scope' not in a:
            e('th 缺 scope')
        if t == 'table' and '<caption' not in text:
            e('table 缺 caption')
        if t in ('input', 'select', 'textarea') and not (a.get('id') in labels or a.get('aria-label') or a.get('aria-labelledby') or a.get('type') in ('radio', 'checkbox', 'hidden')):
            e(f'欄位缺 label：{a}')
        for k in ('aria-labelledby', 'aria-describedby', 'aria-controls', 'popovertarget'):
            for i in a.get(k, '').split():
                if i not in d.ids:
                    e(f'{k} 指向不存在的 id：{i}')
        for k in ('href', 'src'):
            u = a.get(k)
            if not u or re.match(r'(https?:|mailto:|tel:|data:)', u):
                if t in ('script', 'link', 'img', 'iframe', 'source') and u and u.startswith('http'):
                    e(f'連外資源：{u}')
                continue
            q = urlsplit(u)
            p = (f.parent / unquote(q.path)).resolve() if q.path else f
            if p.is_dir():
                p = p / 'index.html'
            if not p.exists():
                e(f'連結不存在：{u}')
            elif q.fragment and p.suffix == '.html' and f'id="{unquote(q.fragment)}"' not in p.read_text('utf-8'):
                e(f'錨點不存在：{u}')
    names = {}
    for a, s in d.links:
        s = re.sub(r'\s+', ' ', s).strip()
        if not s and not a.get('aria-label') and 'img' not in text:
            e(f'連結沒有文字：{a.get("href")}')
        if a.get('target') == '_blank' and not re.search('另開新視窗|opens in a new tab', s):
            e(f'另開新視窗沒有說明：{s}')
        names.setdefault(s, set()).add(a.get('href'))
    return {k: v for k, v in names.items() if len(v) > 1 and k}


# ---------- 內容完整性 ----------
BLOCK = {'p', 'li', 'h1', 'h2', 'h3', 'h4', 'td', 'th', 'dt', 'dd', 'figcaption', 'caption', 'summary', 'blockquote', 'div', 'section', 'article', 'header', 'ul', 'ol', 'dl', 'table', 'tr', 'button', 'a', 'label', 'option', 'pre'}
SKIP = {'script', 'style', 'svg', 'template', 'noscript'}


class Text(HTMLParser):
    """<main>（與彈出視窗）裡的文字，一個文字節點一段：版面重排、欄位換位置都不算遺漏。"""
    def __init__(self, text, only_main=True):
        super().__init__(convert_charrefs=True)
        self.out, self.buf, self.depth, self.skip, self.on = [], '', 0, 0, not only_main
        self.feed(text)
        self.cut()

    def cut(self):
        s = re.sub(r'\s+', '', self.buf)
        if s:
            self.out.append(s)
        self.buf = ''

    def handle_starttag(self, t, attrs):
        d = dict(attrs)
        if t == 'main' or t == 'dialog':
            self.on = True
        if t in SKIP or (self.skip and t not in VOID):
            self.skip += 1
        if t in BLOCK:
            self.cut()

    def handle_endtag(self, t):
        if self.skip and t not in VOID:
            self.skip -= 1
        if t in BLOCK:
            self.cut()
        if t in ('main', 'dialog'):
            self.cut()
            self.on = False

    def handle_data(self, s):
        if self.on and not self.skip:
            self.cut()
            self.buf = s


def norm(s):
    return re.sub(r'[\s（）()·・｜|／/：:，,。\-–—「」『』↗]|另開新視窗', '', unescape(s))


def complete():
    miss, total = {}, 0
    names = ['index', 'articles', 'advocacy', 'events', 'timeline', 'projects', 'about', 'now', 'uses', 'press', 'sponsor', 'join', '404']
    names += ['articles/' + p.stem for p in sorted((LAB / 'gazette/articles').glob('*.html'))]
    for n in names:
        src = Text((ROOT / (n + '.html')).read_text('utf-8')).out
        for v in VERS:
            new = norm(''.join(Text((LAB / v / (n + '.html')).read_text('utf-8'), only_main=False).out))
            for s in src:
                k = norm(s)
                if len(k) < 2:
                    continue
                total += 1
                if k not in new and not all(norm(x) in new for x in re.split('[·｜]', s)):
                    miss.setdefault((n, s[:90]), []).append(v)
    return miss, total


if __name__ == '__main__':
    rels = [str(p.relative_to(LAB)) for v in VERS for p in sorted((LAB / v).rglob('*.html'))]
    dup = {}
    for r in rels:
        for k, v in check(r).items():
            dup.setdefault((r.split('/')[0], k), v)
    print(f'靜態規則：{len(rels)} 頁，錯誤 {len(errs)} 項')
    for x in errs[:60]:
        print('-', x)
    print(f'同名但連到不同地方的連結 {len(dup)} 組（請人工判斷上下文是否足夠）')
    for (v, k), h in list(dup.items())[:40]:
        print(f'  {v}｜{k}｜{len(h)} 個目標')
    miss, total = complete()
    print(f'內容完整性：比對 {total} 段，找不到 {len(miss)} 段')
    for (n, s), v in miss.items():
        print(f'- {n}｜{s}｜{"、".join(v)}')
    sys.exit(bool(errs))
