# -*- coding: utf-8 -*-
"""读取 标准测试用例 xlsx（14 列），输出用例 JSON 到 stdout（纯标准库 zipfile）。

用法:
    python read_cases.py <用例.xlsx | 用例目录> [--sheet <sheet名子串>] [--rows 2,4-6] [--priority P0|高|中|低] [--requirement PROJ-xxx] [--todo] [--strict]

传目录时枚举目录下 *.xlsx（跳过 ~$ Excel 临时文件），合并输出；每条用例带 file 字段标明来源文件。
--requirement  按 Jira 任务号过滤：Requirement 列（第 11 列）含该任务号（忽略大小写，可写 PROJ-1234 或 12218）。
--todo  只输出「执行结果」列（第 14 列）为空的用例（续跑未执行用例用）。
--strict  表头不符合 标准 14 列格式时直接报错退出（exit 2），避免把别的模板当用例执行；
         不加时表头问题只进 warnings 数组（同时打到 stderr）。
输出:  {"files": [...], "count": n, "warnings": [...], "cases": [{"file","sheet","row","id","cells":[14列]}]}
"""
import argparse
import json
import os
import re
import sys
import zipfile
from xml.etree import ElementTree as ET

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
RNS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PRNS = "{http://schemas.openxmlformats.org/package/2006/relationships}"
RESULT_COL = 13


def col_idx(ref):
    m = re.match(r"([A-Z]+)", ref)
    n = 0
    for ch in m.group(1):
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def parse_rows(z, target, shared):
    root = ET.fromstring(z.read(target))
    rows = []
    for row in root.iter(NS + "row"):
        cells = {}
        for c in row.findall(NS + "c"):
            idx = col_idx(c.get("r"))
            t = c.get("t")
            if t == "inlineStr":
                isel = c.find(NS + "is")
                txt = "".join(x.text or "" for x in isel.iter(NS + "t")) if isel is not None else ""
            elif t == "s":
                v = c.find(NS + "v")
                txt = shared[int(v.text)] if v is not None else ""
            else:
                v = c.find(NS + "v")
                txt = v.text if v is not None else ""
            cells[idx] = txt or ""
        if cells:
            maxc = max(cells)
            rn = int(row.get("r") or len(rows) + 1)
            rows.append((rn, [cells.get(i, "") for i in range(max(maxc + 1, 14))]))
    return rows


HDR_FIRST = "TestCaseIdentifier"
HDR_LAST = "执行结果"
EXPECTED_COLS = 14
SUMMARY_RE = re.compile(r"^\s*(合\s*计|总\s*计|小\s*计|total|sum)\s*[:：]?\s*$", re.I)


def judge_sheet(rows):
    """判断一个 sheet 是否是用例页：表头首列/第 14 列匹配，且 14 列列名齐全不重复。"""
    if not rows:
        return False, "空表"
    hdr = [c.strip() for c in rows[0][1][:EXPECTED_COLS]]
    if len(hdr) < EXPECTED_COLS:
        return False, f"表头只有 {len(hdr)} 列"
    if hdr[0] != HDR_FIRST:
        return False, f"首列表头为 {hdr[0]!r}，应为 {HDR_FIRST}"
    if hdr[RESULT_COL] != HDR_LAST:
        return False, f"第 14 列表头为 {hdr[RESULT_COL]!r}，应为 {HDR_LAST}"
    blanks = [i + 1 for i, h in enumerate(hdr) if not h]
    if blanks:
        return False, f"第 {blanks} 列表头为空"
    dup = sorted({h for h in hdr if hdr.count(h) > 1})
    if dup:
        return False, f"表头重复：{dup}"
    return True, ""


def looks_like_case_sheet(rows):
    """疑似「用例页但表头写错」：含 已知用例列名，或存在宽度接近 14 列的行。

    封面/统计页通常列很少，靠这条与真正的表头错误区分开，避免 --strict 被封面页误触发，
    也避免把写错表头的用例页当封面静默跳过。
    """
    known = {HDR_FIRST, HDR_LAST, "TestCaseName", "Priority", "Requirement", "Action", "Result"}
    for _, r in rows[:5]:
        if any(str(x).strip() in known for x in r):
            return True
    for _, r in rows[:50]:
        if sum(1 for x in r if str(x).strip()) >= 8:
            return True
    return False


