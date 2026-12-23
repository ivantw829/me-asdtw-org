#!/usr/bin/env python3
"""依全站實際用字，向 emfont（https://font.emtech.cc）產生源流明體與思源黑體的子集字型，並寫出 assets/fonts/fonts.css。只用標準函式庫。

為什麼：Google Fonts 的中文字型是切片下載，首頁首次造訪就要約 2.8 MB；全站其實只用到約 1,700 個字，
        請 emfont 只切這些字，整站只下載一次；思源黑體只有把內文改成黑體的讀者才會下載。
        切好的 woff2 下載進 assets/fonts/（檔名帶內容雜湊），由本站自己提供：與頁面同一個來源，
        不必另外連線、沒有跨來源（CORS）問題，也不受 emfont 的 CDN 狀況影響
        （2026-12-17 它曾把錯誤頁快取在帶本站 Origin 的請求上，整站退回系統字型）。emfont 只在建置時用到。

怎麼算用字：
  掃根目錄、en/、articles/、en/articles/、events/ 的 HTML（日文頁 ja/ 維持 Google Fonts，不在此列），
  依 assets/css/style.css 裡宣告 font-family／font-weight 的規則，推導每段文字會用到哪個字重（寧可多算）。
  內文（--text）可以由讀者改成黑體，所以明體與黑體都收。
  數字用的 zevhei-digits.woff2 是固定的檔案（只有數字與日期符號），由 style.css 直接宣告，不歸這支程式管。
  JS 才會顯示的字（data/i18n.json、site.js 裡的中文字串）與 CSS content 的字，每個字重都收。

三層子集（避免每次發文都讓訪客重新下載全部字型，也不讓只看站台頁的人下載文章才有的字）：
  base     凍結的用字：站台頁、單場行程頁與介面字串。網址不變，瀏覽器可以一直沿用快取。
  article  凍結當時只出現在 articles/*.html 的字；@font-face 帶 unicode-range，用不到的頁面不會下載。
  extra    凍結之後才出現的新字（不分頁面），很小，同樣帶 unicode-range。
  base 與 article 只有 --rebase 時才重新分配。
  extra 太大時（EXTRA_WARN 字以上）會提示執行 --rebase 重新凍結。

輸出：
  authoring/fonts.json       每個字重的 base／article／extra 用字、emfont 來源網址與本站檔名（manifest，唯一來源）
  assets/fonts/*.woff2       字型檔（<字重>-<base|article|extra>-<內容雜湊>.woff2；不再被引用的舊檔會自動刪除）
  assets/fonts/fonts.css     @font-face（由 manifest 產生，勿手改）

用法：
  python3 authoring/build-fonts.py            用字有新增才連網補 extra；沒有變動就不連網、不寫檔（pre-commit 會自動執行）
  python3 authoring/build-fonts.py --check    離線檢查：目前用字都在 manifest 裡、字型檔都在且內容相符、fonts.css 與 manifest 一致（check.py 會呼叫）
  python3 authoring/build-fonts.py --rebase   以目前用字重新凍結 base 與 article（會讓所有訪客重新下載一次字型，不要常做）
  python3 authoring/build-fonts.py --stats    只印出各字重的用字數
stdout 只印「被修改或刪除的檔案路徑」（每行一個，給 pre-commit 用來 git add），說明印在 stderr。
"""
import hashlib
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser

from siteurl import article_pages, locale_article_pages

ROOT = pathlib.Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "authoring" / "fonts.json"
FONT_DIR = ROOT / "assets" / "fonts"
CSS_OUT = FONT_DIR / "fonts.css"
STYLE = ROOT / "assets" / "css" / "style.css"
API = "https://font.emtech.cc/g/"
UA = "me.asdtw.org build-fonts"
EXTRA_WARN = 150

# (代號, emfont 字型 ID, 字重, CSS family 名稱)
FACES = [
    ("ming-500", "GenRyuMinTW", 500, "GenRyuMin TW"),
    ("ming-700", "GenRyuMinTW", 700, "GenRyuMin TW"),
    ("ming-900", "GenRyuMinTW", 900, "GenRyuMin TW"),
    ("sans-400", "NotoSansTC", 400, "Noto Sans TC"),
    ("sans-700", "NotoSansTC", 700, "Noto Sans TC"),
]
FACE_IDS = [f[0] for f in FACES]
FIXED = {"zevhei-digits.woff2"}

