#!/usr/bin/env python3
"""校验 .claude-plugin 下的 marketplace.json 与 plugin.json 必填字段。

用法：python scripts/check-manifests.py [--root <仓库根>]
"""
import json
import sys
from pathlib import Path


def resolve_root(argv):
    for i, a in enumerate(argv):
        if a == "--root" and i + 1 < len(argv):
            return Path(argv[i + 1]).resolve()
        if a.startswith("--root="):
            return Path(a.split("=", 1)[1]).resolve()
    return Path(__file__).resolve().parents[1]


ROOT = resolve_root(sys.argv[1:])
PLUGIN_DIR = ROOT / ".claude-plugin"

REQUIRED_PLUGIN = ["name", "version", "description"]
REQUIRED_MARKETPLACE = ["name", "owner", "plugins"]


def load(name):
    p = PLUGIN_DIR / name
    if not p.exists():
        sys.exit(f"缺少 {p}")
    return json.loads(p.read_text(encoding="utf-8"))


def main():
    plugin = load("plugin.json")
    mk = load("marketplace.json")
    errs = []
    for k in REQUIRED_PLUGIN:
        if not plugin.get(k):
            errs.append(f"plugin.json 缺少 {k}")
    for k in REQUIRED_MARKETPLACE:
        if not mk.get(k):
            errs.append(f"marketplace.json 缺少 {k}")
    if not mk.get("owner", {}).get("name"):
        errs.append("marketplace.json 缺少 owner.name")
    for entry in mk.get("plugins", []):
        if not entry.get("name") or not entry.get("source"):
            errs.append(f"插件条目缺少 name/source：{entry}")
    if mk.get("version") and plugin.get("version") and mk["version"] != plugin["version"]:
        errs.append(f"版本不一致：marketplace {mk['version']} / plugin {plugin['version']}")
    for e in errs:
        print(f"ERROR {e}")
    print("manifest 校验通过" if not errs else f"{len(errs)} 个错误")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
