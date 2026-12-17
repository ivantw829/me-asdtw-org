#!/usr/bin/env python3
"""依全站實際用字，向 emfont（https://font.emtech.cc）產生思源黑體／宋體的子集字型，並寫出 assets/fonts/fonts.css。只用標準函式庫。

為什麼：Google Fonts 的中文字型是切片下載，首頁首次造訪就要約 2.8 MB；全站其實只用到約 1,700 個字，
        請 emfont 只切這些字，五個字重合計不到 1 MB，而且整站只下載一次。
        字型檔留在 emfont 的 CDN（不進 repo），這裡只記錄網址；emfont 連不上時瀏覽器會退回系統字型。

怎麼算用字：
  掃根目錄、en/、articles/、events/ 的 HTML（日文頁 ja/ 維持 Google Fonts，不在此列），
  依 assets/css/style.css 裡宣告 font-family／font-weight 的規則，推導每段文字會用到哪個字重（寧可多算）。
  JS 才會顯示的字（data/i18n.json、site.js 裡的中文字串）與 CSS content 的字，每個字重都收。

兩層子集（避免每次發文都讓訪客重新下載全部字型）：
  base   凍結的用字。網址不變，瀏覽器可以一直沿用快取。
  extra  凍結之後才出現的新字，很小；@font-face 帶 unicode-range，用不到的頁面不會下載。
  extra 太大時（EXTRA_WARN 字以上）會提示執行 --rebase 重新凍結。

輸出：
  authoring/fonts.json       每個字重的 base／extra 用字與字型網址（manifest，唯一來源）
  assets/fonts/fonts.css     @font-face（由 manifest 產生，勿手改）

用法：
  python3 authoring/build-fonts.py            用字有新增才連網補 extra；沒有變動就不連網、不寫檔（pre-commit 會自動執行）
  python3 authoring/build-fonts.py --check    離線檢查：目前用字都在 manifest 裡、fonts.css 與 manifest 一致（check.py 會呼叫）
  python3 authoring/build-fonts.py --rebase   以目前用字重新凍結 base（會讓所有訪客重新下載一次字型，不要常做）
  python3 authoring/build-fonts.py --verify   以瀏覽器的方式連線確認字型網址可用（帶 Origin、要拿到 woff2；每週排程會跑）
  python3 authoring/build-fonts.py --stats    只印出各字重的用字數
stdout 只印「被修改的檔案路徑」（每行一個，給 pre-commit 用來 git add），說明印在 stderr。
"""
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "authoring" / "fonts.json"
CSS_OUT = ROOT / "assets" / "fonts" / "fonts.css"
STYLE = ROOT / "assets" / "css" / "style.css"
API = "https://font.emtech.cc/g/"
UA = "me.asdtw.org build-fonts"
EXTRA_WARN = 150
# fonts.css 引用字型時加在網址後面的查詢字串（emfont 會忽略它），用來換掉 CDN 的快取鍵。
# 2026-12-17：emfont 的 Cloudflare 把「emfont 崩潰了」錯誤頁，以一年 immutable 快取在帶 Origin: https://me.asdtw.org 的請求上，
# 瀏覽器載字型一定帶 Origin，所以整站退回系統字型；不帶 Origin 的 curl 卻正常。--verify 抓到同樣的事時，把這個值改掉即可繞過。
CACHE_KEY = "r1"

# (代號, emfont 字型 ID, 字重, CSS family 名稱)。family 名稱沿用原本 Google Fonts 的，style.css 不必改。
FACES = [
    ("sans-400", "NotoSansTC", 400, "Noto Sans TC"),
    ("sans-500", "NotoSansTC", 500, "Noto Sans TC"),
    ("sans-700", "NotoSansTC", 700, "Noto Sans TC"),
    ("serif-500", "NotoSerifTC", 500, "Noto Serif TC"),
    ("serif-700", "NotoSerifTC", 700, "Noto Serif TC"),
]
FACE_IDS = [f[0] for f in FACES]

