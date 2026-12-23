# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

賴奕帆的個人網站（https://me.asdtw.org），純靜態 HTML/CSS/JS，站台頁有繁中、英文（`en/`）、日文（`ja/`）三語，部署在 GitHub Pages（repo：`ivantw829/me-asdtw-org`，`main` 推上去即上線）。沒有 build 步驟、沒有套件管理，也沒有測試框架。中文內容與介面文字使用繁體中文（zh-Hant-TW）。

**與站長對話一律使用繁體中文（台灣用語）**，包括回覆、說明、提問與工作摘要；程式碼、指令與 commit 訊息格式照舊。

## Commands

```bash
python3 authoring/serve.py 8000    # 本機預覽（支援不帶 .html 的網址；站長本機的 .claude/launch.json 有名為 site 的同一設定，但 .claude/ 不進 git，新 clone 沒有）；不能直接開 file://，因為頁面用 fetch 讀 data/*.json
python3 authoring/check.py         # 唯一的「測試」：資料、文章規範、站內連結、sitemap。CI 與 pre-commit 都會跑
python3 authoring/build-sitemap.py # 重新產生 sitemap.xml 與 data/lastmod.json（要在 build-static.py 之後跑；pre-commit 會自動跑並 stage，check.py 以 --check 驗證，通常不用手動）
python3 authoring/build-feed.py    # 重新產生 Atom 訂閱源 feed.xml（含全文：取自文章頁 .prose 與延伸閱讀，站內網址改為完整網址；排除草稿與 18+；pre-commit 自動跑並 stage，check.py 以 --check 驗證是否最新）
python3 authoring/build-static.py # 依 authoring/site.json 把頁首頁尾寫進每頁，並把文章卡片寫進 index.html／articles.html 的 <!--lists:start-->…<!--lists:end-->，並寫入文章頁的上一篇／下一篇，以及其他 JSON 清單、events.ics 與 events/*.html（給不執行 JS 的爬蟲與檢測工具；文章、專案、倡議、時間軸的卡片標記只在這裡產生，site.js 只切換顯示；pre-commit 與 md2article 自動跑，check.py 驗證）
python3 authoring/build-fonts.py  # 依全站用字向 emfont（font.emtech.cc）切出源流明體與思源黑體子集，下載成 assets/fonts/*.woff2，寫出 authoring/fonts.json 與 assets/fonts/fonts.css；用字沒變就不連網（pre-commit 與 md2article 自動跑，check.py 以 --check 離線驗證；--rebase 重新凍結、--stats 看字數）
python3 authoring/build-srcset.py # 文章圖片響應式：寬度超過 800px 的圖另存 <檔名>-800.webp，並替 articles/*.html 的 <img> 補上 srcset／sizes（冪等；pre-commit 與 md2article 自動跑，缺小圖時才需要 cwebp；check.py 以 --check 驗證）
python3 authoring/build-og.py     # 以本機 Chrome + macOS `sips` 產生社群分享圖 1200×630（缺圖或過期時 pre-commit 會自動跑；`images/og/.manifest.json` 記錄每張圖的輸入雜湊，改標題／標籤／日期／卡片設計都會自動重產）
python3 authoring/md2article.py 原稿.md [--images 資料夾]  # Markdown＋frontmatter → 文章頁，並登錄 JSON、png/jpg 轉 webp、產分享圖、跑 check（新文章首選）；frontmatter 可加 updated／draft／adult，重跑同一份原稿即更新該篇
python3 authoring/publish-scheduled.py [--list|--dry-run]  # 排程發布：公開 publishAt 已到期的文章（GitHub Actions scheduled-publish.yml 每 15 分鐘執行並推上 main），見下方「排程發布」
python3 authoring/add-episode.py 網址 --title 標題 --summary 介紹  # Podcast 新集數：在 articles.json 登錄一筆外連卡片（分類 Podcast，不建站內頁），之後用 ship.sh 發布
python3 authoring/mark-adult.py <slug>  # 把文章標成 18+（--undo 取消），見下方「成人文章」
bash authoring/publish.sh 原稿.md [圖片資料夾]  # 發文一條龍：md2article → 本機預覽（按 Enter 確認）→ ship → 驗證線上 meta（需要互動；代理程式改用 md2article.py，預覽確認後再跑 ship.sh）
python3 authoring/verify-live.py <slug>  # 等線上頁面出現並檢查 canonical／og／分享圖
bash authoring/ship.sh [--pr] "type(scope): 描述"  # 一鍵發布：在 main 上時，小改動直接 commit＋push main；動到 PR 限定檔案（或加 --pr、或在功能分支上）則分支→PR→等 CI→auto squash merge→同步本機（環境變數 CO_AUTHOR、PR_BODY）。注意：它會 git add -A，執行前先看 git status（工作區有站長未提交的修改時，改在 `git worktree add -b <type>/<名稱> <路徑> origin/main` 開的工作區做再 ship）。結尾的 sync 會略過其他工作區佔用的分支並列出來，屬正常
bash authoring/sync.sh             # 本機與 GitHub 對齊：prune、main 快轉、刪已合併的本機分支
bash authoring/setup-github.sh     # 一次性：squash only、auto-merge、保護 main（已套用）
```

