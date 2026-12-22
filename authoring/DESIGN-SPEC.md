# 文章設計規範 v1

所有文章頁都由 `article-template.html` 產生，樣式全部來自 `assets/css/style.css`。
**文章裡不寫任何 CSS，也不寫 JavaScript。**

## 1. 字體（由 emfont 依全站用字切子集，已在範本 head 引入，不得更換）

| 用途 | 字體 | 字重 |
|---|---|---|
| 文章標題 `h1`、大標 `h2`、小標 `h3`、引言、金句、提示框標題 | 霞鶩漫黑 LXGW Marker Gothic（麥克筆黑體，全形標點改用思源黑體） | 單一字重 |
| 內文、摘要、清單、圖說、標籤 | 思源黑體 Noto Sans TC | 400 / 500 / 700 |
| 程式碼 | 系統等寬字體 | — |

## 2. 色彩（CSS 變數，自動支援深色模式）

| 變數 | 淺色 | 深色 | 用途 |
|---|---|---|---|
| `--bg` | #f4dfd8 | #1d2018 | 頁面底色（襯衫粉／夜間橄欖黑） |
| `--surface` | #fdf4f0 | #292d22 | 白板：內容區塊、輸入框 |
| `--surface-2` | #e8c8bd | #353a2c | 深一階的粉：首頁現場、標籤、hover |
| `--text` | #23261d | #f4e0d9 | 主要文字 |
| `--muted` | #58563f | #c0b3a5 | 次要文字、圖說 |
| `--line` | #cfa89b | #525845 | 列表分隔線 |
| `--red` | #b92b1a | #b92b1a | 眼睛紅：主要按鈕、文章區 |
| `--yellow` | #ecb033 | #ecb033 | 星星黃：重點標籤、提示框、關於區 |
| `--olive` | #3d4532 | #4b553d | 背心橄欖綠：倡議區、頁尾、表頭 |
| `--rust` | #74402f | #74402f | 皮件褐：行程區 |
| `--ink` | #23261d | #0f110c | 帽子黑：作品區、程式碼區塊 |
| `--link` | #9c2213 | #f79d8c | 文字連結、金句 |

不得直接寫色碼，也不得使用 `style=""`。

### 角色識別（來自角色設定圖，不得更動）
- 設計概念是「舉牌」：每個議題、頁面橫幅、主要按鈕都是一塊瓦楞板手舉牌。色票全部取自角色「IVAN」身上的顏色。
- 裝飾語彙：手舉牌、木棍、瓦楞板直紋、微微歪斜。**文章內文不使用歪斜與木棍裝飾**（分隔線除外），只在首頁與版面元件使用。
- 圖片位置：`assets/img/`（hero.webp 是去背全身圖，avatar.webp 由它裁切、襯 --yellow 純色底，供媒體頁下載；另有 favicon.png、apple-touch-icon.png、icon-*.png（App 圖示）、og.jpg），文章不得更換。角色圖不可修改，也不可用 AI 二次創作。

## 3. 版面

- 內文欄寬約 40rem（約 36 個中文字）。寬螢幕左側留給 `site.js` 自動產生的目錄（內文 `h2` 達 3 個、且內文沒有自帶目錄時），文章 HTML 不要手寫。
- 內文字級 1.08rem，行距 1.95；第一段 1.18rem。
- 每段 2～5 句，避免超過 8 行的長段落。
- 手機寬度（≥320px）自動單欄，不需另外處理。
- 標籤列最右側的「分享」小按鈕（複製文章網址）由 `site.js` 自動插入，文章 HTML 不要手寫。

## 4. 允許使用的元件

### 標題階層
- `h1`：全文只有一個，放在 `.article-head` 內（範本已有）。
- `h2`：大標，麥克筆黑體，沒有線條裝飾。**內文最上層一律用 h2**。
- `h3`：小標。`h4`：極少使用。
- 不得跳級（h2 後直接 h4）。

### 文字
- `<strong>`：重點（粗體）。一段最多一處。
- `<a href>`：連結。外部連結加 `target="_blank" rel="noopener"`。
- `<code>`、`<pre><code>`：程式碼。

### 清單
- `<ul>`、`<ol>`：項目 3～7 個為宜。

### 引言
```html
<blockquote>
  <p>引用的話</p>
  <cite>— 出處</cite>
</blockquote>
```

### 圖片
```html
<figure>
  <img src="../images/articles/<slug>/01.webp" alt="描述" loading="lazy" width="1200" height="800">
  <figcaption>圖說（含來源）</figcaption>
</figure>
```
- 寬版圖片：`<figure class="wide">`（比內文欄寬，一篇最多 1～2 張）。
- 必須有 `alt` 與 `figcaption`；`width`／`height` 填實際像素以避免版面跳動。

### 影片
```html
<figure class="video">
  <iframe src="https://www.youtube-nocookie.com/embed/影片ID" title="YouTube 影片：標題" loading="lazy" allow="…" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>
  <figcaption><a href="https://youtu.be/影片ID" target="_blank" rel="noopener">在 YouTube 觀看：標題</a></figcaption>
</figure>
```
- 由 Markdown 的 `[[影片：https://youtu.be/影片ID｜標題]]` 產生，不要手寫。16:9、寬度同內文欄。
- `title` 必填（無障礙）；`figcaption` 的連結讓訂閱器與擋 iframe 的環境也能找到影片。

