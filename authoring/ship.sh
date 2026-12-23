#!/usr/bin/env bash
# 一鍵發布。在 main 上執行時自動判斷：
#   小改動（文章、資料、圖片等）→ 直接提交並推送 main（本機 hook 照樣跑 check.py，push 後 CI 也會再檢查）
#   大改動（樣式、腳本、建置流程等，規則見 .githooks/lib/pr-only.sh）→ 開分支 → 推送 → 開 PR → 等 CI 通過後自動 squash merge → 同步本機
# 用法：bash authoring/ship.sh [--pr] "type(scope): 描述" [分支名]
#   --pr：小改動也強制走 PR。在功能分支上執行則一律沿用該分支走 PR。
# 環境變數：CO_AUTHOR（提交共同作者）、PR_BODY（PR 內文）
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"
. .githooks/lib/pr-only.sh

force_pr=0
if [ "${1:-}" = "--pr" ]; then force_pr=1; shift; fi
msg="${1:?用法：bash authoring/ship.sh [--pr] \"type(scope): 描述\" [分支名]}"
pattern='^(feat|fix|content|docs|style|refactor|perf|chore|ci|revert)(\([a-z0-9-]+\))?!?: .+'
printf '%s' "$msg" | grep -Eq "$pattern" || { echo "✗ 訊息不符合約定式 commit：$msg" >&2; exit 1; }
type="${msg%%[(:!]*}"

commit_staged() {
  if [ -n "${CO_AUTHOR:-}" ]; then
    git commit -q -m "$msg" -m "Co-Authored-By: $CO_AUTHOR"
  else
    git commit -q -m "$msg"
  fi
}

git fetch -q origin
branch=$(git branch --show-current)
if [ "$branch" = "main" ]; then
  git add -A
  blocked=$( { git diff --cached --name-status -M; git diff --name-status -M origin/main...HEAD; } | pr_only_files)
  if [ "$force_pr" = 0 ] && [ -z "$blocked" ]; then
    # 直推前先快轉到最新 main；快轉不了（本機 main 分歧，或工作區變更與新進的檔案重疊）就改走 PR
    if git merge -q --ff-only origin/main 2>/dev/null; then
      if ! git diff --cached --quiet; then
        commit_staged
      elif [ -z "$(git log origin/main..HEAD --oneline)" ]; then
        echo "✗ 沒有任何變更可以發布。" >&2
        exit 1
      fi
      if git push -q origin main; then
        echo "✓ 已直接推送到 main（$(git rev-parse --short HEAD)），GitHub Pages 約 1 分鐘內上線；CI 會在 main 上再跑一次 check。"
        exit 0
      fi
      # 推送失敗（多半是這段時間 main 又前進了）：把剛才的提交移到分支，改走 PR
      echo "⚠ 直接推送失敗，改走 PR。" >&2
      branch="${2:-$type/$(date +%Y%m%d-%H%M%S)}"
      git branch "$branch"
      git switch -q "$branch"
      git branch -f main origin/main >/dev/null
    else
      echo "⚠ 本機 main 無法快轉到最新，改走 PR。" >&2
    fi
  elif [ -n "$blocked" ]; then
    echo "→ 這些檔案的變更要走 PR："
    printf '    %s\n' $blocked
  fi
  if [ "$(git branch --show-current)" = "main" ]; then
    branch="${2:-$type/$(date +%Y%m%d-%H%M%S)}"
    git switch -q -c "$branch"
    # 本機 main 上若有尚未推送的提交，已經跟著帶到分支；main 退回遠端版本
    git branch -f main origin/main >/dev/null
  fi
fi

git add -A
if ! git diff --cached --quiet; then
  commit_staged
elif [ -z "$(git log origin/main..HEAD --oneline)" ]; then
  echo "✗ 沒有任何變更可以發布。" >&2
  exit 1
fi

# 先併入最新 main：產物檔案（版本碼、sitemap、feed、分享圖雜湊）的衝突自動解決
python3 authoring/merge-main.py || exit 1

git push -q -u origin "$branch"
if ! gh pr view "$branch" >/dev/null 2>&1; then
  gh pr create --base main --head "$branch" --title "$msg" --body "${PR_BODY:-由 authoring/ship.sh 建立}" >/dev/null
fi
url=$(gh pr view "$branch" --json url --jq .url)
echo "PR：$url"

# CI 通過後由 GitHub 自動 squash merge 並刪除遠端分支
gh pr merge "$branch" --auto --squash --delete-branch >/dev/null 2>&1 || true

echo "等待 CI 與合併…（最多 5 分鐘）"
state=""
for _ in $(seq 1 60); do
  state=$(gh pr view "$branch" --json state --jq .state)
  [ "$state" = "MERGED" ] && break
  [ "$state" = "CLOSED" ] && { echo "✗ PR 被關閉" >&2; exit 1; }
  # 等待期間 main 又前進了（strict 要求分支最新）：重新併入並推送
  if [ "$(gh pr view "$branch" --json mergeStateStatus --jq .mergeStateStatus)" = "BEHIND" ] \
     || [ "$(gh pr view "$branch" --json mergeStateStatus --jq .mergeStateStatus)" = "DIRTY" ]; then
    python3 authoring/merge-main.py && git push -q origin "$branch" || exit 1
  fi
  sleep 5
done
if [ "$state" != "MERGED" ]; then
  echo "⚠ 5 分鐘內尚未合併，請查看：${url}（gh pr checks ${branch}）" >&2
  gh pr checks "$branch" || true
  exit 1
fi
echo "✓ 已合併"
bash authoring/sync.sh
