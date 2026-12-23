#!/usr/bin/env bash
# 讓本機與 GitHub 保持一致：抓取並清理遠端已刪除的分支、main 快轉到最新、刪除已合併的本機分支。
# 被其他工作區（git worktree）佔用的分支會略過並列出，不會中斷。
# 用法：bash authoring/sync.sh
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

git fetch -q --prune origin
current=$(git branch --show-current)
main_at=$(git for-each-ref --format='%(worktreepath)' refs/heads/main)
main_elsewhere=0
if [ "$current" != "main" ] && [ -n "$main_at" ]; then
  main_elsewhere=1
  echo "⚠ main 由另一個工作區使用，略過切換：$main_at"
elif [ -z "$(git status --porcelain)" ]; then
  git switch -q main
  git pull -q --ff-only
else
  echo "⚠ 有未提交的變更，略過切換 main。"
fi

# 遠端分支已被刪除（PR 合併後自動刪除）的本機分支 → 一併刪除；正被工作區使用的 git 不允許刪，略過
failed=0
while IFS=$'\t' read -r b at; do
  [ -n "$b" ] || continue
  if [ -n "$at" ]; then
    echo "略過 ${b}：工作區使用中（${at}）"
  elif git branch -D "$b" >/dev/null; then
    echo "已刪除本機分支：$b"
  else
    failed=1
  fi
done < <(git for-each-ref --format='%(if:equals=[gone])%(upstream:track)%(then)%(refname:short)%09%(worktreepath)%(end)' refs/heads)

git branch -vv
if [ "$(git rev-parse main)" = "$(git rev-parse origin/main)" ]; then
  echo "✓ 本機 main 與 GitHub 一致（$(git rev-parse --short main)）"
elif [ "$main_elsewhere" = 1 ]; then
  echo "⚠ 本機 main 尚未更新，請到 $main_at 執行 sync.sh"
else
  echo "⚠ 本機 main 與 GitHub 不一致" >&2
  exit 1
fi
if [ "$failed" = 1 ]; then
  echo "⚠ 有分支刪除失敗，原因見上方訊息" >&2
  exit 1
fi