`check.py` 沒有「只跑單一檢查」的選項；它是單一腳本，錯誤會列出所有問題後以非 0 結束。

`md2article.py` 與各 build 腳本會改寫大量產物（例如字型子集一變，約 50 個 HTML 的 `?v=` 都會跟著變），試跑新功能時先開 `git worktree add --detach <暫存路徑> HEAD`、在那裡測完再刪掉，不要在主資料夾試跑後才還原。

## 架構（需要跨檔案才看得懂的部分）

**共用外框是建置產物。** 主導覽（`nav`，含 `children` 群組子頁關聯；輸出成緊接在頁首後面的 `<nav class="ballot">`）、頁面群組次導覽（`subnavs`）、多欄頁尾網站地圖（`footerNav`）、頁尾社群連結（`links`）、友站（`friends`）與頁尾聲明都在 `authoring/site.json`；`build-static.py` 把每個根目錄頁面、`en/*.html`、`ja/*.html` 與 `articles/*.html` 的 `<header data-site-header>…</header>`、`<nav data-site-subnav …>…</nav>`（僅群組頁）、`<footer data-site-footer>…</footer>` 整個元素重寫成一行靜態 HTML（依頁面位置用相對路徑，`404.html` 用 `/` 開頭；主導覽精確命中標 `aria-current="page"`、子頁或文章內頁標 `.is-section`，次導覽精確命中標 `aria-current="page"`），不要手改這三個元素。新頁面或範本只要放空的掛載點，commit 時會被填入。`site.js` 只負責互動：顯示設定、把頁尾 `[data-year]` 換成今年、各列表篩選／關鍵字搜尋、行程月曆、目錄標示、簡介複製；`giscus`、成年確認記憶天數（`ageGate`）仍在 `site.js` 最上方的 `SITE` 物件。`site.js` 用自己的 `<script src>` 位置推算站台根目錄 `BASE`，JS 產生的站內連結請沿用它；`404.html` 也載入 `site.js`，由 `data-404-suggest` 掛載點依網址猜文章。

**對外網址不帶 `.html`**（2026-12-09 站長決定）。檔名仍是 `*.html`，GitHub Pages 會把 `/about` 對到 `about.html`，舊的 `.html` 網址照樣能開。HTML 裡的站內連結、canonical、og:url、ld+json、sitemap 都寫不帶副檔名的形式（首頁用 `./` 或 `../`），`check.py` 會擋 `.html`。`authoring/site.json` 與 `data/*.json` 的站內 `path` 仍寫檔名，輸出時由 `authoring/siteurl.py` 與 `site.js` 的 `clean()` 轉換（兩邊規則要一致）；`authoring/pages.json` 的 `path` 是對外網址、`file` 是檔名。例外：`feed.xml` 的 `<id>` 沿用 `.html` 舊格式，改了訂閱器會把舊文當新文。

**列表由 JSON 驅動並靜態預渲染。** `data/articles.json`（文章清單，首頁最新 3 篇與 `articles.html` 的分類篩選、即時關鍵字搜尋、標籤選單都讀它；`draft: true` 會隱藏）、`data/timeline.json`（`timeline.html`，依年份分組；選填 `url` 會把標題變成連結）、`data/projects.json`（`projects.html` 專案與作品集，三類：開源工具／社群與機器人／網站建置）、`data/advocacy.json`（`advocacy.html` 倡議議題追蹤，三階段：附議進行中／政策研商／持續倡議）、`data/events.json`（`events.html` 公開行程，見下方）皆由 `build-static.py` 預先寫進各頁的 `<!--lists:start-->…<!--lists:end-->`，篩選表單寫進 `data-chooser` 的 `<!--filter:start-->…<!--filter:end-->`，確保無 JS 環境與 Freego 掃描皆能看到 100% 完整內容，再由 `site.js` 漸進增強篩選互動。**文章、專案、倡議、時間軸的清單不再由 JS 重畫**（2026-12-09 重構）：`build-static.py` 在每個項目寫上 `data-category`（中文分類／狀態值），文章卡片另有 `data-tags`（以 `|` 分隔）與 `data-search`（畫面上沒有、但要搜尋得到的文字），`site.js` 的 `listFilter()` 只對既有節點切換 `hidden`（同組全部被篩掉時連 `data-group` 一起藏）（`style.css` 有 `[hidden] { display: none !important; }`，勿移除），不抓這四份資料 JSON，所以改卡片只要改 `build-static.py` 一處。行程頁由 JS 把既有的 `<li class="ev">` 搬成「近期／已結束」兩組並畫出月曆，卡片本身不重畫；只有 `404.html` 的文章建議（抓 `data/articles.json`，只列標題連結）由 JS 產生內容。文章頁本身是手寫的 HTML，上一篇／下一篇由 `build-static.py` 依檔名比對 JSON 寫進 `data-article-nav` 元素（不靠 JS；沒有可連的文章時是空的 `<div>`，不要改回空的 `<nav>`，Freego 會判不通過）。有 `externalUrl` 的項目（Podcast 集數，另有 `externalSite` 顯示節目名）是外連卡片：不得有 `articles/<slug>.html`，也不進 sitemap、feed、分享圖與上一篇／下一篇。選填 `customOg: true` 表示分享圖自備，`build-og.py` 不會產生或覆蓋。

