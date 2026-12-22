#!/usr/bin/env bash
# 安装 devpipeline-skills 到目标目录（默认 ~/.claude/skills）
# 用法：
#   bash scripts/install.sh                      # 装全部到 ~/.claude/skills
#   bash scripts/install.sh ~/my-skills          # 装到自定义目录
#   bash scripts/install.sh ~/my-skills testing  # 只装某个阶段
set -euo pipefail

TARGET="${1:-$HOME/.claude/skills}"
STAGE="${2:-}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

mkdir -p "$TARGET"

count=0
for dir in "$ROOT"/.agents/skills/*/; do
  [ -f "$dir/SKILL.md" ] || continue
  name="$(basename "$dir")"
  if [ -n "$STAGE" ]; then
    grep -q "stage: ${STAGE}$" "$dir/SKILL.md" || continue
  fi
  mkdir -p "$TARGET/$name"
  cp -r "$dir." "$TARGET/$name/"
  echo "installed: $name -> $TARGET/$name"
  count=$((count + 1))
done

echo "完成：$count 个 Skill 已安装到 $TARGET"
echo "重启 Agent 会话后生效。"
