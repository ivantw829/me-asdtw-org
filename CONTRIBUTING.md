# 工作流程

這份文件說明 Git 流程與發文步驟。架構、產物對照表與給程式代理的規則見 [CLAUDE.md](CLAUDE.md)。

這是單人維護的個人網站，採 **trunk-based development**：`main` 永遠可部署（推到 `main` 就會自動上線到 me.asdtw.org）。

- **小改動直接推 `main`**：文章、經歷、`data/*.json`、圖片、`authoring/site.json`、文字修改。本機 pre-commit 會先跑 `check.py`，推上去後 CI 會在 `main` 上再檢查一次。
- **大改動走 PR**：`assets/css/`、`assets/js/`、`authoring/`（`site.json` 與產物 `words.json`、`fonts.json` 除外）、`.github/`、`.githooks/`、`CNAME`、`robots.txt`、`404.html`、新增或刪除根目錄頁面與 `en/`、`ja/` 頁面（含文章譯文）。這些一壞就影響全站，先在短命分支經 CI 檢查後再 squash merge。清單定義在 `.githooks/lib/pr-only.sh`，本機 hook 會擋。

`authoring/ship.sh` 會自動判斷該走哪一種。

```
main ──●────────●────────●──   （受保護，每個點都可部署）
        \      /  \      /
         feat/…     content/…   （短命分支，合併後自動刪除）
```

## 1. 分支

| 前綴 | 用途 | 範例 |
|---|---|---|
| `content/` | 新文章、經歷、文字修改 | `content/climate-march-essay` |
| `feat/` | 新功能或新頁面 | `feat/timeline-filter` |
| `fix/` | 錯誤修正 | `fix/mobile-nav-wrap` |
| `style/` `refactor/` | 外觀、重構（不改行為） | `style/hero-spacing` |
| `docs/` `chore/` `ci/` | 文件、雜項、自動化 | `chore/update-sitemap` |

- 大改動才需要分支。從最新的 `main` 開分支，**存活不超過幾天**。
- 在 `main` 上提交或推送 PR 限定檔案會被本機 hook 擋下。
- 分支名只用小寫英數與連字號。

## 2. Commit 訊息（約定式 commit）

```
type(scope): 描述
```

- **type**：`feat` `fix` `content` `docs` `style` `refactor` `perf` `chore` `ci` `revert`
- **scope**（選填）：`article` `timeline` `home` `sponsor` `design` `seo` `data` `authoring`
- 描述 72 字內、不加句號，說明「為什麼」比「改了什麼」重要。
- 破壞性變更（例如改 `data/*.json` 結構）在 type 後加 `!`：`feat(data)!: …`。

```
content(article): 新增〈為氣候而走〉心得
fix(timeline): 修正 2025 同志遊行日期
style(home): 調整科技樹手機版間距
```

本機已設 `commit-msg` hook 檢查格式；`.gitmessage` 是提示範本。

## 3. 日常流程

### 一鍵發布（建議）

改好檔案後一行發布：

```bash
bash authoring/ship.sh "content(article): 新增〈標題〉"
```

- 在 `main` 上執行、而且只有小改動：快轉到最新 `main` → commit（hook 跑檢查）→ 直接推送 `main`，約 1 分鐘上線。快轉或推送失敗時自動改走 PR。
- 動到 PR 限定檔案、加了 `--pr`（`bash authoring/ship.sh --pr "…"`），或在功能分支上執行：開分支 → commit → push → 開 PR → 等 CI → 自動 squash merge → 同步本機。
- CI 通過後由 GitHub 自動合併（repo 已啟用 auto-merge），合併後自動刪遠端分支、同步本機並清掉本機舊分支。
- 提交時 pre-commit 會**自動重建所有產物**（清單、feed、sitemap、字型子集、版本碼、分享圖）並跑 `check.py`，不需要手動跑建置腳本。
- commit 描述有中文時，終端機要是 UTF-8 語系，否則 hook 會以位元組計算長度而誤擋；在指令前加 `LANG=en_US.UTF-8` 即可。

### 手動流程

小改動：在 `main` 上 `git pull`、修改、`git commit`、`git push` 即可。大改動：