**公開行程是整套由 `data/events.json` 產生的。** `build-static.py` 依它寫出 `events.html` 的清單、行事曆訂閱檔 `events.ics`，以及整個 `events/<slug>.html`；這些單場頁不要手改，從 JSON 移除活動時頁面也會被刪除。`build-og.py` 產生 `images/og/events/<slug>.jpg`，`build-sitemap.py` 收錄單場頁。`status` 與 `category` 是固定清單（`check.py` 的 `EVENT_STATUSES`、`EVENT_CATEGORIES`）。事後沒去的行程不要刪（單場頁網址會 404），改 `status: "未出席"`，可加選填的 `absentNote`（原因，可翻譯）；這時不顯示 `meetupNote`，`events.ics` 標為不佔用時間。行程項目的標記只在 `build-static.py`（`event_item()`）；`site.js` 讀它的 `data-start`／`data-end`／`data-status`／`data-title`。**單場頁的整個 `<head>` 寫死在 `build-static.py` 的 `event_page()`**，改字型、favicon 或共用 meta 時，只改根目錄頁面與文章範本會漏掉它。

**文章圖片有兩個尺寸。** 原圖最寬 1600px；`build-srcset.py` 會替寬度超過 800px 的圖產生 `<檔名>-800.webp`，並在 `<img>` 加上 `srcset`／`sizes`（`sizes` 的數值對應 `style.css` 的內文欄寬 `.prose` 39em 與封面 52rem，改版面寬度時要一起改腳本裡的 `SIZES`）。寫文章或範本時只要寫一般的 `<img src width height>`，不要手寫 `srcset`；`-800.webp` 是產物，不要手動編輯或在文章裡直接引用。`feed.xml` 會拿掉 `srcset`（相對網址在訂閱器裡無法解析）。

**文章頁是範本產物，不是自由排版。** 新文章用 `authoring/md2article.py` 從 Markdown 產生（套 `authoring/article-template.html`，所以改範本後舊文章不會自動更新）；也可手動複製範本，規範在 `authoring/DESIGN-SPEC.md`，給 AI 的提示詞在 `authoring/AI-PROMPT.md`。`check.py` 會強制：不得有 `style=`／`<style>`、`<script>` 恰好 2 個、恰好一個 `<h1>`、`<img>` 必須有 `alt`、不得殘留 `{{…}}`、`data-slug` 與檔名及 JSON 一致、每個 `articles/*.html` 都要登錄在 JSON。`articles.json` 每篇必填 `category`（主標籤／分類：`心得分享`／`技術教學`／`Podcast`，`ARTICLE_CATEGORIES` 在 `check.py` 與 `md2article.py` 各定義一份，改分類要兩邊同步；articles 頁篩選列與卡片只顯示它）；`tags` 是 1～3 個副標籤，出現在文章頁（點了會到 `articles.html?tag=…` 列出同標籤的所有文章）、文章列表的標籤選單與 meta，不放進分類篩選。**新增文章選副標籤前，必須先讀 `data/articles.json` 現有的 tags，意思相同或相近的一律沿用既有用詞，不要另造新詞**（因為多數標籤只有一篇，沿用才會讓副標籤頁有東西可看），另有選填的 `moved`（見下方「搜尋引擎最佳化」）、`updated`（頁面顯示「更新」日期、ld+json `dateModified` 與 sitemap `lastmod` 用它）、`draft`（頁面 noindex，`check.py` 驗證）、`adult`。時間軸的 `category` 只能是固定六類（社會倡議／政策參與／社會服務／研習／研究／組織參與，定義在 `check.py` 的 `CATEGORIES`，改分類要同步改 `check.py` 與 `site.js` 篩選排序）。

**網域以 `CNAME`（`me.asdtw.org`）為唯一來源，但 HTML 裡有大量寫死的完整網址。** `build-sitemap.py` 與 `check.py` 都讀 `CNAME`；`robots.txt` 的 Sitemap 行、每頁的 `canonical`／`og:url`／`og:image`／`twitter:image`、文章範本與 JSON-LD 則是寫死的，換網域時要全站取代，`check.py` 會逐頁驗證它們與 `CNAME` 一致。

