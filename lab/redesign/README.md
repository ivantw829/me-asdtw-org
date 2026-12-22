# 公報（封存的設計試驗，不會合併）

> 這個分支只是紀錄，**不會合併到 `main`，也不再更新**。正式站沿用原本的設計。內容停在 2026 年 12 月 22 日，之後與正式站不同是正常的。

me.asdtw.org 的改版試驗之一：照臺灣選舉公報的體例排版，粗外框、細格線、直排標題、由右讀到左，用圈選欄當導覽與篩選。包含 13 個主要頁面和 13 篇文章，內容讀自正式站的資料，沒有改寫文案，全部是 `noindex`。

它只借用公報的版面，不是選舉公報，也沒有號次、投票日等字樣。

- 主色：奶白 `#f8f6ec`、墨黑 `#26281f`，搭配黃 `#f2c230` 與青綠 `#4a7b7f`。
- 標題用源流明體 Heavy，內文可以切換明體或黑體，寬螢幕的標題可以切換直排或橫排。
- 角色插畫原樣使用；圈選章是另外畫的圖形。**所有繪師皆不接受 AI 二次創作。**

## 為什麼沒有採用

視覺最有特色，但直排標題多、格線密、字重，長時間閱讀比較吃力。

## 預覽

在 repo 根目錄執行 `python3 authoring/serve.py 8140`，開 http://localhost:8140/lab/redesign/gazette/ 。不能直接點開檔案，字體與連結會失效。

## 重建

`gazette/` 是產物，原始檔在 `src/`：

```bash
python3 lab/redesign/build.py
```

- `src/content.py`：讀 `data/*.json` 與既有頁面，整理成版面要用的內容。
- `src/gazette/`：版面（`render.py`）、樣式（`style.css`）、圖形（`art.py`）與程式（`app.js`）。
- `src/base.js`：設定、篩選與複製。
- `src/wrap.py`：標題的換行點，斷詞結果記在 `src/words.json`。

字體檔只包含用到的字，改了文字要重切：

```bash
export NODE_PATH=<裝有 playwright-core 與 axe-core 的 node_modules>
node lab/redesign/src/fonts-used.cjs > used.json
node -e 'require("fs").writeFileSync("gazette.json",JSON.stringify(require("./used.json").gazette))'
node lab/redesign/src/fonts.mjs gazette.json lab/redesign/gazette/assets/fonts
```

需要 `hb-subset`（`brew install harfbuzz`），來源字型放在 `~/Library/Fonts`。字體皆為 SIL Open Font License 1.1：源流明體、ZevHei、思源黑體。

## 測試

在 `lab/redesign/test/` 執行，除了 `static.py` 都需要上面的 `NODE_PATH` 與 Chrome。

| 指令 | 檢查什麼 |
| --- | --- |
| `node axe.cjs` | axe 的 WCAG 2.2 AA 規則；文字壓在圖上時改用像素量對比 |
| `node layout.cjs` | 320 到 1920 像素的溢出與裁切、加寬文字間距、特大字級、點擊範圍、鍵盤焦點、沒有 JavaScript |
| `node behave.cjs` | 篩選、標籤、搜尋、設定保存、說明框、複製、報讀文字 |
| `node webkit.cjs` | 用 Safari 引擎重做版面與點擊範圍檢查（只能在 macOS） |
| `node fonts.cjs` | 有沒有字掉回系統字體 |
| `python3 static.py` | 標題層級、替代文字、連結名稱、站內連結，以及和正式站比對內容有沒有遺漏 |

## 沒有做的事

- 沒有英文與日文版，語言連結會連到正式站的頁面。
- 沒有由真人使用螢幕閱讀器測試，也沒有測過 Firefox 與實體手機。