def read_file(path, args, warnings=None, infos=None):
    """读单个 xlsx，返回该文件命中的用例列表。"""
    z = zipfile.ZipFile(path)
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        root = ET.fromstring(z.read("xl/sharedStrings.xml"))
        for si in root.findall(NS + "si"):
            shared.append("".join(t.text or "" for t in si.iter(NS + "t")))
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    relmap = {r.get("Id"): r.get("Target") for r in rels.findall(PRNS + "Relationship")}

    sel = set()
    if args.rows:
        for part in args.rows.split(","):
            part = part.strip()
            if not part:
                continue
            if "-" in part:
                a, b = part.split("-", 1)
                sel.update(range(int(a), int(b) + 1))
            else:
                sel.add(int(part))

    cases = []
    want_sheets = {s.strip() for s in (args.sheets or "").split(",") if s.strip()}
    for sh in wb.find(NS + "sheets"):
        name = sh.get("name")
        # sheet 选择：--sheets 精确匹配（推荐，避免「系统」命中「系统用例」）；--sheet 保留子串兼容
        if want_sheets:
            if name not in want_sheets:
                continue
        elif args.sheet and args.sheet not in name:
            continue
        target = relmap[sh.get(RNS + "id")]
        target = target.lstrip("/")
        if not target.startswith("xl/"):
            target = "xl/" + target
        rows = parse_rows(z, target, shared)
        ok, why = judge_sheet(rows)
        if not ok and not args.allow_nonstandard:
            if looks_like_case_sheet(rows):
                # 像用例页但表头不合规：必须报警（--strict 时中止），不能静默当封面跳过
                msg = f"{os.path.basename(path)} / {name} 表头不符合 标准 14 列格式（{why}）"
                print("WARN: " + msg, file=sys.stderr)
                if warnings is not None:
                    warnings.append({"file": os.path.abspath(path), "sheet": name,
                                     "message": msg, "header": rows[0][1][:EXPECTED_COLS]})
            elif infos is not None:
                # 封面/说明/统计页：不是用例页，跳过并显式告知
                infos.append({"file": os.path.abspath(path), "sheet": name,
                              "action": "skipped", "reason": f"非用例页：{why}"})
            continue
        if not ok:
            msg = f"{os.path.basename(path)} / {name} 表头不符合 标准 14 列格式（{why}）"
            print("WARN: " + msg, file=sys.stderr)
            if warnings is not None:
                warnings.append({"file": os.path.abspath(path), "sheet": name,
                                 "message": msg, "header": rows[0][1][:EXPECTED_COLS]})
        skipped_empty = 0
        for rn, r in rows:
            if rn == 1:
                continue
            if sel and rn not in sel:
                continue
            if not r[0].strip():
                # 用例页里的合计/说明/空行：编号为空即不是用例
                if any(x.strip() for x in r[:EXPECTED_COLS]):
                    skipped_empty += 1
                continue
            if SUMMARY_RE.match(r[0]):
                # 首列写「合计/总计/小计」的汇总行，即使有内容也不是用例
                skipped_empty += 1
                continue
            if args.priority and r[3].strip() != args.priority:
                continue
            if args.requirement and args.requirement.upper() not in r[10].upper():
                continue
            if args.todo and r[RESULT_COL].strip():
                continue
            cases.append({"file": path, "sheet": name, "row": rn, "id": r[0].strip(),
                          "cells": [str(x) for x in r[:EXPECTED_COLS]]})
        if infos is not None and skipped_empty:
            infos.append({"file": os.path.abspath(path), "sheet": name,
                          "action": "skipped_rows", "rows": skipped_empty,
                          "reason": "用例编号为空的行（合计/说明行）已跳过"})
    return cases


def main(argv):
    ap = argparse.ArgumentParser(description="读取 标准测试用例 xlsx")
    ap.add_argument("xlsx", help="用例 xlsx 文件或目录")
    ap.add_argument("--sheet", help="sheet 名子串过滤（兼容保留；多 sheet 场景建议用 --sheets）")
    ap.add_argument("--sheets", help="sheet 名精确过滤，逗号分隔，如 \"研发自测用例,系统用例\"")
    ap.add_argument("--rows", help="行号过滤，如 2,4-6")
    ap.add_argument("--priority", help="优先级过滤: P0|高|中|低")
    ap.add_argument("--requirement", help="Jira 任务号过滤（Requirement 列包含匹配，忽略大小写）")
    ap.add_argument("--todo", action="store_true", help="只输出执行结果列为空的用例")
    ap.add_argument("--allow-nonstandard", action="store_true",
                    help="把表头不合规的 sheet 也当用例页（仅排障用，默认跳过封面/统计页）")
    ap.add_argument("--strict", action="store_true", help="表头不符合 标准 14 列格式时报错退出")
    args = ap.parse_args(argv)

    paths = []
    if os.path.isdir(args.xlsx):
        for fn in sorted(os.listdir(args.xlsx)):
            if fn.lower().endswith(".xlsx") and not fn.startswith("~$"):
                paths.append(os.path.join(args.xlsx, fn))
        if not paths:
            print(json.dumps({"error": f"目录内无 xlsx 用例文件: {args.xlsx}"}, ensure_ascii=False))
            return 1
    else:
        if not os.path.exists(args.xlsx):
            print(json.dumps({"error": f"文件不存在: {args.xlsx}"}, ensure_ascii=False))
            return 1
        paths = [args.xlsx]

    cases = []
    warnings = []
    infos = []
    for p in paths:
        cases.extend(read_file(p, args, warnings, infos))

    if args.strict and warnings:
        print(json.dumps({"error": "用例文件表头不符合 标准 14 列格式，已按 --strict 中止",
                          "warnings": warnings}, ensure_ascii=False, indent=1))
        return 2

    print(json.dumps({"files": [os.path.abspath(p) for p in paths], "count": len(cases),
                      "warnings": warnings, "infos": infos, "cases": cases},
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