### 提示框
```html
<div class="callout">
  <p class="callout-title">標題</p>
  <p>內容</p>
</div>
```

### 金句
```html
<p class="pullquote">一句話</p>
```
一篇最多 2 個。

### 分隔線
`<hr>`：會顯示成一截直立的木棍，用於場景轉換。

### 表格
標準 `<table><thead>…`，需含 `<th>`，且每個 `<th>` 要有 `scope="col"` 或 `scope="row"`（`check.py` 驗證）。建議加 `<caption>` 當表格標題（Markdown 用 `[[表格標題：…]]`）；內文已有標題時可用 `<caption class="sr-only">`。

### 參考資料
範本底部的 `<aside class="article-sources">`，使用 `<ol>`。

## 4.5 社群分享（Open Graph）

- 每個頁面都有 canonical、`og:*`、`twitter:*`；文章另有 `article:published_time`、`article:author`、`article:tag` 與 `ld+json`（Article）。
- **分享圖固定 1200×630 JPG**，由 `authoring/build-og.py` 依 `authoring/og/card.html` 自動產生，文章不得自備或更換：
  文章 → `images/og/<slug>.jpg`；首頁 → `assets/img/og.jpg`；其他頁 → `images/og/<頁面>.jpg`。
- 改了標題或標籤後，重新產生：`python3 authoring/build-og.py <slug>`；改了卡片設計：`--all`。
- `og:title` 是文章標題（不含「｜賴奕帆」）；`og:description` 與 `<meta name="description">`、`articles.json` 的 `summary` 必須相同（建議 80～120 字）。
- 發布後可用 Facebook Sharing Debugger、LINE 貼文、Discord 貼連結、opengraph.xyz 驗證預覽；各平台會快取舊預覽，需要時用除錯工具重新抓取。

## 4.6 成人內容（18+）與「是否已成年」彈窗

> **這是自我聲明，不是年齡驗證。** 靜態網站無法真正驗證年齡，全文仍在 HTML 原始碼中；彈窗只是降低誤觸、表明站方已做合理提示。真正違法或不適合公開的內容（例如涉及未成年人的性內容、猥褻物品、未經同意的私密影像），不能靠彈窗合法化，請不要放上網站。

- 標成成人文章只用一個指令（會一次套好所有設定，`check.py` 會驗證少一項都不行）：
  `python3 authoring/mark-adult.py <slug>`；取消用 `--undo`。
- 效果：文章 `<article data-age-gate>` 預設**整篇隱藏**（CSS，沒有 JavaScript 也不顯示，只看到說明），通過「我已年滿 18 歲」後才顯示、留言區才載入；按 Esc 或未成年選項無法略過，「離開」回首頁。
- 預設只在**目前瀏覽工作階段**記住聲明（`site.js` 的 `SITE.ageGate.days = 0`）；想記住 N 天改這個數字。
- `noindex, nofollow, noarchive`、`rating: adult` 與 RTA 分級標籤、從 `sitemap.xml` 移除。
- 分享預覽使用不含標題與摘要的通用卡片 `images/og/adult.jpg`；文章列表只顯示「18+」標籤與固定說明，不顯示封面與摘要。
- **仍由你負責**：`title`、`summary`、`description` 會出現在頁面標題、分享預覽與搜尋以外的地方，請寫成中性描述；文章內的圖片請放在需要點擊才會顯示的位置，或不要放露骨圖片。

## 5. 圖片規範

- 位置：`images/articles/<slug>/`
- 封面：`cover.webp`，**16:9，1600×900**。
- 內文圖：`01.webp`、`02.webp`…，最寬 1600px，單張 ≤ 300KB。
- 格式：webp（照片）或 svg（圖示、圖表）。
- `<img>` 只要寫 `src`、`alt`、`width`、`height`（內文圖加 `loading="lazy"`）。寬度超過 800px 的圖，commit 時 `build-srcset.py` 會自動產生 `<檔名>-800.webp` 並補上 `srcset`／`sizes`，不要手寫，也不要直接引用 `-800.webp`。
- 一律要有 `alt` 文字，描述圖片內容，不是「圖片」二字。流程圖、架構圖這類資訊圖，`alt` 要把圖中的步驟與關係寫完整，不能只寫圖名。
- 使用他人圖片需在 `figcaption` 註明來源與授權。

## 6. 檔案與命名

- 檔名＝ slug：全小寫英文、數字與連字號，例如 `my-first-rally.html`。
- 日期格式：`YYYY-MM-DD`（`datetime` 屬性與 data/articles.json）；顯示用「2026 年 11 月 11 日」。
- 標籤：1～3 個，用繁體中文，同一概念用同一個詞（例如固定用「身心障礙」，不要時而「身障」時而「障礙」）。

## 7. 繁體中文排版

- 全形標點：，。、；：？！「」『』（）。
- 中英文、中文與數字之間加一個半形空格（例如「2026 年」「LGBTQIAA+ 權益」）。
- 引號用「」，書名用〈〉或《》。
- 英文專有名詞保留原大小寫。
