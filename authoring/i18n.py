"""多語（繁中／English／日本語）共用工具。介面字串的唯一來源是 data/i18n.json，assets/js/site.js 讀同一份。

- 中文頁在根目錄，英文在 en/、日文在 ja/；檔名相同（about.html ⇄ en/about.html ⇄ ja/about.html）。
- 文章（articles/*）預設只有中文；有翻譯的放在 en/articles/<slug>.html、ja/articles/<slug>.html，有檔案就算有翻譯。
- 單場行程頁（events/*）只有中文。
- 資料 JSON 每筆可加選填的 "i18n": {"en": {...}, "ja": {...}} 覆蓋文字欄位；缺翻譯時顯示中文，
  輸出時包 <span lang="zh-Hant-TW">（WCAG 3.1.2）。
- authoring/site.json 的文字可寫成 {"zh-Hant-TW": …, "en": …, "ja": …}；只寫字串就是中文。
"""
from __future__ import annotations
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
ZH = "zh-Hant-TW"
LANGS = (ZH, "en", "ja")
PREFIX = {ZH: "", "en": "en/", "ja": "ja/"}
OG_LOCALE = {ZH: "zh_TW", "en": "en_US", "ja": "ja_JP"}
STRINGS = json.loads((ROOT / "data" / "i18n.json").read_text(encoding="utf-8"))

# 資料 JSON 裡可翻譯的欄位（check.py 驗證 i18n 只用這些）
TRANSLATABLE = {
    "articles": {"title", "summary", "tags", "externalSite"},
    "timeline": {"title", "role"},
    "projects": {"title", "highlight", "badges", "summary", "links"},
    "advocacy": {"title", "topic", "summary", "milestones", "links"},
    "events": {"title", "timeNote", "location", "shortLocation", "organizer", "summary", "meetupNote", "absentNote", "links"},
}


def esc(s) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&#39;"))


def lang_of(rel: str) -> str:
    """依檔案相對路徑判斷語言。"""
    for lang in ("en", "ja"):
        if rel.startswith(PREFIX[lang]):
            return lang
    return ZH


def t(lang: str, key: str, **kw) -> str:
    s = STRINGS[lang][key]
    for k, v in kw.items():
        s = s.replace("{" + k + "}", str(v))
    return s


def label(lang: str, value: str) -> str:
    """固定分類／狀態值（中文鍵）的顯示名稱。"""
    return STRINGS[lang]["labels"].get(value, value)


def ml(value, lang: str) -> tuple[str, bool]:
    """site.json 的多語欄位 → (文字, 是否退回中文)。"""
    if isinstance(value, dict):
        if value.get(lang):
            return value[lang], False
        return value[ZH], lang != ZH
    return value, lang != ZH


def ml_html(value, lang: str) -> str:
    text, fb = ml(value, lang)
    return zh_span(text) if fb else esc(text)


def zh_span(text: str) -> str:
    return f'<span lang="{ZH}">{esc(text)}</span>'


def tr(item: dict, field: str, lang: str):
    """資料欄位翻譯 → (值, 是否退回中文)。"""
    if lang != ZH:
        v = (item.get("i18n") or {}).get(lang, {}).get(field)
        if v:
            return v, False
        return item.get(field), bool(item.get(field))
    return item.get(field), False


def tr_html(item: dict, field: str, lang: str) -> str:
    v, fb = tr(item, field, lang)
    return zh_span(v) if fb else esc(v or "")


def date_parts(lang: str, y: int, m: int, d: int, weekday_sun0: int | None = None) -> dict:
    s = STRINGS[lang]
    out = {"y": y, "m": m, "d": d, "mm": f"{m:02d}", "dd": f"{d:02d}", "mon": s["months"][m - 1]}
    if weekday_sun0 is not None:
        out["w"] = s["weekdays"][weekday_sun0]
    return out


def fmt_date(lang: str, iso: str) -> str:
    y, m, d = (int(x) for x in iso.split("-"))
    return t(lang, "dateFull", **date_parts(lang, y, m, d))