# 每個字重都收：半形可列印字元與常用全形標點（JS 產生的數字、日期、括號等不必逐一追蹤）
ALWAYS = "".join(chr(c) for c in range(0x20, 0x7F)) + " ，。、；：？！…—–·「」『』（）《》〈〉【】／～％＋×→←↗✕"

SITE_GLOBS = ("*.html", "en/*.html", "events/*.html")
TIERS = ("base", "article", "extra")  # 也是 @font-face 的輸出順序
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
SKIP_TEXT = {"script", "style", "head", "template"}
UA_BOLD = {"h1", "h2", "h3", "h4", "h5", "h6", "strong", "b", "th"}
PSEUDO_ELEMENT = re.compile(r"::?(before|after|marker|placeholder|backdrop|selection|first-letter|first-line)\b")


# ---------- style.css → 會影響字型的規則 ----------
def _weight(tok: str):
    tok = tok.strip().lower()
    if tok in ("bold", "bolder"):
        return 700
    if tok == "normal":
        return 400
    if tok == "var(--wt)":  # 內文字重：明體 500、黑體 400，由 face_of 各自取最接近的
        return 500
    return int(tok) if re.fullmatch(r"[1-9]00|950", tok) else None


def _family(value: str):
    for name in ("text", "sans"):
        if f"--{name}" in value:
            return name
    if "--ming" in value or "--num" in value:  # --num 缺的字會退回明體
        return "ming"
    if re.search(r"\binherit\b", value):
        return None
    return "other"  # 等寬字等，不使用網頁字型


def _compound(text: str):
    """單一複合選擇器 → (tag 或 None, {classes}, id 或 None)。屬性與虛擬類別一律忽略（等於放寬比對）。"""
    text = re.sub(r"\[[^\]]*\]", "", text)
    text = re.sub(r":[\w-]+(\([^()]*(\([^()]*\)[^()]*)*\))?", "", text)
    tag = re.match(r"[a-zA-Z][\w-]*", text)
    ident = re.search(r"#([\w-]+)", text)
    return (tag.group(0).lower() if tag else None, set(re.findall(r"\.([\w-]+)", text)), ident.group(1) if ident else None)


def _selector(sel: str):
    """選擇器 → 複合選擇器清單（由外到內）。子代、相鄰等組合符號都當成「後代」處理（放寬）。"""
    sel = re.sub(r"\s*[>+~]\s*", " ", sel.strip())
    parts = [p for p in sel.split() if p]
    return [_compound(p) for p in parts]


def _split(sels: str) -> list:
    """選擇器清單 → 個別選擇器：只在最外層的逗號切開，並把 :is(a, b) 展開成兩條。"""
    out, depth, cur = [], 0, ""
    for ch in sels:
        depth += (ch == "(") - (ch == ")")
        if ch == "," and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    done = []
    while out:
        sel = out.pop(0)
        m = re.search(r":is\(([^()]*(?:\([^()]*\)[^()]*)*)\)", sel)
        if m:
            out += [sel[:m.start()] + x.strip() + sel[m.end():] for x in _split(m[1])]
        else:
            done.append(sel)
    return done


def font_rules():
    """回傳 (rules, content_chars)。rules：[(selector, family 或 None, weight 或 None)]。"""
    css = re.sub(r"/\*.*?\*/", "", STYLE.read_text(encoding="utf-8"), flags=re.S)
    rules, content = [], set()
    for sels, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css):
        fam = wt = None
        for decl in body.split(";"):
            if ":" not in decl:
                continue
            prop, value = (x.strip() for x in decl.split(":", 1))
            prop = prop.lower()
            if prop == "font-family":
                fam = _family(value)
            elif prop == "font-weight":
                wt = _weight(value) or wt
            elif prop == "font":
                if re.fullmatch(r"inherit", value.strip()):
                    continue
                fam = _family(value)
                first = value.split()[0] if value.split() else ""
                wt = _weight(first) or 400
            elif prop == "content":
                for s in re.findall(r'"([^"]*)"|\'([^\']*)\'', value):
                    content |= set("".join(s))
        if fam is None and wt is None:
            continue
        for sel in _split(sels):
            sel = sel.strip()
            if not sel or sel.startswith("@") or PSEUDO_ELEMENT.search(sel) or ":lang(ja)" in sel:
                continue  # 虛擬元素的字來自 content，已另外收進每個字重
            parsed = _selector(sel)
            if parsed:
                rules.append((parsed, fam, wt))
    return rules, content


def _match_compound(comp, el) -> bool:
    tag, classes, ident = comp
    return (tag is None or tag == el["tag"]) and classes <= el["classes"] and (ident is None or ident == el["id"])