```bash
git switch main && git pull           # 1. 同步（或 bash authoring/sync.sh）
git switch -c content/<名稱>           # 2. 開分支
# …修改、預覽（python3 authoring/serve.py 8000）…
git add -A && git commit              # 3. 提交（hook 會重建產物、檢查、驗證 commit 格式）
git push                              # 4. 推分支（首次自動設定 upstream）
gh pr create --fill                   # 5. 開 PR（標題須符合約定式 commit）
gh pr merge --auto --squash           # 6. CI 通過後自動合併
bash authoring/sync.sh                # 7. 同步本機與 GitHub
```

- **一個 commit／PR 做一件事**。內容與程式碼變更盡量分開，方便回溯與還原。
- `main` 是線性歷史：直推的 commit 訊息與 PR 標題（squash merge 後）都會成為 `main` 上的 commit 訊息。
- 推送或合併到 `main` 後 GitHub Pages 自動部署，約 1～2 分鐘。直推後若 `main` 上的 CI 失敗，網站已經上線，要立刻修正或 `git revert`。
- 隨時可跑 `bash authoring/sync.sh`：抓取、`main` 快轉到最新、刪除已合併的本機分支，並確認本機 `main` 與 GitHub 一致。
- Dependabot 每月會自動開 GitHub Actions 版本更新的 PR（標題 `ci(deps): …`），CI 通過後直接合併即可。

## 4. 發新文章

**一條龍（建議）**：照 `authoring/AI-PROMPT.md`「方式 A」讓 AI 產出 Markdown（含 frontmatter）存成原稿，然後：

```bash
bash authoring/publish.sh 原稿.md 圖片資料夾
```

不確定該用哪種格式（提示框、引言、金句、表格……）時，看 `authoring/format-demo.md`（格式示範原稿，需要看實際效果時用 `md2article.py` 產生後預覽，不要發布）。

它會依序：產生文章頁（png/jpg 自動轉 webp）→ 登錄 `articles.json` → 開本機預覽等你按 Enter → 直接推送 `main`（新文章屬小改動）→ 驗證線上頁面的 canonical、og 與分享圖。

- **草稿**：frontmatter 寫 `draft: true`，頁面 noindex、不進列表／sitemap；知道網址的人仍看得到，不要放敏感內容。拿掉 `draft` 重跑即正式發布。
- **排程發布**：frontmatter 寫 `publish: 2026-12-15 20:00`（台灣時間，`date` 可省略，會取公開日）。到期前和草稿一樣（`data/articles.json` 記為 `draft` + `publishAt`），可以先推上線、用網址預覽；GitHub Actions「排程發布」每 15 分鐘檢查一次，到期就公開並重建列表、sitemap、feed，再推上 `main`（GitHub 排程常延遲 5～30 分鐘）。需要 repo secret `PUBLISH_TOKEN`：站長的 fine-grained PAT，只授權這個 repo、Contents 讀寫（`main` 受保護，內建 token 推不上去）；PAT 過期時 workflow 會失敗並寄信通知；換新 token 後到 Actions →「排程發布」→ Run workflow 手動執行一次，會用 `git push --dry-run` 驗證寫入權限（不會推送任何東西）。`python3 authoring/publish-scheduled.py --list` 可列出排程中的文章。
- **修改已發布的文章**：原稿仍是最新內容時，改原稿、加 `updated: YYYY-MM-DD`，重跑 `publish.sh`（會顯示「更新」日期並更新 sitemap `lastmod`）。重跑會覆蓋整頁；曾直接改過 HTML 的文章，請繼續改 HTML，並同步 `data/articles.json`、頁面的「更新」日期與 ld+json 的 `dateModified`。
- **18+ 文章**：frontmatter 寫 `adult: true`。
- 只想產生不上線：`python3 authoring/md2article.py 原稿.md --images 圖片資料夾`，之後自己 `bash authoring/ship.sh "content(article): 新增〈標題〉"`。
- **靜態頁首頁尾與文章列表**：各頁的 `<header data-site-header>`／`<footer data-site-footer>` 由 `build-static.py` 依 `authoring/site.json` 產生；`index.html`、`articles.html` 的文章卡片也由它寫進 `<!--lists:start-->…<!--lists:end-->` 之間（給不執行 JS 的爬蟲）。commit 時自動更新；不要手改這些區段，要改導覽、社群連結或友站就改 `authoring/site.json`。
- **譯文**：放在 `en/articles/<slug>.html`、`ja/articles/<slug>.html`，標題、摘要、標籤的譯文填在 `data/articles.json` 的 `i18n`；步驟見 `CLAUDE.md` 的「文章譯文」。改中文文章時要同步改譯文。
- **訂閱源**：`feed.xml`（Atom，含摘要與全文，全文取自文章頁）由 `build-feed.py` 產生，commit 時自動更新；草稿與 18+ 不會出現。
- **字型子集**：源流明體與思源黑體由 `build-fonts.py` 依全站用字向 emfont 切出，產物是 `authoring/fonts.json`、`assets/fonts/*.woff2`（字型檔放在本站）與 `assets/fonts/fonts.css`；文章出現新字時 commit 會自動連網補上（連不上時 `check.py` 會擋，急著發布用 `ALLOW_STALE_FONTS=1`）。
- **CSS／JS 版本碼**：頁面引用 `style.css`／`site.js` 的 `?v=` 由 `build-assets.py` 依檔案內容自動更新，commit 時自動處理，部署後回訪者不會再看到舊樣式。
- 上線驗證可單獨跑：`python3 authoring/verify-live.py <slug>`。
- **IndexNow**：推送或合併到 `main` 且有 `articles/*.html`（含 `en/articles/`、`ja/articles/` 譯文）變動時，GitHub Action 會等頁面上線後通知 Bing 等搜尋引擎（排除草稿與 18+）。手動補送所有文章：Actions → IndexNow → Run workflow。Google 不支援 IndexNow，靠 sitemap。

