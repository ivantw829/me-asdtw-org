# CLAUDE.md

給 Claude Code 與其他程式代理（Codex、Cursor、Copilot 等，入口是 `AGENTS.md`）的專案說明。這份文件是代理程式規則的唯一來源。

賴奕帆的個人網站 <https://me.asdtw.org>，純靜態 HTML／CSS／JS，部署在 GitHub Pages（repo：`ivantw829/me-asdtw-org`）。**推上 `main` 就會上線**，約 1～2 分鐘。沒有框架、套件管理或測試框架；「建置」是 `authoring/` 裡只用標準函式庫的 Python 腳本，產物直接提交進 repo。

## 1. 先讀這裡：不可違反的規則

1. **與站長對話一律用繁體中文（台灣用語）**，包括回覆、提問與工作摘要。程式碼、指令與 commit 格式照舊。
2. **不要編造內容。** 角色、日期、標題、成員數、出處沒有提供，就留空或詢問。
3. **不要手改產物**（清單見第 4 節）。改來源，再跑腳本。
4. **提交前 `python3 authoring/check.py` 必須通過。** 不要為了通過而放寬檢查。
5. **發布一律用 `bash authoring/ship.sh "type(scope): 描述"`**，它會判斷直推 `main` 或走 PR。它會 `git add -A`，所以執行前先看 `git status`；有不是自己改的檔案時，改到另開的 worktree 做（第 8 節）。站長沒有要求發布時，不要自行推送。
6. **不要 force push、rebase `main`**，也不要用 `ALLOW_MAIN_COMMIT`／`ALLOW_MAIN_PUSH` 繞過規則；那是站長的緊急手段。
7. **角色圖不可修改，也不可用 AI 重繪或延伸。** 本站所有繪師都不接受 AI 二次創作。
8. 下列東西看起來多餘，但**不可移除**：
   - `index.html` 的 `<meta name="msvalidate.01" …>`（Bing 網站驗證）
   - 根目錄的 `<32 位十六進位>.txt`（IndexNow 公開金鑰，不是祕密）
   - 每頁 `<head>` 讀 `localStorage` 的內嵌 script（防止深色模式閃爍）
   - `style.css` 的 `[hidden] { display: none !important; }`（所有篩選都靠它）
   - `404.html` 的 `<noscript>`（沒有自動檢查）
   - 頁尾聲明「個人發言僅代表個人立場，與所屬團體無關」
   - GitHub 上的 `archive/placard` 分支（前一版設計）

## 2. 依任務找做法

| 要做的事 | 改哪裡 | 說明 |
|---|---|---|
| 新增文章 | Markdown 原稿 → `md2article.py` | 5.1 |
| 修改已發布的文章 | `articles/<slug>.html` 與 `data/articles.json`，有譯文要一起改 | 5.2 |
| 翻譯文章 | `en/articles/`、`ja/articles/` 與 `articles.json` 的 `i18n` | 5.3 |
| 新增 Podcast 集數、外連文章 | `add-episode.py` 或 `data/articles.json` | 5.4 |
| 草稿、排程、18+、搬走、刪除 | `data/articles.json` 的欄位 | 5.5 |
| 行程 | `data/events.json` | 6.2 |
| 經歷、作品、倡議 | `data/timeline.json`、`projects.json`、`advocacy.json` | 6.1 |
| 導覽、頁尾、社群連結、友站、緊急公告 | `authoring/site.json` | 6.3 |
| 關於、近況等頁面的內文 | 根目錄頁面**加上** `en/`、`ja/` 同名頁 | 6.4 |
| 新增站台頁 | 三語頁面、`pages.json`，視需要改 `site.json` | 6.5 |
| 清單或卡片的 HTML | 只改 `authoring/build-static.py` | 4 |
| 介面字串 | `data/i18n.json`（三語都要） | 6.4 |
| 外觀 | `assets/css/style.css` | 7.1 |
| 互動 | `assets/js/site.js` | 7.2 |