# 每個字重都收：半形可列印字元與常用全形標點（JS 產生的數字、日期、括號等不必逐一追蹤）
ALWAYS = "".join(chr(c) for c in range(0x20, 0x7F)) + " ，。、；：？！…—–·「」『』（）《》〈〉【】／～％＋×→←↗✕"

PAGE_GLOBS = ("*.html", "en/*.html", "articles/*.html", "events/*.html")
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
    return int(tok) if re.fullmatch(r"[1-9]00|950", tok) else None


def _family(value: str):
    if "--font-serif" in value:
        return "serif"
    if "--font-sans" in value:
        return "sans"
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
        for sel in sels.split(","):
            sel = sel.strip()
            if not sel or sel.startswith("@") or PSEUDO_ELEMENT.search(sel):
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


def face_of(family: str, weight: int):
    if family == "sans":
        return "sans-400" if weight <= 450 else ("sans-500" if weight < 600 else "sans-700")
    if family == "serif":
        return "serif-500" if weight < 600 else "serif-700"
    return None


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
        self.need["sans-400"] |= chars  # 內文字重收全部用字，當作保險
        for fam in families:
            for w in weights:
                face = face_of(fam, w)
                if face:
                    self.need[face] |= chars

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        el = {"tag": tag, "classes": set((a.get("class") or "").split()), "id": a.get("id")}
        parent = self.stack[-1] if self.stack else {"fam": {"sans"}, "wt": {400}, "skip": False}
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


def needed() -> dict:
    rules, content = font_rules()
    need = {f: set() for f in FACE_IDS}
    for pattern in PAGE_GLOBS:
        for page in sorted(ROOT.glob(pattern)):
            c = Collector(rules, need)
            c.feed(page.read_text(encoding="utf-8"))
            c.close()
    everywhere = set(ALWAYS) | {c for c in content if not c.isspace()} | dynamic_chars()
    for f in FACE_IDS:
        need[f] |= everywhere
    return need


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


def served_url(url: str) -> str:
    return f"{url}?k={CACHE_KEY}" if CACHE_KEY else url


def site_origin() -> str:
    return "https://" + (ROOT / "CNAME").read_text(encoding="utf-8").strip()


def render_css(manifest: dict) -> str:
    lines = ["/* 由 authoring/build-fonts.py 產生，請勿手改。字型檔由 emfont（https://font.emtech.cc）依全站用字切出；"
             "base 是凍結的用字，extra 是之後才出現的新字。 */"]
    for face_id, _font, weight, family in FACES:
        entry = manifest["faces"].get(face_id) or {}
        for tier in ("base", "extra"):
            t = entry.get(tier) or {}
            if not t.get("url"):
                continue
            rng = f" unicode-range: {unicode_range(t['chars'])};" if tier == "extra" else ""
            lines.append(f'@font-face {{ font-family: "{family}"; font-style: normal; font-weight: {weight}; font-display: swap; '
                         f'src: url("{served_url(t["url"])}") format("woff2");{rng} }}')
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


def write_if_changed(path: pathlib.Path, text: str, changed: list) -> None:
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        changed.append(path.relative_to(ROOT).as_posix())


def missing(need: dict, manifest: dict) -> dict:
    out = {}
    for f in FACE_IDS:
        entry = manifest["faces"].get(f) or {}
        have = set((entry.get("base") or {}).get("chars", "")) | set((entry.get("extra") or {}).get("chars", ""))
        lack = need[f] - have
        if lack or not (entry.get("base") or {}).get("url"):
            out[f] = lack
    return out


def cmd_check() -> int:
    manifest = load_manifest()
    lack = missing(needed(), manifest)
    problems = []
    for f, chars in lack.items():
        sample = "".join(sorted(chars))[:20]
        problems.append(f"{f} 缺 {len(chars)} 個字（{sample}）" if chars else f"{f} 尚未產生")
    if not CSS_OUT.exists() or CSS_OUT.read_text(encoding="utf-8") != render_css(manifest):
        problems.append("assets/fonts/fonts.css 與 authoring/fonts.json 不一致")
    if problems:
        print("字型子集過期，請執行 python3 authoring/build-fonts.py（需要連線到 font.emtech.cc）：\n  " + "\n  ".join(problems), file=sys.stderr)
        return 1
    return 0


