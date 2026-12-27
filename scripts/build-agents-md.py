#!/usr/bin/env python3
"""把 .agents/skills 下的全部 Skill 合成单文件 AGENTS.md。

用于不识别 Skill 目录的客户端（Codex、Cursor、Gemini CLI、Copilot 等）。
用法：python scripts/build-agents-md.py
"""
import re
import sys
from pathlib import Path

def _resolve_root(argv):
    """--root <dir> 指定仓库根；默认脚本上级目录。"""
    for i, a in enumerate(argv):
        if a == "--root" and i + 1 < len(argv):
            return Path(argv[i + 1]).resolve()
        if a.startswith("--root="):
            return Path(a.split("=", 1)[1]).resolve()
    return Path(__file__).resolve().parents[1]


ROOT = _resolve_root(sys.argv[1:])
CHECK = "--check" in sys.argv[1:]
SKILLS = ROOT / ".agents" / "skills"
OUT = ROOT / "AGENTS.md"

STAGE_TITLES = {
    "orchestration": "流程编排",
    "requirement": "需求分析",
    "coding": "代码编码",
    "testing": "功能测试",
    "deploy": "运维部署",
    "troubleshooting": "问题排查",
}
STAGE_ORDER = list(STAGE_TITLES)


def parse(text: str):
    end = text.index("\n---\n", 3)
    fm_raw, body = text[4:end], text[end + 5:]
    data = {}
    for line in fm_raw.splitlines():
        if line.startswith("  "):
            k, _, v = line.strip().partition(":")
            data[k.strip()] = v.strip()
        else:
            k, _, v = line.partition(":")
            data[k.strip()] = v.strip()
    return data, body.strip()


def main():
    skills = []
    for d in sorted(SKILLS.iterdir()):
        f = d / "SKILL.md"
        if not f.exists():
            continue
        fm, body = parse(f.read_text(encoding="utf-8"))
        stage = fm.get("stage", "coding")
        if stage not in STAGE_TITLES:
            sys.exit(f"{d.name}: 未知 stage {stage}")
        skills.append({"name": fm.get("name", d.name), "stage": stage, "body": body})

    skills.sort(key=lambda s: (STAGE_ORDER.index(s["stage"]), s["name"]))

    lines = [
        "# AGENTS.md",
        "",
        "> 本文件由 `scripts/build-agents-md.py` 从 `.agents/skills/` 自动生成，**不要手改**；改 Skill 后重新生成。",
        "> 面向不识别 Skill 目录的客户端（Codex、Cursor、Gemini CLI、Copilot 等）。使用 Claude Code 请直接用 `.agents/skills/` 或插件安装。",
        "",
        "这是一套中文全栈研发流程规则：入口是**流程编排（七阶段闸门 S1–S7 / G1–G7）**，其下按需求分析 → 代码编码 → 功能测试 → 运维部署 → 问题排查分类。",
        "每个小节是一类任务开始前应当遵守的纪律。**只读与当前任务相关的小节**，不要一次套用全部。",
        "",
        "## 目录",
        "",
    ]
    for i, s in enumerate(skills, 1):
        lines.append(f"{i}. [{s['name']}](#{s['name'].replace('-', '-')}) — {STAGE_TITLES[s['stage']]}")
    lines.append("")

    current_stage = None
    for s in skills:
        if s["stage"] != current_stage:
            current_stage = s["stage"]
            lines += [f"## {STAGE_TITLES[current_stage]}", ""]
        body = re.sub(r"^# .+$", "", s["body"], count=1, flags=re.M).strip()
        body = body.replace("](references/", f"](.agents/skills/{s['name']}/references/")
        # 带脚本的 Skill：正文里的 scripts/、tests/ 相对路径在 AGENTS.md 里要补全，否则读者按仓库根执行会找不到文件
        for sub in ("scripts", "tests", "assets", "config"):
            if (SKILLS / s["name"] / sub).is_dir():
                body = body.replace(f"{sub}/", f".agents/skills/{s['name']}/{sub}/")
                # 修掉上面替换把已补全路径二次前缀的情况
                body = body.replace(f".agents/skills/{s['name']}/.agents/skills/{s['name']}/",
                                    f".agents/skills/{s['name']}/")
        lines += [f"### {s['name']}", "", body, ""]

    text = "\n".join(lines).rstrip() + "\n"
    if CHECK:
        old = OUT.read_text(encoding="utf-8") if OUT.exists() else ""
        if old != text:
            print("AGENTS.md 与 Skill 目录不一致：请运行 python scripts/build-agents-md.py 重新生成")
            return 1
        print(f"AGENTS.md 一致：{len(skills)} 个 Skill，{len(lines)} 行")
        return 0

    OUT.write_text(text, encoding="utf-8")
    size = OUT.stat().st_size
    print(f"已生成 {OUT.name}：{len(skills)} 个 Skill，{len(lines)} 行，{size} 字节")
    return 0


if __name__ == "__main__":
    sys.exit(main())