**新增一個站台頁面（非文章）要動 3 處，漏了 `check.py` 或 CI 會失敗：** ① 新頁面本身：空的 `<header data-site-header></header>`／`<footer data-site-footer></footer>` 掛載點，以及完整的 canonical／og／twitter meta（複製既有頁面，`og:image` 指向 `images/og/<頁面>.jpg`），以及 `<head>` 裡 Atom 訂閱源的 `<link rel="alternate" …>`（逐字照抄，`check.py` 會比對）、PWA 的 `<link rel="manifest" href="/manifest.webmanifest">`（同樣逐字照抄、`check.py` 會比對）與字型樣式表 `assets/fonts/fonts.css` 的 `<link>`（日文頁改用 Google Fonts 的連結，照既有日文頁寫）；② `authoring/pages.json` 加一筆（`path`、`priority`、影響 lastmod 的檔案、分享圖設定）——`build-og.py`、`build-sitemap.py`、`check.py` 都讀它，`check.py` 也會抓出沒登錄的根目錄 HTML；③ 若要出現在導覽，加到 `authoring/site.json` 的 `nav`。

**站台樣式只有一個 `assets/css/style.css`。** （`assets/css/giscus-light.css`、`giscus-dark.css` 是留言區的配色，由 giscus 的 iframe 從線上站載入，只換色票，主要色票由 `check.py` 比對；本機預覽是 http，iframe 讀不到，所以改用 giscus 內建主題，要上線後才看得到效果。）淺色/深色用 CSS 變數；深色變數有兩份（`[data-theme="dark"]` 與 `prefers-color-scheme: dark` 且非 `data-theme="light"`），改色票要兩處一起改。視覺概念是「公報」（2026-12-22 改版，取代同日的「舉牌」；舊設計保留在 `archive/placard` 分支）：照臺灣選舉公報的體例，外粗內細的版框、細格線、黑底欄名、直排標題、由右讀到左，圈選章蓋在目前所在或已選取的那一格。識別色只有四個，取自角色設定圖：奶白 `--paper`、黃 `--hl`／`--photo`、青綠 `--teal`、墨黑 `--ink`（站長確認主題色不是粉色，也不要大面積的紅）。版面切換一律用容器查詢 `@container page`（rem），讀者把字放大時會自動換成較窄的排法；70rem 以上中文與日文才直排，英文頁一律橫排。讀者可在頁首「顯示」改明暗、字級、內文字體、標題方向，存在 `localStorage` 的 `theme`／`size`／`face`／`dir`，對應 `<html data-*>`。**標題的換行點與直排數字由 `authoring/wrap.py` 處理**：`build-static.py` 在標題插入 `<wbr>` 與 `<span class="tcy|up">`，斷詞記在 `authoring/words.json`（產物，新標題用 Node 補上；斷得不好就改 `wrap.py` 的 `KEEP`），比對或輸出純文字時先用 `wrap.strip()`。文章目錄由 `build-static.py` 寫進 `data-article-toc`，是預設收合的 `<details data-fold>`，`site.js` 標目前段落並在 70rem 以上展開；行程月曆由 `site.js` 包進同樣的 `<details data-fold>`，44.3rem 以上展開。兩者共用 `foldNarrow()`，只在跨過斷點時開合，不蓋掉讀者自己的選擇，斷點要和 `style.css` 的容器查詢一致。列印樣式在 `style.css` 最後的 `@media print`：深色模式也印成白底黑字，只留內文、網站名稱、立場聲明與授權，參考資料會印出網址。色票與元件規格的數值另外**手動複製**在 `authoring/DESIGN-SPEC.md`（文章用）與 `authoring/STYLE-PROMPT.md`（給 AI 的整站風格提示詞）裡，`check.py` 會驗證主要色票（淺色與深色）在這兩份的色票表裡與 `style.css` 一致，並檢查兩份深色變數互相一致；元件規格（字級、圓角等）仍需手動同步。

**社群分享（OG/Twitter Card/JSON-LD）。** 每頁 `<head>` 都有完整 meta，由 `check.py` 強制（canonical 與 og:url 一致、og:description 等於 description、分享圖存在且為 1200×630、文章的 title／summary／date／tags 與 `data/articles.json` 逐字一致、ld+json 為合法 JSON）。分享圖是產物：`authoring/og/card.html` 範本 + `build-og.py` 無頭 Chrome 截圖，改文章標題／標籤後不必手動處理：`build-og.py` 以 `.manifest.json` 偵測過期並重產（需 Chrome）。