其他文件：`CONTRIBUTING.md`（Git 與發文流程）、`authoring/DESIGN-SPEC.md`（文章元件與圖片規格）、`authoring/AI-PROMPT.md`（貼給聊天 AI 的提示詞）、`authoring/STYLE-PROMPT.md`（整站風格提示詞）、`authoring/format-demo.md`（Markdown 寫法示範，不要發布）。各腳本開頭的 docstring 有完整用法。

## 3. 指令

### 日常

```bash
python3 authoring/serve.py 8000    # 本機預覽，支援不帶 .html 的網址；不能直接開 file://
python3 authoring/check.py         # 唯一的「測試」，CI 與 pre-commit 都會跑
bash authoring/ship.sh [--pr] "type(scope): 描述" [分支名]   # 發布
bash authoring/sync.sh             # 本機與 GitHub 對齊，並刪除已合併的本機分支
python3 authoring/merge-main.py    # 把 origin/main 併入目前分支，自動解決產物衝突
```

`check.py` 沒有「只跑單一檢查」的選項，會一次列出所有問題，有錯就以非 0 結束。

### 內容

```bash
python3 authoring/md2article.py 原稿.md [--images 資料夾]   # 產生或更新文章，最後會跑 check
python3 authoring/add-episode.py 網址 --title 標題 --summary 介紹 [--date YYYY-MM-DD]
python3 authoring/mark-adult.py <slug> [--undo]
python3 authoring/publish-scheduled.py --list              # 列出排程中的文章（--dry-run 列出已到期的）
python3 authoring/verify-live.py <slug>                    # 等文章上線並檢查 canonical、og、分享圖
bash authoring/publish.sh 原稿.md [圖片資料夾]              # 發文一條龍，要按 Enter 確認，代理程式不要用
```

### 建置腳本

pre-commit 會依下面的順序執行並自動 stage，平常不必手動跑。要在提交前預覽結果時，照同樣順序執行：

```bash
python3 authoring/build-srcset.py   # 文章圖的 800px 版本與 srcset（缺小圖時要 cwebp）
python3 authoring/build-feed.py     # feed.xml
python3 authoring/build-static.py   # 頁首頁尾、清單、目錄、上下篇、hreflang、events/、events.ics
python3 authoring/build-sitemap.py  # sitemap.xml、data/lastmod.json（必須在 build-static 之後）
python3 authoring/build-fonts.py    # 字型子集（有新字才連網；--stats 看字數）
python3 authoring/build-assets.py   # CSS／JS 的 ?v= 版本碼（必須在 build-fonts 之後）
python3 authoring/build-og.py       # 分享圖（需要 Chrome 與 sips；可指定 slug 或 --all）
```

`build-srcset`、`build-feed`、`build-static`、`build-sitemap`、`build-fonts` 支援 `--check`，只驗證、不寫檔。這些腳本可以重複執行，但會改寫大量檔案：CSS、JS 或字型一變，所有 HTML 的 `?v=` 都會跟著變，這是正常的 diff。**試驗新功能時先開 `git worktree add --detach <暫存路徑> HEAD`**，測完刪掉，不要在主資料夾試跑再還原。

外部工具：`cwebp`（`brew install webp`）、Google Chrome、macOS `sips`、`gh`；Node 用來替新標題斷詞，沒有也能跑，只是換行較不講究。CI 是 Ubuntu、只跑 `check.py`，沒有這些工具，所以產物必須在本機產生並提交。

## 4. 架構：什麼是來源，什麼是產物

