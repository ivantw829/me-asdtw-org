# AGENTS.md

這個 repo 的代理程式規則只寫在 [`CLAUDE.md`](CLAUDE.md)，適用於所有程式代理（Codex、Cursor、Copilot 等），不限 Claude Code。**動手前先完整讀過 `CLAUDE.md`**；這裡只列最容易出錯的幾點，規則要增修請改 `CLAUDE.md`。

- 與站長對話一律用繁體中文（台灣用語）。
- 純靜態網站，沒有套件要安裝。推上 `main` 就會上線；站長沒有要求時不要推送。
- 不要編造經歷、日期、數據或出處；缺資料就問。
- 頁首頁尾、清單、`events/*.html`、`feed.xml`、`sitemap.xml`、分享圖、字型子集與 `?v=` 都是產物，改來源再跑腳本，不要手改（對照表在 `CLAUDE.md` 第 4 節）。
- 站台頁有中、英、日三語，改中文頁要同步改 `en/` 與 `ja/`；有譯文的文章也一樣。
- 角色圖不可修改，也不可用 AI 重繪。

```bash
git config core.hooksPath .githooks      # 新 clone 先啟用 hooks
python3 authoring/serve.py 8000          # 本機預覽
python3 authoring/check.py               # 提交前必須通過
LANG=en_US.UTF-8 bash authoring/ship.sh "type(scope): 描述"   # 發布，會自動判斷直推或走 PR
```
