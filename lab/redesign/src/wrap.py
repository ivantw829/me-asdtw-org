"""標題的換行點：中文標題在窄螢幕換行時，只在詞與詞之間斷開（配合 CSS 的 word-break: keep-all 與 text-wrap: balance）。

斷詞結果記在 words.json。出現新的標題時，用 Node 內建的 Intl.Segmenter 補上；沒有 Node 就略過，只是換行比較不講究。
"""
import json
import re
import subprocess
from pathlib import Path

CACHE = Path(__file__).with_name('words.json')
HAN = r'[\u4e00-\u9fff]'
# 不拆開的詞；| 是詞裡面可以換行的地方
KEEP = '''福爾摩沙|自閉大公社 自閉大公社 不是社工的|社工 時代力量 時力 身心障礙者 身心障礙 無障礙 身心科 未成年人 兒少 社群 移工 特殊選才 身份組 機器人 時間軸 官網 頁面
參與權 知情權 重大違紀 踩雷 專法 市集 擺攤 學權行動 賴永承 綠界科技 菸防法 酷兒 候選詞 拖放 載入 提示詞 募資 載具 工作流 軍中 人本交通 減害 頭像框 速查表 快捷鍵 社會學系
社會工作學系 公視 民視 台聯黨 上報 年會 九合一 辦桌 建置 前置準備 受訪 還出包 洗版 自閉症譜系 資訊網 遲獲診斷 報名表單 編輯器 改字 容錯 跳轉 點擊 面完的 風調和順 為邱和順而走
講不出口 臺障青 冒牌者 證照 封禁 推薦人 小工具 百工百業 成案頁 答案之書 完整簡介 參政權 投票權 說不出口 時間點 報名的人 之後 哪幾個 那幾個 幾個鍵 我不相信 這件事 這些事 東海大學 跨性別 鎖不住 結構性 關係性 待確認 噪音汙染'''.split()
PRE = set('與和及或在把被對從讓向用為不未無可要我你他這那每第各再更最很太只就都也又還請找想看由給依按暨至選過是哪先整做領篩好有錯加問防短會進改批多想亂挺翻')
SPLIT = {k.replace('|', ''): k.split('|') for k in KEEP}
PROPER = re.compile('(' + '|'.join(sorted(map(re.escape, SPLIT), key=len, reverse=True)) + ')')

_words = json.loads(CACHE.read_text('utf-8')) if CACHE.exists() else {}
_new = set()


def _ask(texts):
    js = ("const s=new Intl.Segmenter('zh-Hant-TW',{granularity:'word'}),r=JSON.parse(require('fs').readFileSync(0,'utf8'));"
          "console.log(JSON.stringify(Object.fromEntries(r.map(x=>[x,[...s.segment(x)].map(y=>y.segment)]))))")
    try:
        return json.loads(subprocess.run(['node', '-e', js], input=json.dumps(texts), capture_output=True, text=True, check=True).stdout)
    except (OSError, subprocess.CalledProcessError):
        return {}


def chunks(run):
    """一串連續的中文字 → 可以在中間換行的幾塊，每塊至少兩個字。"""
    parts = []
    for i, piece in enumerate(PROPER.split(run)):
        if i % 2:
            parts += SPLIT[piece]
        elif piece:
            parts += _words.get(piece) or [piece]
    out, lead = [], ''
    for w in parts:
        if len(w) == 1 and w not in PRE and out and not lead:
            out[-1] += w
        elif len(w) == 1 and w in PRE:
            lead += w
        else:
            out.append(lead + w)
            lead = ''
    if lead:
        out[-1:] = [(out[-1] if out else '') + lead]
    i = 0
    while i < len(out):                       # 剩下的單字併進旁邊
        if len(out[i]) < 2 and len(out) > 1:
            j = i - 1 if i else 1
            out[min(i, j)] = out[min(i, j)] + out[max(i, j)]
            del out[max(i, j)]
        else:
            i += 1
    return out


def _runs(html):
    for m in re.finditer(r'<(h[1-4])\b[^>]*>(.*?)</\1>|<a class="btn[^>]*>(.*?)</a>|<p class="role">(.*?)</p>', html, re.S):
        if 'data-share' in m[0].split('>', 1)[0]:
            continue                          # 這顆按鈕的字會被程式換掉，保持成一段文字
        yield m


def learn(pages):
    """先收集所有標題用到、還沒斷過的字串，一次問完。"""
    want = {p for html in pages for m in _runs(html) for r in re.findall(HAN + '{4,}', re.sub(r'<wbr>', '', re.sub(r'<(?!wbr)[^>]+>', '\n', m[0])))
            for p in PROPER.split(r)[::2] if len(p) > 1 and p not in _words}
    if want:
        _words.update(_ask(sorted(want)))
        CACHE.write_text(json.dumps(dict(sorted(_words.items())), ensure_ascii=False, indent=0) + '\n', 'utf-8')


def apply(html):
    def one(m):
        s = m[0].replace('<wbr>', '')
        return ''.join(x if i % 2 else re.sub(HAN + '{4,}', lambda r: '<wbr>'.join(chunks(r[0])), x) for i, x in enumerate(re.split(r'(<span class="sr">.*?</span>|<[^>]+>)', s)))
    out, last = [], 0
    for m in _runs(html):
        out += [html[last:m.start()], one(m)]
        last = m.end()
    return ''.join(out) + html[last:]