def _match(selector, stack) -> bool:
    """stack 最後一個元素是否符合 selector（其餘複合選擇器依序比對祖先）。"""
    if not _match_compound(selector[-1], stack[-1]):
        return False
    i = len(stack) - 2
    for comp in reversed(selector[:-1]):
        while i >= 0 and not _match_compound(comp, stack[i]):
            i -= 1
        if i < 0:
            return False
        i -= 1
    return True


def faces_of(family: str, weight: int) -> list:
    out = []
    if family in ("ming", "text"):
        out.append("ming-500" if weight < 600 else ("ming-700" if weight < 800 else "ming-900"))
    if family in ("sans", "text"):
        out.append("sans-400" if weight < 600 else "sans-700")
    return out


# ---------- HTML → 各字重用字 ----------
class Collector(HTMLParser):
    def __init__(self, rules, need):
        super().__init__(convert_charrefs=True)
        self.rules, self.need = rules, need
        self.stack = []

    def _add(self, text, families, weights):
        chars = {c for c in text if not c.isspace()}
        if not chars:
            return
        self.need["ming-500"] |= chars  # 內文字重收全部用字，當作保險
        self.need["sans-400"] |= chars
        for fam in families:
            for w in weights:
                for face in faces_of(fam, w):
                    self.need[face] |= chars

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        el = {"tag": tag, "classes": set((a.get("class") or "").split()), "id": a.get("id")}
        parent = self.stack[-1] if self.stack else {"fam": {"text"}, "wt": {500}, "skip": False}
        self.stack.append(el)
        fams, wts = set(), set()
        for selector, fam, wt in self.rules:
            if (fam or wt) and _match(selector, self.stack):
                if fam:
                    fams.add(fam)
                if wt:
                    wts.add(wt)
        el["fam"] = fams or parent["fam"]
        el["wt"] = wts or ({700} if tag in UA_BOLD else parent["wt"])
        el["skip"] = parent["skip"] or tag in SKIP_TEXT
        # 會顯示在畫面上的屬性文字
        if not el["skip"]:
            for key in ("placeholder", "value") if tag in ("input", "textarea", "button") else ():
                if a.get(key):
                    self._add(a[key], el["fam"], el["wt"])
        if tag in VOID:
            self.stack.pop()

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID and self.stack and self.stack[-1]["tag"] == tag:
            self.stack.pop()

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, -1, -1):
            if self.stack[i]["tag"] == tag:
                del self.stack[i:]
                break

    def handle_data(self, data):
        if self.stack and not self.stack[-1]["skip"]:
            self._add(data, self.stack[-1]["fam"], self.stack[-1]["wt"])


def _strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _strings(v)


def dynamic_chars() -> set:
    """JS 才會顯示的字：介面字串（中文與英文）與 site.js 裡寫死的中文字串。"""
    chars = set()
    i18n = json.loads((ROOT / "data" / "i18n.json").read_text(encoding="utf-8"))
    for lang, table in i18n.items():
        if lang != "ja":
            for s in _strings(table):
                chars |= set(s)
    js = (ROOT / "assets" / "js" / "site.js").read_text(encoding="utf-8")
    js = re.sub(r"/\*.*?\*/", "", js, flags=re.S)
    js = re.sub(r"(?m)(^|\s)//.*$", "", js)
    chars |= set(re.findall(r"[　-〿㐀-鿿＀-￯]", js))
    return {c for c in chars if not c.isspace()}


def needed() -> tuple:
    """回傳 (site, article)：每個字重在站台頁（含介面字串）的用字，以及只有文章頁才用到的字。"""
    rules, content = font_rules()

    def collect(pages) -> dict:
        need = {f: set() for f in FACE_IDS}
        for page in pages:
            c = Collector(rules, need)
            c.feed(page.read_text(encoding="utf-8"))
            c.close()
        return need

    site = collect(p for pattern in SITE_GLOBS for p in sorted(ROOT.glob(pattern)))
    article = collect(article_pages() + [p for p in locale_article_pages() if ROOT / "ja" not in p.parents])
    everywhere = set(ALWAYS) | {c for c in content if not c.isspace()} | dynamic_chars()
    for f in FACE_IDS:
        site[f] |= everywhere
        article[f] -= site[f]
    return site, article


# ---------- manifest 與 fonts.css ----------
def load_manifest() -> dict:
    if MANIFEST.exists():
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {"faces": {}}


def norm(chars) -> str:
    return "".join(sorted(set(chars)))