| 產物（不要手改） | 來源 | 產生者 |
|---|---|---|
| `<header data-site-header>`（連同緊接的 `<nav class="ballot">`）、`<nav data-site-subnav>`、`<footer data-site-footer>` | `authoring/site.json`、`data/i18n.json` | `build-static.py` |
| `<!--lists:…-->`、`<!--filter:…-->`、`<!--hreflang:…-->`、`<!--alert:…-->` 的起訖標記之間 | `data/*.json`、`site.json` | `build-static.py` |
| 文章的 `data-article-toc`、`data-article-nav`、`h2` 的 `id="s1"`… | 文章內文、`articles.json` | `build-static.py` |
| 標題裡的 `<wbr>`、`<span class="tcy">`、`<span class="up">`，`authoring/words.json` | 標題文字、`wrap.py` 的 `KEEP` | `build-static.py`（`wrap.py`） |
| `events/*.html`、`events.ics` | `data/events.json` | `build-static.py` |
| `moved: true` 文章的 `articles/<slug>.html`（轉址頁） | `articles.json` | `build-static.py` |
| `feed.xml` | 中文文章頁 | `build-feed.py` |
| `sitemap.xml`、`data/lastmod.json` | `pages.json`、各頁內容 | `build-sitemap.py` |
| `images/articles/**/*-800.webp`、`srcset`、`sizes` | 原圖 | `build-srcset.py` |
| `images/og/**`、`assets/img/og.jpg`（`customOg` 的中文文章圖除外）、`images/og/.manifest.json` | `authoring/og/card.html`、標題、標籤、日期 | `build-og.py` |
| `authoring/fonts.json`、`assets/fonts/fonts.css`、帶雜湊的 `*.woff2` | 全站用字、`style.css` | `build-fonts.py` |
| `?v=xxxxxxxx` | CSS、JS、字型樣式表的內容 | `build-assets.py` |

讀程式碼前先知道這幾件事：

- **內容靜態預先寫好，JS 只做增強。** 台灣的無障礙檢測工具 Freego 停用 JavaScript 掃描線上站，所以沒有 JS 也要看得到全部內容。文章、作品、倡議、時間軸的清單，`site.js` 的 `listFilter()` 只切換既有節點的 `hidden`，不重畫、不抓資料；行程頁則把既有的 `<li class="ev">` 搬成「近期／已結束」。卡片標記因此只有 `build-static.py` 一份。
- **例外**是月曆，以及 `404.html` 依網址猜的文章建議（抓 `data/articles.json`），由 JS 產生。
- 清單項目以屬性傳資料給 JS：`data-category`（永遠是中文值）、文章的 `data-tags`（`|` 分隔）與 `data-search`（畫面沒顯示、但要搜尋得到的文字）、行程的 `data-start`／`data-end`／`data-status`／`data-title`。
- **`events/*.html` 的整個 `<head>` 寫在 `build-static.py` 的 `event_page()`。** 改字型、favicon 或共用 meta 時，要同時改根目錄頁面、`en/`、`ja/`、`articles/`、譯文頁、`authoring/article-template.html` 與 `event_page()`。
- 列出文章頁要用 `authoring/siteurl.py` 的 `article_pages()`（會排除轉址頁）與 `locale_article_pages()`，不要自己 glob。
- 比對標題或輸出純文字前，先用 `wrap.strip()` 拿掉換行標記。
- 沒有可連的上一篇／下一篇時，輸出空的 `<div data-article-nav>`；不要改回空的 `<nav>`（Freego 判不通過）。

### 網址

- **對外網址不帶 `.html`**。HTML 的站內連結、canonical、og:url、ld+json、sitemap 都不帶副檔名，首頁寫 `./` 或 `../`。`check.py` 會擋。
- 但 `authoring/site.json`、`data/*.json` 的站內 `path` **要寫檔名**（`about.html`），輸出時由 `siteurl.py` 與 `site.js` 的 `clean()` 轉換，兩邊規則要一致。`pages.json` 的 `path` 是對外網址、`file` 是檔名。
- `feed.xml` 的 `<id>` 刻意保留 `.html`，改了訂閱器會把舊文當成新文。
- 網域以 `CNAME` 為準，但各頁 meta、JSON-LD、範本與 `robots.txt` 有寫死的完整網址，換網域要全站取代。
- JS 產生站內連結時，用 `site.js` 的 `BASE`（由自己的 `<script src>` 推算）。`404.html` 的連結用 `/` 開頭。