**多語（繁中／English／日本語，2026-12-09 站長決定）。** 中文在根目錄，英文 `en/<同檔名>.html`、日文 `ja/<同檔名>.html`；11 個站台頁三語都要有（`check.py` 檢查），單場行程（`events/*`）、`404.html`、`feed.xml`、`events.ics` 只有中文；文章（`articles/*`）原則上只有中文，個別文章可以有譯文頁（見下方「文章譯文」）。外語頁本文是手寫翻譯（改了中文頁要同步改兩個外語頁），頁首頁尾、語言切換器（頁首右側的 `<nav class="lang-switch">`，直接列出另外兩種語言）、`<head>` 的 `<!--hreflang:start-->…<!--hreflang:end-->` 與清單都由 `build-static.py` 依語言產生。**介面字串的唯一來源是 `data/i18n.json`**（`build-static.py` 透過 `authoring/i18n.py` 讀、`site.js` 用 fetch 讀；三語鍵集合必須相同，`labels` 是固定分類／狀態中文值的譯名，JSON 裡的 `category`/`status` 仍存中文）。`authoring/site.json` 的文字可寫成 `{"zh-Hant-TW":…,"en":…,"ja":…}`，只寫字串就是中文（外語頁會包 `lang="zh-Hant-TW"`）。資料 JSON 每筆可加選填 `"i18n": {"en": {…}, "ja": {…}}`（可翻欄位見 `authoring/i18n.py` 的 `TRANSLATABLE`；陣列欄位要等長，`links` 是與 `links` 對齊的標籤陣列、不翻填 `null`），沒翻譯的就顯示中文並標 `lang`（WCAG 3.1.2）。外語頁連到只有中文的文章／行程時，連結要有 `hreflang="zh-Hant-TW"` 與可見的「(in Chinese)／（中国語）」提示（`check.py` 擋缺 hreflang 的）。日文頁的字型整組來自 Google Fonts（Noto Serif JP、Noto Serif TC、Noto Sans JP，emfont 沒有 Noto JP），不載入 `assets/fonts/fonts.css`，`style.css` 用 `:root:lang(ja)` 換字型變數。新增外語頁時，`pages.json` 也要登錄（`og` 加 `"lang"`，分享圖放 `images/og/<lang>/`）。**沒有譯文頁的文章，外語版的文章卡片（首頁最新文章與文章列表）標題與簡介維持中文**（2026-12-09 站長決定），包 `lang="zh-Hant-TW"` 並附「(in Chinese)／（中国語）」提示；這時 `data/articles.json` 的 `i18n` 標題與摘要譯文不顯示，只放進卡片的 `data-search` 供外語讀者搜尋。新文章仍可在原稿 frontmatter 加 `title_en`／`summary_en`／`title_ja`／`summary_ja`（用途同上）；人名「賴奕帆」不自行羅馬拼音。

**文章譯文（2026-12-23）。** 譯文頁是 `en/articles/<slug>.html`、`ja/articles/<slug>.html`，**檔案存在就算有翻譯**（`authoring/siteurl.py` 的 `article_exists()`、`locale_article_pages()`），不必另外登錄；可以只翻其中一種語言。新增步驟：① 複製既有的譯文頁改寫（相對路徑多一層 `../../`，日文頁的字型用 Google Fonts）；② 在 `data/articles.json` 該篇的 `i18n.<語言>` 填 `title`、`summary`、`tags`（與中文 `tags` 等長），頁面的標題、摘要與 meta 要逐字相同；③ 跑 `build-srcset.py`、`build-static.py`、`build-sitemap.py`、`build-fonts.py`、`build-og.py`、`build-assets.py`（pre-commit 也會跑）。之後語言切換、hreflang、外語版卡片與時間軸的連結、上一篇／下一篇、目錄、sitemap 與分享圖（`images/og/<語言>/articles/<slug>.jpg`）都會自動接上。`check.py` 要求譯文的段落與圖片結構和中文版相同，所以**改了中文文章要同步改譯文**；草稿、18+ 與外連文章不能有譯文頁，外語頁手寫的連結若指向已有譯文的中文文章也會報錯。留言區與中文版共用同一串（giscus 的 term 固定為 `articles/<slug>`）。`feed.xml` 只收中文版。已知限制：`site.js` 替溢出的表格與程式碼加的無障礙名稱仍是中文，翻譯含寬表格或程式碼的文章前要先處理。**要翻譯文章時一律做這種獨立頁面，不要把譯文和中文放在同一頁，也不要再用 `[[語言：…]]` 區塊。** `macbook-lock-broken-keys` 的同頁英文版是舊例，不要仿照。

**切換語言保留狀態（2026-12-11 站長要求）。** 切換語言時要保留篩選、展開狀態與閱讀位置，不可跳回頁首。做法：所有篩選狀態一律寫進網址查詢字串（`replaceState`，不新增瀏覽紀錄）：文章 `?category`／`?tag`／`?q`；作品、倡議、時間軸 `?category`（`listFilter()`）；行程 `?status`／`?date`／`?month`／`?past`／`?cal`（手機展開月曆；帶 `?date` 或 `?month` 也會展開）。帶 `data-fold` 的 `<details>` 依螢幕寬度開合，不列入切換語言時記住的展開狀態。`site.js` 的 `syncLangLinks()` 讓語言連結的 href 隨時帶上目前的查詢字串，**新增會改網址的篩選時，要經 `setQuery()`（或在 `replaceState` 後呼叫 `syncLangLinks()`），並在載入時讀回**。閱讀位置由 `site.js` 在點擊時記進 `sessionStorage`（`langScroll`），新語言頁以區塊類型序列（h2、p、li、tr…）做最長共同子序列對齊（`alignIndex()`）後對回同一個區塊，所以某一語言多一段說明（例如外語首頁的「文章多為中文」）不影響其他區塊；三語頁面的區塊結構仍應盡量一致。對不上時退回帶 `id` 的元素，再退回捲動比例。用鍵盤切換時焦點回到新頁的語言切換（回到原語言的那個連結，`.is-kbd-focus` 顯示焦點框）。

