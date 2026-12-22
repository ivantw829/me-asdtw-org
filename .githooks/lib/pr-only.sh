# 「小改動直推 main、大改動走 PR」的判斷規則，由 pre-commit、pre-push 與 authoring/ship.sh 共用。
# 用法：git diff --name-status … | pr_only_files
# 讀入 name-status 格式（狀態<TAB>路徑[<TAB>新路徑]），印出必須走 PR 的路徑；沒有輸出代表可以直推 main。
#
# 必須走 PR：一壞就影響全站，或會改變建置與檢查本身的檔案。
#   assets/css/、assets/js/、authoring/（site.json 與產物 words.json、fonts.json 除外）、.github/、.githooks/、
#   CNAME、robots.txt、404.html、新增或刪除根目錄 HTML 頁面（含 en/、ja/ 外語頁）
# 其餘（文章、data/*.json、圖片、各頁產物與版本碼、authoring/ 的 site.json、words.json、fonts.json）可以直推。
pr_only_files() {
  local status path path2 p
  while IFS=$'\t' read -r status path path2; do
    [ -n "$path" ] || continue
    for p in "$path" ${path2:+"$path2"}; do
      case "$p" in
        authoring/site.json|authoring/words.json|authoring/fonts.json) ;;
        assets/css/*|assets/js/*|authoring/*|.github/*|.githooks/*|CNAME|robots.txt|404.html)
          echo "$p" ;;
        en/*.html|ja/*.html)
          case "$status" in A*|D*|R*|C*) echo "$p" ;; esac ;;
        */*) ;;
        *.html)
          case "$status" in A*|D*|R*|C*) echo "$p" ;; esac ;;
      esac
    done
  done | sort -u
}
