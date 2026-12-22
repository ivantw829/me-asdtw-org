# 舉牌（封存的正式版設計）

> 這個分支保留 me.asdtw.org 在 2026 年 12 月 22 日改成「公報」設計之前的完整網站，**不會合併到 `main`，也不再更新**。內容停在 `42b433e`，之後與正式站不同是正常的。

視覺概念是「舉牌」：首頁是一場街頭行動，每個關注議題是一塊手舉牌；頁面橫幅、主要按鈕與目前所在的導覽項目都是瓦楞板。

- 主色：奶白 `#f8f6ec`、黃、青綠、墨黑，主導覽每一區各用一色。
- 字型：標題霞鶩漫黑，內文思源黑體。
- 樣式在 `assets/css/style.css`，互動在 `assets/js/site.js`，頁首頁尾與卡片標記在 `authoring/build-static.py`，規格在 `authoring/DESIGN-SPEC.md` 與 `authoring/STYLE-PROMPT.md`。

## 預覽

```bash
git worktree add ../me-placard archive/placard
python3 ../me-placard/authoring/serve.py 8130
```

開 http://localhost:8130/ 。

## 換回這個設計

不要直接把這個分支併回 `main`，內容會退回 2026 年 12 月 22 日。從最新的 `main` 開分支，取回上面列出的樣式、程式與各頁標記，再重跑 `authoring/` 的建置腳本與 `check.py`，之後照一般流程開 PR。
