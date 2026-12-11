#!/usr/bin/env bash
# 安装 devpipeline-skills 到目标目录（默认 ~/.claude/skills）
# 用法：bash scripts/install.sh [目标目录]
set -euo pipefail

TARGET="${1:-$HOME/.claude/skills}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

mkdir -p "$TARGET"

count=0
# skills/<阶段>/<skill-name>/SKILL.md -> 复制 skill-name 目录
find "$ROOT/skills" -mindepth 2 -maxdepth 2 -type d | while read -r dir; do
  name="$(basename "$dir")"
  if [ -f "$dir/SKILL.md" ]; then
    mkdir -p "$TARGET/$name"
    cp -r "$dir/." "$TARGET/$name/"
    echo "installed: $name -> $TARGET/$name"
    count=$((count + 1))
  fi
done

echo "完成。Skill 已安装到 $TARGET"
echo "重启 Claude Code 会话后生效。"
