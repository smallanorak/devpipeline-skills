#!/usr/bin/env bash
# 一条命令把改动同时推到 GitHub 与 Gitee，避免两边版本漂移
# 用法：bash scripts/push-all.sh "feat: 提交说明"
set -euo pipefail

MSG="${1:-chore: 同步提交}"

cd "$(git rev-parse --show-toplevel)"

if [ -n "$(git status --porcelain)" ]; then
  git add -A
  git commit -m "$MSG"
  echo "已提交：$MSG"
else
  echo "工作区干净，直接推送已有提交"
fi

for remote in origin gitee; do
  if git remote get-url "$remote" >/dev/null 2>&1; then
    echo "-> push $remote"
    git push "$remote" HEAD:"$(git rev-parse --abbrev-ref HEAD)"
  else
    echo "跳过：未配置 remote $remote"
  fi
done

echo "完成。当前 HEAD：$(git rev-parse --short HEAD)"