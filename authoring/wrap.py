"""標題的換行點與直排數字，由 build-static.py 寫進 HTML。

- 換行點：中文標題換行時只在詞與詞之間斷開（<wbr>，配合 style.css 的 word-break: keep-all 與 text-wrap: balance）。
  斷詞結果記在 authoring/words.json；出現新標題時用 Node 內建的 Intl.Segmenter 補上，沒有 Node 就略過，只是換行比較不講究。
  日文由瀏覽器斷詞（word-break: auto-phrase），英文不需要。
- 直排數字：直排標題裡，一、二位數橫擺在一格（.tcy），三位數逐字直立（.up）。
  不用 text-combine-upright：Chrome 在網頁字型載入後不會重算位置，數字會撞到隔壁行。

原稿不必自己寫 <wbr> 或這些 <span>；build-static.py 每次都會先拿掉再重寫。
"""
import json
import re
import subprocess
from pathlib import Path

CACHE = Path(__file__).with_name("words.json")
HAN = r"[\u4e00-\u9fff]"
RUN = re.compile(HAN + "{4,}")
# 不拆開的詞；| 是詞裡面可以換行的地方
KEEP = """福爾摩沙|自閉大公社 自閉大公社 不是社工的|社工 時代力量 時力 身心障礙者 身心障礙 無障礙 身心科 未成年人 兒少 社群 移工 特殊選才 身份組 機器人 時間軸 官網 頁面
參與權 知情權 重大違紀 踩雷 專法 市集 擺攤 學權行動 賴永承 綠界科技 菸防法 酷兒 候選詞 拖放 載入 提示詞 募資 載具 工作流 軍中 人本交通 減害 頭像框 速查表 快捷鍵 社會學系
社會工作學系 公視 民視 台聯黨 上報 年會 九合一 辦桌 建置 前置準備 受訪 還出包 洗版 自閉症譜系 資訊網 遲獲診斷 報名表單 編輯器 改字 容錯 跳轉 點擊 面完的 風調和順 為邱和順而走
講不出口 臺障青 冒牌者 證照 封禁 推薦人 小工具 百工百業 成案頁 答案之書 完整簡介 參政權 投票權 說不出口 時間點 報名的人 之後 哪幾個 那幾個 幾個鍵 我不相信 這件事 這些事 東海大學 跨性別 鎖不住 結構性 關係性 待確認 噪音汙染""".split()
PRE = set("與和及或在把被對從讓向用為不未無可要我你他這那每第各再更最很太只就都也又還請找想看由給依按暨至選過是哪先整做領篩好有錯加問防短會進改批多想亂挺翻")
SPLIT = {k.replace("|", ""): k.split("|") for k in KEEP}
PROPER = re.compile("(" + "|".join(sorted(map(re.escape, SPLIT), key=len, reverse=True)) + ")")
SPAN = re.compile(r'<span class="(?:tcy|up)">(\d{1,3})</span>')
NUM = re.compile(r"(?<![\dA-Za-z/.,&#;])(\d{1,3})(?![\dA-Za-z/.,;])")

_words = json.loads(CACHE.read_text("utf-8")) if CACHE.exists() else {}


def chunks(run: str) -> list:
    """一串連續的中文字 → 可以在中間換行的幾塊，每塊至少兩個字。"""
    parts = []
    for i, piece in enumerate(PROPER.split(run)):
        if i % 2:
            parts += SPLIT[piece]
        elif piece:
            parts += _words.get(piece) or [piece]
    out, lead = [], ""
    for w in parts:
        if len(w) == 1 and w not in PRE and out and not lead:
            out[-1] += w
        elif len(w) == 1 and w in PRE:
            lead += w
        else:
            out.append(lead + w)
            lead = ""
    if lead:
        out[-1:] = [(out[-1] if out else "") + lead]
    i = 0
    while i < len(out):  # 剩下的單字併進旁邊
        if len(out[i]) < 2 and len(out) > 1:
            j = i - 1 if i else 1
            out[min(i, j)] = out[min(i, j)] + out[max(i, j)]
            del out[max(i, j)]
        else:
            i += 1
    return out


def strip(html: str) -> str:
    """拿掉本模組加的標記，得到原本的標題（比對資料、產生訂閱源時用）。"""
    return SPAN.sub(r"\1", html.replace("<wbr>", ""))


def _pieces(html: str):
    """切成 (是不是文字, 片段)；給報讀器的補充說明不處理。"""
    for i, x in enumerate(re.split(r'(<span class="(?:sr-only|lang-note)">.*?</span>|<[^>]+>)', html, flags=re.S)):
        yield i % 2 == 0, x


def learn(htmls) -> None:
    """先收集所有標題用到、還沒斷過的字串，一次問完並記進 words.json。"""
    want = {p for h in htmls for ok, x in _pieces(strip(h)) if ok for r in RUN.findall(x)
            for p in PROPER.split(r)[::2] if len(p) > 1 and p not in _words}
    if not want:
        return
    js = ("const s=new Intl.Segmenter('zh-Hant-TW',{granularity:'word'}),r=JSON.parse(require('fs').readFileSync(0,'utf8'));"
          "console.log(JSON.stringify(Object.fromEntries(r.map(x=>[x,[...s.segment(x)].map(y=>y.segment)]))))")
    try:
        got = json.loads(subprocess.run(["node", "-e", js], input=json.dumps(sorted(want)), capture_output=True, text=True, check=True).stdout)
    except (OSError, subprocess.CalledProcessError, ValueError):
        return
    _words.update(got)
    CACHE.write_text(json.dumps(dict(sorted(_words.items())), ensure_ascii=False, indent=0) + "\n", "utf-8")


def numbers(html: str) -> str:
    """只處理直排數字（日文頁的標題）。"""
    return "".join(NUM.sub(lambda m: f'<span class="{"up" if len(m[1]) == 3 else "tcy"}">{m[1]}</span>', x) if ok else x
                   for ok, x in _pieces(SPAN.sub(r"\1", html)))


def apply(html: str, vertical: bool = False) -> str:
    """標題內的 HTML → 加上換行點；vertical 再處理直排數字。重複套用結果不變。"""
    html = "".join(RUN.sub(lambda r: "<wbr>".join(chunks(r[0])), x) if ok else x for ok, x in _pieces(strip(html)))
    return numbers(html) if vertical else html
