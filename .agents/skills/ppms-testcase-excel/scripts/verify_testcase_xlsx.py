# -*- coding: utf-8 -*-
"""回读校验已有 PPMS 标准测试用例 xlsx（不重新生成）。

用法:
    python verify_testcase_xlsx.py <xlsx路径> [cases.json]

不带 cases.json 时按文件内容自洽校验（zip 完整 / XML 良构 / sheet 名顺序 / 表头 14 列 /
行数 / 必填列 / 取值域 / 执行结果列为空 / Assignee 与文件内一致 / 编号格式 / 交叉引用；
存在「覆盖矩阵」sheet 时一并校验其表头与覆盖完整性）。
带 cases.json 时按 json 口径全量校验（含多 sheet：每个 sheet 的名称、Label、仓库路径、
用例数都要与 json 一致）。
退出码: 0 全部通过 / 1 存在校验错误 / 2 用法错误。
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen_testcase_xlsx as g  # noqa: E402


def from_json(spec):
    errors = g.validate_spec(spec)
    meta = spec.get("meta") or {}
    sheets, _notes = g.normalize_sheets(spec)
    sheet_specs = [{"meta": s, "count": len(s["cases"])} for s in sheets]
    matrix_rows = None
    if len(sheets) == 1 and meta.get("include_matrix"):
        matrix_rows = g.build_matrix_rows(meta, sheets[0]["cases"])
    return sheet_specs, matrix_rows, errors


def from_file(path):
    """无 json 时按每张 sheet 首行推断 meta，做自洽校验。"""
    sheets = g.read_xlsx(path)
    matrix_rows = None
    if sheets and sheets[-1][0] == g.MATRIX_SHEET:
        matrix_rows = [r[:5] for r in sheets[-1][1][2:]]  # 跳过首行说明与表头行
        sheets = sheets[:-1]
    specs = []
    for name, rows in sheets:
        first = rows[1] if len(rows) > 1 else (rows[0] if rows else [""] * 14)
        specs.append({
            "meta": {
                "sheet_name": name,
                "requirement": str(first[10]).strip(),
                "requirement_name": "",
                "fix_version": str(first[11]).strip(),
                "component": str(first[4]).strip(),
                "repo_path": str(first[1]).strip(),
                "label": str(first[5]).strip(),
                "assignee": str(first[12]).strip(),
            },
            "count": max(len(rows) - 1, 0),
        })
    return specs, matrix_rows, []


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    path = argv[1]
    if not os.path.isfile(path):
        print("ERROR: 文件不存在:", path)
        return 1
    try:
        if len(argv) >= 3:
            try:
                with open(argv[2], encoding="utf-8") as f:
                    spec = json.load(f)
            except json.JSONDecodeError as e:
                print(f"ERROR: {argv[2]} 不是合法 JSON（第 {e.lineno} 行第 {e.colno} 列）: {e.msg}")
                return 1
            sheet_specs, matrix_rows, errors = from_json(spec)
        else:
            sheet_specs, matrix_rows, errors = from_file(path)
    except Exception as e:  # noqa: BLE001
        print("读取失败（文件可能已损坏）:", e)
        return 1

    try:
        errors += g.verify_xlsx(path, sheet_specs, matrix_rows)
    except Exception as e:  # noqa: BLE001
        print("读取失败（文件可能已损坏）:", e)
        return 1

    if errors:
        print("校验未通过:")
        for e in errors:
            print(" -", e)
        return 1
    total = sum(s["count"] for s in sheet_specs)
    print(f"校验通过: {path}  sheets={len(sheet_specs)}  cases={total}"
          + (f"  验收点={len(matrix_rows)}" if matrix_rows is not None else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