def unicode_range(chars: str) -> str:
    cps = sorted({ord(c) for c in chars})
    out, i = [], 0
    while i < len(cps):
        j = i
        while j + 1 < len(cps) and cps[j + 1] == cps[j] + 1:
            j += 1
        out.append(f"U+{cps[i]:X}" if i == j else f"U+{cps[i]:X}-{cps[j]:X}")
        i = j + 1
    return ", ".join(out)


def render_css(manifest: dict) -> str:
    lines = ["/* 由 authoring/build-fonts.py 產生，請勿手改。字型檔由 emfont（https://font.emtech.cc）依全站用字切出、放在本站；"
             "base 是站台頁的用字，article 是只有文章用到的字，extra 是之後才出現的新字。 */"]
    for face_id, _font, weight, family in FACES:
        entry = manifest["faces"].get(face_id) or {}
        for tier in TIERS:
            t = entry.get(tier) or {}
            if not t.get("file"):
                continue
            rng = f" unicode-range: {unicode_range(t['chars'])};" if tier != "base" else ""
            lines.append(f'@font-face {{ font-family: "{family}"; font-style: normal; font-weight: {weight}; font-display: swap; '
                         f'src: url("{t["file"]}") format("woff2");{rng} }}')
    return "\n".join(lines) + "\n"


def generate(font: str, weight: int, chars: str) -> str:
    body = json.dumps({"words": chars, "weight": weight, "min": True, "format": "woff2"}, ensure_ascii=False).encode("utf-8")
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(API + font, data=body, method="POST",
                                         headers={"Content-Type": "application/json", "User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                data = json.loads(r.read().decode("utf-8"))
            loc = data.get("location") or []
            if data.get("status") == "success" and len(loc) == 1 and loc[0].startswith("https://") and loc[0].endswith(".woff2"):
                return loc[0]
            last = f"非預期的回應：{json.dumps(data, ensure_ascii=False)[:300]}"
        except (urllib.error.URLError, TimeoutError, ValueError) as e:
            last = str(e)
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"emfont 產生 {font} {weight} 失敗：{last}")


def download(url: str) -> bytes:
    """從 emfont 抓回字型。加查詢字串避開 CDN 可能快取的錯誤頁，並確認拿到的真的是 woff2。"""
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(f"{url}?dl={int(time.time())}", headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=120) as r:
                data = r.read()
            if data[:4] == b"wOF2" and int.from_bytes(data[8:12], "big") == len(data):  # 檔頭記載的總長度；只補一個字時檔案不到 1 KB
                return data
            last = f"拿到的不是 woff2（{data[:40]!r}）"
        except (urllib.error.URLError, TimeoutError) as e:
            last = str(e)
        time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"下載 {url} 失敗：{last}")


def save_font(face_id: str, tier: str, data: bytes, changed: list) -> str:
    name = f"{face_id}-{tier}-{hashlib.sha256(data).hexdigest()[:10]}.woff2"
    path = FONT_DIR / name
    if not path.exists() or path.read_bytes() != data:
        FONT_DIR.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        changed.append(path.relative_to(ROOT).as_posix())
    return name


def file_ok(name: str) -> str | None:
    """回傳問題描述；沒問題回傳 None。檔名裡的雜湊必須與內容相符。"""
    path = FONT_DIR / name
    if not path.exists():
        return f"缺少字型檔 assets/fonts/{name}"
    data = path.read_bytes()
    m = re.fullmatch(r"[\w-]+-([0-9a-f]{10})\.woff2", name)
    if data[:4] != b"wOF2" or not m or hashlib.sha256(data).hexdigest()[:10] != m.group(1):
        return f"字型檔 assets/fonts/{name} 損毀或與檔名雜湊不符"
    return None


def referenced(manifest: dict) -> set:
    return {t["file"] for e in manifest["faces"].values() for t in map(e.get, TIERS) if t and t.get("file")}


def write_if_changed(path: pathlib.Path, text: str, changed: list) -> None:
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        changed.append(path.relative_to(ROOT).as_posix())


def have(entry: dict) -> set:
    """這個字重已經切好的字（各層合計）。"""
    return {c for tier in TIERS for c in (entry.get(tier) or {}).get("chars", "")}


def missing(manifest: dict) -> dict:
    site, article = needed()
    out = {}
    for f in FACE_IDS:
        entry = manifest["faces"].get(f) or {}
        lack = (site[f] | article[f]) - have(entry)
        if lack or not (entry.get("base") or {}).get("file"):
            out[f] = lack
    return out