## 5. 文章

### 5.1 新增

1. 寫 Markdown 原稿，放在 repo 外，或已被忽略的 `temp/`（原稿不進 repo）。frontmatter 必填 `title`、`slug`、`date`、`category`、`tags`、`summary`、`lead`；全部欄位與語法見 `md2article.py` 的 docstring。
2. **選標籤前先看 `data/articles.json` 現有的 `tags`**，意思相同或相近就沿用。標籤頁靠它聚集文章，另造新詞會變成只有一篇。
3. `python3 authoring/md2article.py 原稿.md --images 資料夾`。png／jpg 會轉成 webp，封面檔名用 `cover.*`，會裁成 16:9。
4. 本機預覽 `/articles/<slug>`，確認後 `ship.sh "content(article): 新增〈標題〉"`，再用 `verify-live.py <slug>` 驗證。

- `category`（主標籤）只有三種：`心得分享`、`技術教學`、`Podcast`，用於列表篩選。`tags`（副標籤）1～3 個，連到 `articles?tag=…`。
- **不得改寫站長的觀點或增刪事實**；只修錯字、標點、分段與小標。
- 文章 HTML 不可有 `style=`、`<style>`，`<script>` 恰好 2 個（ld+json 不計），元件只用 `DESIGN-SPEC.md` 列出的。
- 圖片只寫 `src`、`alt`、`width`、`height`，內文圖加 `loading="lazy"`。`srcset` 由腳本補上；第一屏的主圖會被改成 `fetchpriority="high"`，屬預期。
- 改範本不會更新舊文章。

### 5.2 修改已發布的文章

原稿不在 repo，所以多半直接改 `articles/<slug>.html`。**重跑 `md2article.py` 會覆蓋整頁**，只有手上原稿確實是最新內容時才用。直接改時要同步：

- 改標題、摘要、標籤、分類、日期：`articles.json` 與頁面的 `<title>`、description、og、twitter、`article:*`、ld+json、畫面文字逐字一致。
- 有實質更新：`articles.json` 加 `updated`，頁面補「更新」那一列，ld+json 的 `dateModified` 改成同一天。
- 有譯文時，段落、清單、圖片的增刪要同步到譯文頁。`check.py` 只比對結構，**純文字修改漏改譯文不會被發現**。

### 5.3 譯文

譯文是獨立頁面 `en/articles/<slug>.html`、`ja/articles/<slug>.html`，**檔案存在就算有翻譯**，可以只做一種語言。不要把譯文和中文放在同一頁，也不要用舊的 `[[語言：…]]` 語法。

1. 複製同語言的既有譯文頁來改（資源路徑是 `../../`；日文頁用 Google Fonts）。
2. 在 `articles.json` 該篇的 `i18n.<語言>` 填 `title`、`summary`、`tags`（與中文 `tags` 等長），頁面標題、摘要與 meta 逐字相同。
3. 依第 3 節的順序跑建置腳本。語言切換、hreflang、卡片連結、目錄、sitemap、分享圖會自動接上。

- 草稿、18+ 與外連文章不能有譯文頁。外語頁手寫的連結若指向已有譯文的文章，要改連譯文。
- 圖裡有文字時，可各做一張並在檔名結尾加 `-zh`／`-en`／`-ja`，檢查時視為同一張。
- 留言區與中文版共用同一串；`feed.xml` 只收中文版。
- 沒有譯文頁的文章，外語版卡片維持中文標題與簡介並附「(in Chinese)／（中国語）」提示（站長決定）；此時 `i18n` 的標題與摘要只供搜尋。
- 不要自行替人名「賴奕帆」羅馬拼音。

### 5.4 外連卡片