def cmd_verify() -> int:
    """照瀏覽器的方式（GET、帶本站 Origin）抓 fonts.css 實際引用的網址，確認拿到的是字型且允許跨來源。"""
    manifest, bad, n, origin = load_manifest(), [], 0, site_origin()
    for face_id in FACE_IDS:
        for tier in ("base", "extra"):
            url = ((manifest["faces"].get(face_id) or {}).get(tier) or {}).get("url")
            if not url:
                continue
            n += 1
            url = served_url(url)
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA, "Origin": origin, "Referer": origin + "/"})
                with urllib.request.urlopen(req, timeout=60) as r:
                    head = r.read(4)
                    ctype = r.headers.get("Content-Type", "")
                    acao = r.headers.get("Access-Control-Allow-Origin", "")
                if head != b"wOF2":
                    bad.append(f"{face_id} {tier}：拿到的不是 woff2（Content-Type: {ctype}）{url}")
                elif acao not in ("*", origin):
                    bad.append(f"{face_id} {tier}：缺少 Access-Control-Allow-Origin，瀏覽器會拒絕 {url}")
            except (urllib.error.URLError, TimeoutError) as e:
                bad.append(f"{face_id} {tier}：{e} {url}")
    if bad:
        print("瀏覽器載不到這些字型檔（網站會退回系統字型）：\n  " + "\n  ".join(bad)
              + "\n若不帶 Origin 抓得到、帶了卻是錯誤頁，是 emfont 的 CDN 快取了錯誤頁：把 build-fonts.py 的 CACHE_KEY 改掉後重跑；"
              "檔案真的不見了才執行 python3 authoring/build-fonts.py --rebase 重新產生。", file=sys.stderr)
        return 1
    print(f"字型檔都在（{n} 個）", file=sys.stderr)
    return 0


def cmd_build(rebase: bool) -> int:
    manifest, need, changed = load_manifest(), needed(), []
    faces = manifest.setdefault("faces", {})
    try:
        for face_id, font, weight, _family in FACES:
            entry = faces.setdefault(face_id, {})
            if rebase or not (entry.get("base") or {}).get("url"):
                chars = norm(need[face_id])
                print(f"{face_id}：凍結 {len(chars)} 個字，向 emfont 產生中…", file=sys.stderr)
                entry["base"] = {"chars": chars, "url": generate(font, weight, chars)}
                entry.pop("extra", None)
                continue
            lack = need[face_id] - set(entry["base"]["chars"]) - set((entry.get("extra") or {}).get("chars", ""))
            if lack:
                chars = norm(set((entry.get("extra") or {}).get("chars", "")) | lack)  # extra 只增不減，網址才不會來回變動
                print(f"{face_id}：新增 {len(lack)} 個字（{''.join(sorted(lack))[:30]}），extra 共 {len(chars)} 個字", file=sys.stderr)
                entry["extra"] = {"chars": chars, "url": generate(font, weight, chars)}
    except RuntimeError as e:
        print(f"✗ {e}\n  字型沒有更新。稍後重跑 python3 authoring/build-fonts.py；"
              "急著發布可用 ALLOW_STALE_FONTS=1（缺的字會以系統字型顯示）。", file=sys.stderr)
        return 1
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
        need, manifest = needed(), load_manifest()
        for f in FACE_IDS:
            e = manifest["faces"].get(f) or {}
            print(f"{f}：需要 {len(need[f])} 字；base {len((e.get('base') or {}).get('chars', ''))}、extra {len((e.get('extra') or {}).get('chars', ''))}")
        return 0
    if "--check" in args:
        return cmd_check()
    if "--verify" in args:
        return cmd_verify()
    return cmd_build("--rebase" in args)


if __name__ == "__main__":
    sys.exit(main())