**排程發布。** 原稿 frontmatter 寫 `publish: YYYY-MM-DD HH:MM`（台灣時間），`md2article.py` 會在 `data/articles.json` 同時寫入 `draft: true` 與 `publishAt`（`YYYY-MM-DDTHH:MM+08:00`），所以到期前沿用草稿的所有排除邏輯（頁面上線但 noindex）；`date` 必須等於公開日（`check.py` 驗證），公開時分享圖才不必重產（CI 沒有 Chrome）。`.github/workflows/scheduled-publish.yml` 每 15 分鐘跑 `publish-scheduled.py`：到期就移除這兩個欄位、把文章頁 robots 改回可索引、重建列表／sitemap／feed、跑 `check.py`，再以 repo secret `PUBLISH_TOKEN`（站長的 fine-grained PAT，Contents 讀寫）推上 `main`。用 PAT 是因為 `main` 受保護，而且 `GITHUB_TOKEN` 推的 commit 不會觸發 CI 與 IndexNow。publish 時間已過時重跑原稿就是一般發布。`check.py` 不因「已到期但還沒公開」報錯，讓檢查結果不隨時間改變。

**成人文章（18+）閘門。** `data/articles.json` 的 `adult: true` ⇄ 文章 `<article data-age-gate>` ⇄ CSS 預設隱藏（fail-closed，`.age-ok` 才顯示）⇄ `site.js` 的 `<dialog>` 彈窗，四者必須一致；一律用 `python3 authoring/mark-adult.py <slug>`（`--undo` 取消）套用，`check.py` 驗證（noindex、rating/RTA、通用分享圖 `images/og/adult.jpg`、不在 sitemap）。這只是自我聲明，不是年齡驗證，不要宣稱它具法律效力。瀏覽器在沒有使用者互動前會讓 Esc 關閉 `<dialog>`，所以 `close` 事件會重新打開它，勿移除。

**可安裝成 App（PWA，2026-12-13 站長決定）。** 根目錄的 `manifest.webmanifest` 讓手機與電腦的瀏覽器可以「安裝」或「加到主畫面」，App 打開的就是線上網站，所以內容更新不必重新發布 App。每頁 `<head>` 都要有 `<link rel="manifest" href="/manifest.webmanifest">`（`build-static.py` 的 `event_page()` 與文章範本已內建），圖示是 `assets/img/icon-{192,512}.png` 與留出安全區的 `icon-maskable-{192,512}.png`，`check.py` 驗證 manifest 欄位、圖示尺寸與每頁的連結。刻意不加 service worker，避免訪客看到快取的舊內容；若日後要上 Google Play（TWA），另需 `.well-known/assetlinks.json`（`.nojekyll` 已讓 GitHub Pages 提供這個資料夾）。

**深淺色不閃爍**靠的是 `<head>` 裡那段讀 `localStorage` 的內嵌 script，勿移除。唯一來源是 `build-static.py` 的 `HEAD_SCRIPT`（`check.py` 逐頁比對）；它也套用字級、字體、標題方向，並在 `<html>` 加上 `data-js`，沒有 JavaScript 時篩選表單與顯示設定才會隱藏。頁首頁尾是靜態 HTML，不要加回 `<link rel="expect" … blocking="render">`。

**快取版本碼。** GitHub Pages 的 CSS/JS 快取 10 分鐘，所以每頁引用 `style.css`、`site.js`、`assets/fonts/fonts.css` 時都帶內容雜湊 `?v=xxxxxxxx`（`authoring/build-assets.py` 產生，pre-commit 與 `md2article.py` 自動執行並 stage；`check.py` 驗證每頁都是最新版本碼）。改了 CSS 或 JS 後，全部 HTML 會各有一行版本碼 diff，屬預期；新頁面請照既有頁面寫引用即可，版本碼會被自動補上。與別人同時改到 HTML 的 PR 容易衝突，重新套用即可。