有 `externalUrl`（必須 `https://`，另以 `externalSite` 顯示來源名稱）的項目只在列表出現，直接連到外站；不可有站內文章頁，也不進 sitemap、feed、分享圖與上下篇。Podcast 集數用 `add-episode.py`。站長說把大公社的文章「同步」過來，是指做外連卡片，不是複製全文。

### 5.5 特殊狀態

- **草稿** `draft: true`：頁面上線但 noindex，不進列表、sitemap、feed。知道網址的人看得到，不可放敏感內容。
- **排程** 原稿寫 `publish: YYYY-MM-DD HH:MM`（台灣時間），會記成 `draft` 加 `publishAt`；`date` 必須等於公開日。`scheduled-publish.yml` 每 15 分鐘檢查，常延遲 5～30 分鐘。它用 repo secret `PUBLISH_TOKEN`（站長的 PAT）推送，因為 `main` 受保護，而且內建 `GITHUB_TOKEN` 推的 commit 不會觸發 CI 與 IndexNow。
- **18+** 一律用 `mark-adult.py`，不要手改。JSON 的 `adult`、頁面的 `data-age-gate`、CSS 預設隱藏、JS 彈窗、noindex、分級標籤與通用分享圖要一起成立。這是自我聲明，**不要宣稱是年齡驗證**。彈窗 `close` 事件會重新打開對話框，是為了擋 Esc，勿移除。
- **搬到別站** `externalUrl` 加 `moved: true`：舊網址會變成轉址頁。
- **自備分享圖** `customOg: true`：自己放 1200×630 的 `images/og/<slug>.jpg`，腳本不會覆蓋；只管中文版，譯文的分享圖照樣自動產生。
- **刪除文章**：先確認站長要刪而不是搬走。刪掉 JSON 該筆、中文頁與譯文頁、`images/articles/<slug>/`、各語言分享圖與 `images/og/.manifest.json` 的對應紀錄，並搜尋全站其他頁面與 `data/*.json` 有沒有連到它。`build-og.py` 只會自動清理行程的圖。

## 6. 資料與站台頁

### 6.1 資料檔

必填欄位與格式以 `check.py` 第 1 段為準。站內連結用 `path`（檔名），站外用 `url`（`https://`）。固定選項：

| 檔案 | 欄位 | 允許值 |
|---|---|---|
| `articles.json` | `category` | 心得分享、技術教學、Podcast |
| `timeline.json` | `category` | 社會倡議、政策參與、社會服務、研習、研究、組織參與 |
| `projects.json` | `category` | 開源工具、社群與機器人、網站建置 |
| `advocacy.json` | `status` | 附議進行中、政策研商、持續倡議 |
| `events.json` | `status` | 確定出席、預計前往、擺攤駐點、講者／志工、非實體活動、未出席 |
| `events.json` | `category` | 市集與擺攤、集會遊行、座談講座、社群聚會、其他活動 |

**改固定選項要同步**：`check.py` 的允許清單、`build-static.py` 的 `*_ORDER`（篩選順序；行程狀態另有 `EV_MARK`，行程分類沒有 `*_ORDER`）、`data/i18n.json` 英日文的 `labels`；文章分類還有 `md2article.py` 的 `ARTICLE_CATEGORIES`。

每筆可加選填的 `"i18n": {"en": {…}, "ja": {…}}`，可翻欄位見 `authoring/i18n.py` 的 `TRANSLATABLE`。陣列要與原欄位等長；`links` 是對齊的標籤陣列，不翻的填 `null`。沒翻的會顯示中文並標 `lang`。新增資料時一併補上英日文。

### 6.2 行程

- 單場頁、清單、`.ics` 與分享圖都由 `events.json` 產生。從 JSON 移除活動會刪掉單場頁，已分享的網址就會 404。
- **沒去成的行程不要刪**，改 `status: "未出席"`，可加 `absentNote` 說明原因。
- 不開放大眾參加的個人行程（面試、放榜）加 `"noindex": true`；頁面仍可分享，但不進 sitemap，也不輸出 `Event` 結構化資料。

