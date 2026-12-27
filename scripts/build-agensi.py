# -*- coding: utf-8 -*-
"""构建 Agensi 上架包。

产物目录：dist/agensi/（根 SKILL.md + references/skills + scripts + README + LICENSE）
打包产物：dist/devpipeline-skills.zip

用法：python scripts/build-agensi.py
      脚本只读 .agents/skills、README.md、LICENSE 与 scripts/agensi/SKILL.md，产物全部落在 dist/（已 gitignore）。
"""
import shutil
import sys
import zipfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parents[1]
STAGE = ROOT / "dist" / "agensi"
OUT = ROOT / "dist" / "devpipeline-skills.zip"
TEMPLATE = ROOT / "scripts" / "agensi" / "SKILL.md"
TOOLCHAINS = ["test-case-excel", "api-case-runner", "case-ledger-sync"]

if not TEMPLATE.exists():
    sys.exit(f"缺少上架包 SKILL.md 模板：{TEMPLATE}")
if not (ROOT / ".agents" / "skills").is_dir():
    sys.exit("缺少 .agents/skills，请在仓库根执行")

# 1. 清理构建目录，重写模板 SKILL.md
if STAGE.exists():
    shutil.rmtree(STAGE)
STAGE.mkdir(parents=True)
shutil.copy2(TEMPLATE, STAGE / "SKILL.md")

# 2. references/skills：整棵技能树（一级平铺，含 references 子目录）
shutil.copytree(ROOT / ".agents" / "skills", STAGE / "references" / "skills")

# 3. scripts：三个可执行工具链
for t in TOOLCHAINS:
    src = ROOT / ".agents" / "skills" / t / "scripts"
    if src.is_dir():
        shutil.copytree(src, STAGE / "scripts" / t)

# 4. 顶层说明文件：README 的 H1 换成词形名称，避免平台判成文件名
readme_lines = (ROOT / "README.md").read_text(encoding="utf-8").splitlines()
if readme_lines and readme_lines[0].strip().startswith("# "):
    readme_lines[0] = "# DevPipeline Skills"
(STAGE / "README.md").write_text("\n".join(readme_lines) + "\n", encoding="utf-8")
shutil.copy2(ROOT / "LICENSE", STAGE / "LICENSE")

# 5. 打包（跳过 __pycache__ / .pyc / .bak）
if OUT.exists():
    OUT.unlink()
count = 0
with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
    for f in sorted(STAGE.rglob("*")):
        if f.is_dir() or "__pycache__" in f.parts or f.suffix in {".pyc", ".bak"}:
            continue
        z.write(f, f.relative_to(STAGE).as_posix())
        count += 1

size = OUT.stat().st_size
print(f"zip {OUT} {size / 1024 / 1024:.2f} MB {count} files")
with zipfile.ZipFile(OUT) as z:
    names = z.namelist()
    skills = sorted(n.split("/")[2] for n in names if n.startswith("references/skills/") and n.endswith("/SKILL.md"))
    print("root SKILL.md:", "SKILL.md" in names)
    print("skill docs:", len(skills))
    print("skills:", ", ".join(skills))
    print("scripts:", sum(1 for n in names if n.startswith("scripts/")))
