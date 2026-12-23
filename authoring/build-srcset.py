#!/usr/bin/env python3
"""文章圖片響應式：替 articles/*.html（含 en/articles/、ja/articles/ 的譯文）裡寬度超過 800px 的站內圖片產生 800px 版本，並補上 srcset／sizes。只用標準函式庫＋cwebp。

為什麼：文章圖一律輸出成最寬 1600px 的 webp。內文欄寬約 716px，一般螢幕與多數手機用 800px 的版本就夠，
        不必下載整張 1600px；高解析螢幕仍會自動選原圖。

做什麼：
  images/articles/<slug>/<檔名>.webp（寬 > 800）→ 另存 <檔名>-800.webp（寬 800，等比例）
  <img src="…/<檔名>.webp" width="W" …> → 加上 srcset="…-800.webp 800w, ….webp Ww" 與 sizes
  寬度 800px 以下的圖不處理。冪等：已經是最新就不寫檔。
  另外，一打開文章就看得到的第一張圖（前面不到 TOP_CHARS 個字）拿掉 loading="lazy"、加上 fetchpriority="high"：
  延遲載入第一屏的主圖會拖慢最大內容繪製（LCP）。其他圖維持原樣。

用法：
  python3 authoring/build-srcset.py            處理全部文章（pre-commit 會自動執行；缺小圖時才需要 cwebp）
  python3 authoring/build-srcset.py <slug>…    只處理指定文章
  python3 authoring/build-srcset.py --force <slug>…  連已存在的小圖也重新產生（換過原圖時用；md2article.py 會這樣呼叫）
  python3 authoring/build-srcset.py --check    只檢查，不寫檔（check.py 會呼叫）
stdout 只印「被修改或新增的檔案路徑」（每行一個，給 pre-commit 用來 git add），說明印在 stderr。
"""
import pathlib
import re
import shutil
import subprocess
import sys

from siteurl import locale_article_pages

ROOT = pathlib.Path(__file__).resolve().parent.parent
SMALL_W = 800
SUFFIX = f"-{SMALL_W}"
QUALITY = "80"
# 版面寬度來自 assets/css/style.css（1rem 約 17px）：內文欄 .prose 39em（約 716px）、封面 .article-cover 52rem（約 882px），外框與留白共約 48px
SIZES = {"prose": "(max-width: 764px) calc(100vw - 48px), 716px",
         "cover": "(max-width: 930px) calc(100vw - 48px), 882px"}

# 第一張圖前面的文字（標籤、標題、摘要、日期與開頭段落）少於這個字數，就當作第一屏看得到
TOP_CHARS = 300
LATIN_RATIO = 3  # 英文頁以字母計，同樣的版面大約是中文字數的三倍

IMG = re.compile(r'<img\b[^>]*>')
SRC = re.compile(r'\bsrc="(((?:\.\./)+images/articles/([^"/]+)/)([^"/]+)\.webp)"')


def attr(tag: str, name: str):
    m = re.search(rf'\b{name}="([^"]*)"', tag)
    return m.group(1) if m else None


def desired(tag: str, wide: bool = False):
    """回傳 (新的 <img> 標籤, 原圖路徑, 小圖路徑)；這張圖不需要 srcset 時回傳 None。
    wide：圖片在 <figure class="wide"> 裡（寬度同封面）。"""
    m = SRC.search(tag)
    if not m or m.group(4).endswith(SUFFIX):
        return None
    width = attr(tag, "width")
    if not (width and width.isdigit() and int(width) > SMALL_W):
        return None
    src, folder_url, slug, stem = m.groups()
    small_src = f"{folder_url}{stem}{SUFFIX}.webp"
    extra = f' srcset="{small_src} {SMALL_W}w, {src} {width}w" sizes="{SIZES["cover" if wide or stem == "cover" else "prose"]}"'
    bare = re.sub(r'\s+(?:srcset|sizes)="[^"]*"', "", tag)
    new = bare.replace(m.group(0), m.group(0) + extra, 1)
    folder = ROOT / "images" / "articles" / slug
    return new, folder / f"{stem}.webp", folder / f"{stem}{SUFFIX}.webp"


def prioritize(text: str) -> str:
    """第一屏的主圖立即載入，並提高下載優先順序。"""
    start = text.find("<article")
    m = IMG.search(text, start) if start >= 0 else None
    limit = TOP_CHARS * (LATIN_RATIO if '<html lang="en">' in text else 1)
    if not m or len(re.sub(r"<[^>]*>|\s", "", text[start:m.start()])) >= limit:
        return text
    tag = re.sub(r'\s+(?:loading|fetchpriority)="[^"]*"', "", m.group(0))
    tag = tag[:-1].rstrip() + ' fetchpriority="high">'
    return text[:m.start()] + tag + text[m.end():]


def make_small(src: pathlib.Path, dst: pathlib.Path) -> None:
    cwebp = shutil.which("cwebp")
    if not cwebp:
        sys.exit(f"✗ 需要 cwebp 才能產生 {dst.relative_to(ROOT)}，請先安裝：brew install webp")
    subprocess.run([cwebp, "-quiet", "-q", QUALITY, "-resize", str(SMALL_W), "0", str(src), "-o", str(dst)], check=True)


def main() -> int:
    args = sys.argv[1:]
    check = "--check" in args
    force = "--force" in args
    slugs = [a for a in args if not a.startswith("--")]
    pages = [ROOT / "articles" / f"{s}.html" for s in slugs] if slugs else sorted((ROOT / "articles").glob("*.html"))
    pages += [p for p in locale_article_pages() if not slugs or p.stem in slugs]
    stale, changed = [], []
    for page in pages:
        if not page.exists():
            continue
        text = page.read_text(encoding="utf-8")
        rel = page.relative_to(ROOT).as_posix()

        def fix(m):
            want = desired(m.group(0), 'class="wide"' in text[max(0, m.start() - 60):m.start()])
            if not want:
                return m.group(0)
            new, src, small = want
            if not src.exists():
                return m.group(0)  # 找不到原圖：交給 check.py 的站內資源檢查回報
            if force or not small.exists():  # 不看修改時間：剛 clone 下來的檔案時間沒有意義
                if check:
                    stale.append(f"{rel}：缺少 {small.relative_to(ROOT).as_posix()}")
                else:
                    make_small(src, small)
                    changed.append(small.relative_to(ROOT).as_posix())
            if new != m.group(0) and check:
                stale.append(f"{rel}：{src.name} 的 <img> 缺少最新的 srcset／sizes")
            return new

        new_text = prioritize(IMG.sub(fix, text))
        if check and new_text != text and not any(s.startswith(rel) for s in stale):
            stale.append(f"{rel}：第一張圖應立即載入（不要 loading=\"lazy\"，要有 fetchpriority=\"high\"）")
        if new_text != text and not check:
            page.write_text(new_text, encoding="utf-8")
            changed.append(rel)
    if check:
        if stale:
            print("文章圖片的響應式版本過期，請執行 python3 authoring/build-srcset.py：\n  " + "\n  ".join(stale), file=sys.stderr)
            return 1
        return 0
    for c in changed:
        print(c)
    print(f"響應式圖片：{'更新 ' + str(len(changed)) + ' 個檔案' if changed else '沒有變動'}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