## 5. CI 檢查了什麼

`authoring/check.py` 會驗證：JSON 格式與必填欄位、slug／日期格式、文章檔與登錄一致、文章不得有範本占位符或 `style`、`<img>` 必須有 `alt`、站內連結與圖片都存在、三語頁面齊全、譯文結構與中文版一致、canonical／og／hreflang 正確、各項產物為最新、無障礙基本規則、色票與設計文件一致、sitemap 含所有已發布頁面、robots 與 CNAME 網域一致、草稿頁 noindex、`updated` 與頁面／ld+json 一致、IndexNow 金鑰檔存在、每頁有「跳到主要內容」連結、`<th>` 有 `scope`。另外 `pr-title` 檢查 PR 標題格式。

## 6. 版本與還原

- **還原**：不改歷史，用 `git revert <commit>`，再用 `ship.sh` 發布（type 用 `revert`；還原的是 PR 限定檔案時會自動走 PR）。部署出問題時這是最快的做法。
- **標記版本**：大改版（例如換整體設計）在 `main` 打 tag：`git tag -a v2026.11 -m "…" && git push origin v2026.11`，以日期為版本號。
- 絕對不要在 `main` 上 force push 或 rebase。

## 7. 緊急情況

站長有繞過保護的權限，只在網站壞掉、PR 限定檔案需要立刻修時使用：
`ALLOW_MAIN_COMMIT=1` / `ALLOW_MAIN_PUSH=1` 可略過本機 hook 的 PR 限定檢查。事後請補一個 PR 或 issue 說明。

## 8. 初次設定（只需做一次）

```bash
git config core.hooksPath .githooks   # 啟用本機 hooks
git config commit.template .gitmessage
git config pull.ff only && git config push.autoSetupRemote true && git config fetch.prune true
```

GitHub 端（CI 已在 main 跑過一次後）：

```bash
bash authoring/setup-github.sh        # squash merge、自動刪分支、保護 main
```

## 9. 檔案與隱私守則

- 不提交：`.DS_Store`、金鑰、私人信件、未經同意的個資（全名、學校、聯絡方式、可辨識的未成年人照片）。已提交的敏感內容即使刪除，仍留在歷史裡，請在提交前確認。
- 提交信箱使用 GitHub noreply 位址，不用私人信箱。
- 圖片壓縮到單張 300KB 內（webp）再提交。
