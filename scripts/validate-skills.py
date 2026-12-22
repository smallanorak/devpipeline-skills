#!/usr/bin/env python3
"""校验 .agents/skills 下每个 Skill 是否符合 Agent Skills 规范与本仓库约定。

用法：python scripts/validate-skills.py [skills 目录，默认 .agents/skills]
无第三方依赖，CI 与本地共用。
"""
import re
import sys
from pathlib import Path

NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
ALLOWED_KEYS = {"name", "description", "license", "allowed-tools", "compatibility", "metadata"}
RESERVED = ("anthropic", "claude")

errors: list[str] = []
warnings: list[str] = []


def parse_frontmatter(text: str):
    if not text.startswith("---\n"):
        raise ValueError("文件未以 --- 开头，缺少 YAML frontmatter")
    end = text.index("\n---\n", 3)
    fm_raw, body = text[4:end], text[end + 5:]
    data, key = {}, None
    for line in fm_raw.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if line.startswith("  ") and key:  # 二级字段，如 metadata 下的 stage
            k, _, v = line.strip().partition(":")
            data.setdefault(key, {})
            if isinstance(data[key], dict):
                data[key][k.strip()] = v.strip().strip('"')
            continue
        k, _, v = line.partition(":")
        key = k.strip()
        v = v.strip().strip('"')
        data[key] = v if v else {}
    return data, body


def check(skill_dir: Path):
    name = skill_dir.name
    f = skill_dir / "SKILL.md"
    rel = f.relative_to(skill_dir.parents[1]) if len(skill_dir.parents) > 1 else f
    if not f.exists():
        errors.append(f"{name}: 缺少 SKILL.md")
        return
    if not NAME_RE.match(name) or len(name) > 64:
        errors.append(f"{name}: 目录名不合规（小写字母/数字/连字符，≤64）")
    if any(w in name for w in RESERVED):
        errors.append(f"{name}: 目录名含保留字 {RESERVED}")

    try:
        fm, body = parse_frontmatter(f.read_text(encoding="utf-8"))
    except ValueError as e:
        errors.append(f"{name}: {e}")
        return

    unknown = set(fm) - ALLOWED_KEYS
    if unknown:
        errors.append(f"{name}: frontmatter 含规范外字段 {sorted(unknown)}")

    if fm.get("name") != name:
        errors.append(f"{name}: name 字段（{fm.get('name')!r}）与目录名不一致")

    desc = fm.get("description")
    if not isinstance(desc, str) or not desc.strip():
        errors.append(f"{name}: description 缺失或为空")
    else:
        if len(desc) > 1024:
            errors.append(f"{name}: description 超过 1024 字符（{len(desc)}）")
        if "<" in desc or ">" in desc:
            errors.append(f"{name}: description 不能含 XML 标签")
        if "不适用于" not in desc:
            errors.append(f"{name}: description 需包含「不适用于」边界说明")

    if not fm.get("license"):
        warnings.append(f"{name}: 建议声明 license")
    meta = fm.get("metadata")
    if not isinstance(meta, dict) or not meta.get("stage"):
        errors.append(f"{name}: metadata.stage 缺失（requirement/coding/testing/deploy/troubleshooting）")

    lines = len(body.strip().splitlines())
    if lines > 500:
        warnings.append(f"{name}: 正文 {lines} 行，建议拆到 references/")


def main():
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".agents/skills")
    if not root.is_dir():
        print(f"目录不存在：{root}")
        return 1

    skill_dirs = [p for p in root.rglob("*") if p.is_dir() and (p / "SKILL.md").exists()]
    for d in skill_dirs:
        if d.parent != root:
            errors.append(f"{d.relative_to(root)}: Skill 必须位于 .agents/skills/<name>/ 一层，不能嵌套")
    direct = sorted(p for p in root.iterdir() if p.is_dir())
    for d in direct:
        check(d)
    stray = [p for p in root.rglob("SKILL.md") if p.parent.parent != root]
    for p in stray:
        errors.append(f"{p.relative_to(root)}: 目录嵌套过深，Claude Code 无法发现")

    for w in warnings:
        print(f"WARN  {w}")
    for e in errors:
        print(f"ERROR {e}")
    print(f"\n检查 {len(direct)} 个 Skill：{len(errors)} 个错误，{len(warnings)} 个警告")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