**字型由 emfont 依全站用字切子集，日文頁維持 Google Fonts**（2026-12-09 站長決定）。Google Fonts 的中文字型首次造訪要下載數 MB；全站只用到約 1,700 個字，請 [emfont](https://font.emtech.cc) 只切這些字：源流明體 500／700／900，加上讀者把內文改成黑體時才會下載的思源黑體 400／700，整站只下載一次。**字型檔放在本站**（2026-12-17 站長決定）：emfont 只在建置時用來切子集，切好的檔案下載成 `assets/fonts/<字重>-<base|article|extra>-<內容雜湊>.woff2` 進 repo（不再被引用的舊檔腳本會自動刪除，`check.py` 驗證檔案存在、雜湊相符、沒有多餘檔案），因為它的 CDN 曾把錯誤頁快取在帶本站 `Origin` 的請求上。`authoring/fonts.json` 記錄每個字重的用字、來源網址與檔名，`assets/fonts/fonts.css` 是由它產生的 `@font-face`。數字用的 `zevhei-digits.woff2`（ZevHei TC，只含數字與日期符號）是手動切好的固定檔，由 `style.css` 直接宣告；各字型授權見 `assets/fonts/OFL.txt`。`build-fonts.py` 依 `style.css` 裡宣告 `font-family`／`font-weight` 的規則推導每段文字用到哪個字重（寧可多算；靠 `--ming`、`--sans`、`--text`、`--num`、`--wt` 這幾個名字判斷），JS 才顯示的字（`data/i18n.json`、`site.js` 的中文字串）每個字重都收。除了讀者改成黑體，樣式不要直接用 `--sans`，免得每位訪客多下載一份。子集分三層：`base` 是站台頁與單場行程頁凍結的用字（網址不變，訪客快取一直有效），`article` 是凍結當時只有文章頁用到的字，`extra` 是之後新出現的字；後兩層帶 `unicode-range`，頁面用不到就不會下載，所以只看站台頁的訪客不必下載文章專用的字。`base` 與 `article` 只在 `--rebase` 時重新分配；`extra` 超過 150 字時腳本會提示跑 `--rebase`，那會讓所有訪客重新下載一次字型，不要常做。新文章出現新字時 pre-commit 會連到 emfont 補 `extra`；連不上時 `check.py` 會擋，急著發布可用 `ALLOW_STALE_FONTS=1`（缺的字以系統字型顯示）。`assets/fonts/` 不在 PR 限定路徑內，所以發文可以直推。emfont 的整套引入模式（`/css/<字型>`）每個字重各 262 個切片，比 Google 還重，不要用。`authoring/og/card.html`（分享圖截圖用）用 Google Fonts。新字重只要寫在 `style.css`，重跑 `build-fonts.py` 就會納入。

**無障礙（目標 WCAG 2.1 AA；台灣的檢測工具 Freego 以停用 JavaScript 的方式掃描線上站）。**

- `check.py` 逐頁強制：`<html lang>` 符合語言目錄（根目錄 `zh-Hant-TW`、`en/`、`ja/`）、`<a class="skip" href="#main">` 與 `<main id="main">`、恰好一個 `<h1>` 且標題不往下跳級、多個 `<nav>` 各有不重複的名稱、`<img>` 有 `alt`（空字串須加 `aria-hidden="true"` 或 `role="presentation"`）、表單欄位有標籤、按鈕有文字或 `aria-label`、`<th>` 有 `scope`。
- 靜態 HTML 不能有空的 `<nav>`（Freego `HM1240102C`）。
- `:focus-visible` 用墨黑框（`--ring`）外加黃色光環（`--halo`），不要只留黃色，淺色底上對比不足。
- JS 重畫的篩選結果用 `site.js` 的 `announce()` 報讀；會移除目前焦點按鈕的操作，要把焦點移回「全部」。
- 文章表格由 `site.js` 包進 `.table-wrap` 捲動（沒有 JS 時退回 CSS 的 `display: block`），實際溢出的表格與 `pre` 才加 `tabindex`。表格標題在 Markdown 用 `[[表格標題：…]]`。
- 流程圖、架構圖的 `alt` 要寫出完整步驟與關係，不能只寫圖名。

**錯誤狀態與無 JS 後備。** GitHub Pages 只能自訂 `404.html`。資料載入失敗一律走 `site.js` 的 `renderError`（附重試，`file://` 才顯示預覽提示）。各列表頁的無 JS 後備是 `build-static.py` 寫入的靜態清單（`check.py` 以 `--check` 驗證是否最新）；只有 `404.html` 靠 `<noscript>`，沒有自動檢查，改版時勿移除。

**搜尋引擎最佳化（2026-12-22 站長決定）。**

- **sitemap 的 `lastmod` 只反映內容更新。** `data/lastmod.json` 記錄每個站台頁與單場行程的內容雜湊（標題、摘要、ld+json、`<main>` 的文字、連結、圖片）與日期，雜湊變了才改成今天；改 CSS、版本碼、頁首頁尾不會動到日期。這是產物，不要手改。文章仍用 `updated`／`date`。
- **不開放大眾參加的個人行程**（面試、放榜）在 `data/events.json` 加 `"noindex": true`：單場頁照常可分享，但 noindex、不進 sitemap、不輸出 `Event` 結構化資料（Google 要求活動開放大眾參加）。
- **搬到別的網站的文章**：該筆除了 `externalUrl` 再加 `"moved": true`，`build-static.py` 會在舊網址 `articles/<slug>.html` 產生轉址頁（0 秒 meta refresh 加 canonical；GitHub Pages 不能設 301）。要列出文章頁時用 `authoring/siteurl.py` 的 `article_pages()`，它會排除轉址頁，不要直接 glob。
- **第一屏主圖不延遲載入**：`build-srcset.py` 會替文章第一張圖（前面不到 300 字時；英文頁以字母計，門檻是三倍）拿掉 `loading="lazy"` 並加 `fetchpriority="high"`。
- 三語 `about.html` 的頭像在手機版隱藏，保留 `loading="lazy"` 才不會白白下載。這三頁有 `ProfilePage` 結構化資料，`Person` 內容與同語言首頁一致，改社群連結時兩邊都要改（`check.py` 會比對）。

**搜尋引擎擁有權驗證：** `index.html` 的 `<meta name="msvalidate.01" …>` 是 Bing Webmaster Tools 的網站驗證，必須永久保留，改版或改首頁 `<head>` 時不可移除。

**IndexNow（Bing 等）。** 根目錄的 `<32 位十六進位>.txt` 是公開的 IndexNow 金鑰檔（內容等於檔名，`check.py` 驗證恰好一個），不是祕密，不要刪。`.github/workflows/indexnow.yml` 在 `articles/*.html` 變動合併到 `main` 時執行 `authoring/indexnow.py`：等頁面上線後送出，排除草稿與 18+ 文章。

## 工作流程（完整版見 CONTRIBUTING.md）

- **小改動直推 `main`，大改動走 PR**（2026-12-07 站長決定，因為每次走 PR 太慢）。哪些檔案必須走 PR 定義在 `.githooks/lib/pr-only.sh`（`assets/css/`、`assets/js/`、`authoring/`（`site.json` 與產物 `words.json`、`fonts.json` 除外）、`.github/`、`.githooks/`、`CNAME`、`robots.txt`、`404.html`、新增或刪除根目錄頁面與 `en/`、`ja/` 外語頁），pre-commit、pre-push 與 `ship.sh` 共用；文章、`data/*.json`、圖片、`authoring/site.json` 等可直推。日常一律用 `authoring/ship.sh`，它會自動判斷。直推時本機 pre-commit 照跑 `check.py`，push 後 CI 在 `main` 上再跑一次（但那時已上線，失敗要立刻修）。
- GitHub 端 `main` 受保護（已套用）：非管理員只能經 PR、CI（`check`、`pr-title`）通過後 squash merge；`enforce_admins` 為 false，站長直推靠的就是這點，不要改成 true。repo 只允許 squash、啟用 auto-merge、合併後自動刪分支。commit 訊息（直推）與 PR 標題（squash 後即 `main` 上的 commit 訊息）都必須是約定式 commit：`type(scope): 描述`，type 為 `feat fix content docs style refactor perf chore ci revert`。分支前綴對應 type（如 `content/…`）。
- 本機 hooks 在 `.githooks/`，**每個 clone 要自己啟用**：`git config core.hooksPath .githooks`。commit-msg 檢查約定式 commit 格式（描述限 72 字；但 Claude Code 的 shell 沒設 `LANG`，`grep` 以位元組計算，中文一字 3 位元組，描述實際只能寫約 24 個中文字，超過會被擋；CI 的 `pr-title` 不限長度）；pre-commit 在 `main` 上只擋 PR 限定檔案、自動重建並 stage `sitemap.xml`、補缺少或過期的分享圖（需 Chrome，沒有需要時不會啟動）、再執行 `check.py`；pre-push 推 `main` 時同樣擋 PR 限定檔案（緊急用 `ALLOW_MAIN_COMMIT=1` / `ALLOW_MAIN_PUSH=1`）。
- 提交信箱使用 GitHub noreply 位址（repo local config）。推送會動到 `.github/workflows/` 時，`gh` 的 token 需要 `workflow` scope。
- Dependabot 每月只對 GitHub Actions 開 PR，標題前綴固定為 `ci(deps):` 才能通過 `pr-title` 檢查；CI 在 PR 上用新版本實際執行，所以通過即可直接合併。
- 多個工作區／分支並行時，產物檔案（各頁 `?v=` 版本碼、`sitemap.xml`、`data/lastmod.json`、`feed.xml`、`events.ics`、`events/*.html`、`images/og/.manifest.json`、`authoring/fonts.json`、`authoring/words.json`、`assets/fonts/fonts.css`）會互相衝突。`ship.sh` 推送前與等待 CI 期間（分支落後 `main`）會呼叫 `authoring/merge-main.py`：把 `origin/main` 併入並自動解決這類衝突、重建產物；只有真正的內容衝突（例如兩邊都改 `data/articles.json` 同一處）才中止並列出檔案，需手動處理。手動開 PR 時可自己跑 `python3 authoring/merge-main.py`。

## 內容守則（來自站長的明確決定）

- 不要編造經歷細節（角色、日期、標題、成員數等）；沒有提供就留空或詢問。
- 公開網站不放：感情與性傾向等私人資料、未經同意的第三人全名（例如小論文共同作者）、特殊選才申請的細節（除非站長主動要求）。
- 站長發言的聲明「個人發言僅代表個人立場，與所屬團體無關」固定顯示在頁尾，不要移除。
- 排版：全形標點，中文與英數之間加半形空格，引號用「」。