### 6.3 共用外框

`site.json` 管 `nav`（`children` 是歸在該項底下的子頁）、`subnavs`（群組頁的次導覽）、`footerNav`、`links`、`friends`、`disclaimer`、`license`。文字可寫成 `{"zh-Hant-TW":…, "en":…, "ja":…}`，只寫字串就視為中文。

緊急公告：加上 `alert`（`label`、`time`、`text`，選填 `button: {label, url}`），所有站台頁頁首下方就會出現；拿掉欄位即全站移除。

### 6.4 多語

- 中文在根目錄，英文 `en/`、日文 `ja/`，檔名相同。除了 `404.html`，每個站台頁三語都要有；`events/*`、`feed.xml`、`events.ics` 只有中文。
- 外語頁內文是手寫翻譯，**改中文頁就要同步改另外兩頁**，區塊結構也盡量一致，切換語言時才對得回原來的閱讀位置。
- 介面字串只放 `data/i18n.json`（Python 與 `site.js` 共用），三語的鍵必須相同。
- 外語頁連到只有中文的頁面時，連結要有 `hreflang="zh-Hant-TW"` 與可見的語言提示。
- 三語 `about.html` 的 `ProfilePage` 與同語言首頁的 `Person` 必須一致；改社群連結或職稱時，兩邊與 `site.json` 都要改。`about.html` 的頭像在手機版隱藏，要保留 `loading="lazy"`。

### 6.5 新增站台頁

1. 複製最接近的既有頁面，做出中、英、日三份。保留完整的 meta、Atom 與 manifest 的 `<link>`（逐字相同）、字型引用、`HEAD_SCRIPT`、skip link、`<main id="main">`，並清空共用外框，留下掛載點 `<header data-site-header></header>`、`<footer data-site-footer></footer>`；屬於次導覽群組的還要 `<nav data-site-subnav></nav>`。
2. `authoring/pages.json` 登錄三筆（外語的 `og` 要有 `"lang"`，分享圖放 `images/og/<語言>/`）。
3. 要出現在導覽或頁尾時，改 `authoring/site.json`。
4. 新增根目錄頁面屬於 PR 限定變更，`ship.sh` 會自動走 PR。

## 7. 前端

### 7.1 樣式

- 視覺概念是「公報」：照臺灣選舉公報的體例，外粗內細的版框、細格線、黑底欄名、直排標題、由右讀到左，圈選章蓋在目前所在或已選取的那一格。不用圓角、陰影、漸層。
- 識別色只有奶白 `--paper`、黃 `--hl`／`--photo`、青綠 `--teal`、墨黑 `--ink`。主題色不是粉色，也不要大面積的紅。
- **改色票要同步**：`style.css` 的 `:root`、兩份深色區塊（`[data-theme="dark"]` 與 `prefers-color-scheme`）、`giscus-light.css`／`giscus-dark.css`、`DESIGN-SPEC.md` 與 `STYLE-PROMPT.md` 的色票表。`check.py` 會比對這些；字級、間距等元件規格，以及各頁 `theme-color`，要自己同步。
- 版面切換用容器查詢 `@container page`（rem），不要用 `@media (max-width)`，讀者把字放大時才會換成較窄的排法。主要斷點是 44.3rem 與 70rem（70rem 以上中文與日文直排，英文一律橫排）；`site.js` 的 `foldNarrow()` 用同樣的數字，要一起改。
- 內文欄寬與封面寬度改了，`build-srcset.py` 的 `SIZES` 要跟著改。
- 標題斷行不理想時，改 `wrap.py` 的 `KEEP`，不要在 HTML 加 `<wbr>`。
- 列印樣式在檔案最後的 `@media print`，深色模式也印成白底黑字。