def cmd_check() -> int:
    manifest = load_manifest()
    lack = missing(manifest)
    problems = []
    for f, chars in lack.items():
        sample = "".join(sorted(chars))[:20]
        problems.append(f"{f} 缺 {len(chars)} 個字（{sample}）" if chars else f"{f} 尚未產生")
    for name in sorted(referenced(manifest)):
        bad = file_ok(name)
        if bad:
            problems.append(bad)
    stray = sorted(p.name for p in FONT_DIR.glob("*.woff2") if p.name not in referenced(manifest) | FIXED)
    if stray:
        problems.append("assets/fonts/ 有沒被引用的字型檔：" + "、".join(stray))
    if not CSS_OUT.exists() or CSS_OUT.read_text(encoding="utf-8") != render_css(manifest):
        problems.append("assets/fonts/fonts.css 與 authoring/fonts.json 不一致")
    if problems:
        print("字型子集過期，請執行 python3 authoring/build-fonts.py（需要連線到 font.emtech.cc）：\n  " + "\n  ".join(problems), file=sys.stderr)
        return 1
    return 0


def cmd_build(rebase: bool) -> int:
    manifest, (site, article), changed = load_manifest(), needed(), []
    faces = manifest.setdefault("faces", {})
    try:
        for face_id, font, weight, _family in FACES:
            entry = faces.setdefault(face_id, {})
            if rebase or not (entry.get("base") or {}).get("url"):
                entry.clear()
                for tier, chars in (("base", norm(site[face_id])), ("article", norm(article[face_id]))):
                    if chars:
                        print(f"{face_id}：{tier} 凍結 {len(chars)} 個字，向 emfont 產生中…", file=sys.stderr)
                        entry[tier] = {"chars": chars, "url": generate(font, weight, chars)}
            else:
                lack = (site[face_id] | article[face_id]) - have(entry)
                if lack:
                    chars = norm(set((entry.get("extra") or {}).get("chars", "")) | lack)  # extra 只增不減，檔名才不會來回變動
                    print(f"{face_id}：新增 {len(lack)} 個字（{''.join(sorted(lack))[:30]}），extra 共 {len(chars)} 個字", file=sys.stderr)
                    entry["extra"] = {"chars": chars, "url": generate(font, weight, chars)}
            for tier in TIERS:
                t = entry.get(tier)
                if t and (not t.get("file") or file_ok(t["file"]) or not t["file"].startswith(f"{face_id}-{tier}-")):
                    t["file"] = save_font(face_id, tier, download(t["url"]), changed)
    except RuntimeError as e:
        print(f"✗ {e}\n  字型沒有更新。稍後重跑 python3 authoring/build-fonts.py；"
              "急著發布可用 ALLOW_STALE_FONTS=1（缺的字會以系統字型顯示）。", file=sys.stderr)
        return 1
    keep = referenced(manifest) | FIXED
    for path in sorted(FONT_DIR.glob("*.woff2")):
        if path.name not in keep:
            path.unlink()
            changed.append(path.relative_to(ROOT).as_posix())
    ordered = {"faces": {f: faces[f] for f in FACE_IDS if f in faces}}
    write_if_changed(MANIFEST, json.dumps(ordered, ensure_ascii=False, indent=2) + "\n", changed)
    write_if_changed(CSS_OUT, render_css(ordered), changed)
    for c in changed:
        print(c)
    big = [f for f in FACE_IDS if len((faces.get(f, {}).get("extra") or {}).get("chars", "")) >= EXTRA_WARN]
    if big:
        print(f"提示：{'、'.join(big)} 的 extra 已超過 {EXTRA_WARN} 字，找個時間執行 python3 authoring/build-fonts.py --rebase 重新凍結。", file=sys.stderr)
    print(f"字型子集：{'更新 ' + '、'.join(changed) if changed else '沒有變動'}", file=sys.stderr)
    return 0


def main() -> int:
    args = sys.argv[1:]
    if "--stats" in args:
        (site, article), manifest = needed(), load_manifest()
        for f in FACE_IDS:
            e = manifest["faces"].get(f) or {}
            sizes = "、".join(f"{tier} {len((e.get(tier) or {}).get('chars', ''))}" for tier in TIERS)
            print(f"{f}：站台頁 {len(site[f])} 字、只有文章用到 {len(article[f])} 字；已切 {sizes}")
        return 0
    if "--check" in args:
        return cmd_check()
    return cmd_build("--rebase" in args)


if __name__ == "__main__":
    sys.exit(main())