**字型。** 中英文頁用源流明體（500／700／900），思源黑體（400／700）只給把內文改成黑體的讀者。由 [emfont](https://font.emtech.cc) 依用字切子集，下載後放在本站。日文頁用 Google Fonts，不載入 `fonts.css`。

- `build-fonts.py` 靠 `style.css` 的 `--ming`、`--sans`、`--text`、`--num`、`--wt` 推導用字，不要改名。除了 `:root[data-face="sans"]`，不要直接用 `--sans`，否則每位訪客都會多下載一份。
- 子集分 `base`（站台頁）、`article`（只有文章用到）、`extra`（之後的新字）。`--rebase` 會讓所有訪客重新下載，只有腳本提示 `extra` 超過 150 字時才考慮。
- 連不上 emfont 時 `check.py` 會擋；站長急著發布才用 `ALLOW_STALE_FONTS=1`。
- `zevhei-digits.woff2` 是手動切好的固定檔，不歸腳本管。

### 7.2 互動（`site.js`）

- 最上方的 `SITE` 物件放 giscus 設定與成年確認的記憶天數。讀者的顯示設定存在 `localStorage` 的 `theme`、`size`、`face`、`dir`，對應 `<html data-*>`。
- `HEAD_SCRIPT` 的唯一來源在 `build-static.py`，`check.py` 逐頁比對；它也加上 `data-js`，沒有 JS 時篩選與顯示設定才會隱藏。
- **篩選狀態一律寫進網址**，經 `setQuery()`（內含 `syncLangLinks()`），載入時讀回。切換語言要保留篩選、展開狀態與閱讀位置，不可跳回頁首（站長要求）。現有參數：文章 `category`／`tag`／`q`；作品、倡議、時間軸 `category`；行程 `status`／`date`／`month`／`past`／`cal`。
- 依寬度自動開合的 `<details>` 要加 `data-fold`，才不會被當成讀者的展開狀態。
- 只有需要介面字串的頁面會抓 `data/i18n.json`；抓不到時保留靜態內容並收起篩選表單。新功能用到 `t()` 時，要把掛載點加進 `needsStrings`。文章頁不抓，外語文字寫在 `data-*` 屬性。
- 站內連結會預先渲染（speculation rules），載入時就執行的程式不要假設頁面已經顯示。
- 留言區配色由 giscus 的 iframe 從線上站讀取，本機預覽只會看到內建主題，上線後才能驗證。

### 7.3 無障礙（目標 WCAG 2.1 AA）

`check.py` 逐頁檢查語言、skip link、`<h1>` 恰好一個且標題不跳級、多個 `<nav>` 名稱不重複、沒有空的 `<nav>`、圖片 `alt`、表單標籤、按鈕名稱、`<th scope>`，以及兩條 Freego 規則：單選鈕與核取方塊的 `<label>` 要放在 `<input>` 後面、不能包住它；CSS 字級不可用 `pt`、`px` 等絕對單位（列印樣式也算）。它查不到的要自己注意：

- 焦點框是墨黑框加黃色光環，不要只留黃色（淺色底對比不足）。文字對比至少 4.5:1。
- 篩選結果用 `announce()` 報讀；操作若移除了目前焦點所在的按鈕，要把焦點移到合理的位置。
- 流程圖、架構圖的 `alt` 要寫出完整步驟與關係。
- 320px 寬不得出現橫向捲軸；讀者把字放到最大時也要能用。

### 7.4 PWA 與搜尋引擎

- 網站可以安裝成 App，靠 `manifest.webmanifest` 與瀏覽器內建的安裝功能。**不加 service worker**（避免看到舊內容），不做 APK，也不做安裝按鈕。
- sitemap 的 `lastmod` 只反映內容更新，改版面不會動到日期。
- `indexnow.yml` 在文章變動推上 `main` 後通知 Bing 等搜尋引擎。

## 8. Git 與發布

完整說明見 `CONTRIBUTING.md`。

- **小改動直推 `main`，大改動走 PR**（站長決定）。必須走 PR 的路徑只定義在 `.githooks/lib/pr-only.sh`：`assets/css/`、`assets/js/`、`authoring/`（`site.json`、`words.json`、`fonts.json` 除外，**`authoring/*.md` 也算**）、`.github/`、`.githooks/`、`CNAME`、`robots.txt`、`404.html`，以及新增、刪除或改名的根目錄頁面與 `en/`、`ja/` 頁面（含譯文）。
- 走 PR 時，`ship.sh` 會開分支、建 PR、等 `check` 與 `pr-title` 通過後自動 squash merge，最後同步本機。直推時 CI 在上線後才跑，失敗要立刻修或 `git revert`。
- commit 訊息與 PR 標題都是約定式 commit。type：`feat fix content docs style refactor perf chore ci revert`；描述 72 字內。
- **代理程式的 shell 可能沒設 `LANG`**，hook 會以位元組計算長度，中文約 24 字就被擋。執行時加上 `LANG=en_US.UTF-8`：

  ```bash
  LANG=en_US.UTF-8 CO_AUTHOR="名稱 <信箱>" PR_BODY="說明" bash authoring/ship.sh "docs: 描述"
  ```

- 新的 clone 要先啟用 hooks：`git config core.hooksPath .githooks`。
- 工作區有別人的未提交修改，或要並行處理時：`git worktree add -b <type>/<名稱> <路徑> origin/main`，在那裡改完再 `ship.sh`（功能分支上一律走 PR）。`sync.sh` 略過其他工作區佔用的分支是正常的；不要刪掉不是自己開的 worktree 或分支。
- 分支落後時用 `merge-main.py`，產物衝突會自動解決並重建。兩邊都改了同一段內容（例如 `data/articles.json`）才需要手動處理。
- GitHub 的 `enforce_admins` 必須維持 `false`，站長直推靠它。提交信箱用 GitHub noreply 位址。推送會動到 `.github/workflows/` 時，`gh` 的 token 要有 `workflow` scope。
- Dependabot 每月對 GitHub Actions 開 PR（`ci(deps): …`），CI 通過即可合併。

## 9. 完成前的驗證

| 改了什麼 | 至少做到 |
|---|---|
| 任何檔案 | `check.py` 通過；`git status` 與 `git diff --stat` 只有預期的檔案 |
| 內容 | 本機預覽該頁；三語頁面都改到；事實都有來源 |
| 樣式 | 淺色與深色、手機（375px）與桌機（1280px 以上）、字級「特大」、英文與日文頁 |
| 互動 | 上述各項，加上鍵盤操作、重新整理、切換語言、停用 JavaScript、瀏覽器主控台沒有錯誤 |
| 建置腳本 | 連跑兩次，第二次沒有變動；其他相關腳本的 `--check` 通過 |
| 發布後 | 文章用 `verify-live.py <slug>`；直推時確認 `main` 的 CI 通過 |

回報時說清楚做了什麼、驗證了什麼、哪些沒驗證。改到本文件描述的行為時，在同一次變更裡更新本文件；會變動的數字（文章數、頁數、字數）不要寫進來。

## 10. 內容與隱私守則（站長決定）

- 公開網站與 repo 都不放：感情與性傾向等私人資料、未經同意的第三人全名（例如小論文共同作者）、特殊選才申請的細節（除非站長主動要求）、私人信箱、金鑰。提交過的內容刪除後仍留在 Git 歷史。
- 原稿若含可指認未成年人或私人對象的資訊、性內容或未經同意的私密資訊，先問站長，不要照排。
- 不要用「開源工具開發者」這類站長沒採用的頭銜；職稱以 `site.json` 的 `tagline` 為準。
- 排版：全形標點，中文與英文、數字之間加半形空格，引號用「」，書名與篇名用《》〈〉。
