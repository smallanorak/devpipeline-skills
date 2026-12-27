# -*- coding: utf-8 -*-
"""技能包自检（冒烟回归）：改动脚本后一条命令确认没退化。

用法:
    python scripts/smoke_test.py

覆盖：单 sheet 正向生成（含覆盖矩阵）/ 与 examples/expected.xlsx 逐格比对 /
关闭矩阵时只出一张 sheet / 多 sheet 手动指定生成（各 sheet 独立编号、Label 与仓库路径
按 sheet 生效、不生成矩阵）/ 环境泄漏与降级检查只 WARN / 默认文件名规整 /
7 个异常场景必须被拦截且不落盘（含 meta.sheets 类型错误）。
退出码 0 = 全部通过。
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gen_testcase_xlsx as g  # noqa: E402

GEN = os.path.join(HERE, "gen_testcase_xlsx.py")
CASES = os.path.join(ROOT, "examples", "cases.json")
EXPECTED = os.path.join(ROOT, "examples", "expected.xlsx")

results = []


def run(json_path, out_path):
    p = subprocess.run(
        [sys.executable, GEN, json_path, out_path],
        capture_output=True, text=True, encoding="utf-8",
    )
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def check(name, ok, detail=""):
    results.append((name, ok, detail))
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail and not ok else ""))


def dump(spec, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(spec, f, ensure_ascii=False)
    return path


def build_multi(base):
    spec = json.loads(json.dumps(base))
    cases = spec.pop("cases")
    smoke, sit = cases[:6], cases[6:]
    spec["meta"]["sheets"] = [
        {"sheet_name": "v1.28.0冒烟测试用例（张三）", "label": "冒烟测试", "cases": smoke},
        {"sheet_name": "v1.28.0SIT测试用例（张三）", "label": "SIT测试",
         "repo_path": "项目测试用例集/SIT测试用例集/v1.28.0政策相关测试用例", "cases": sit},
    ]
    return spec


def main():
    tmpdir = tempfile.mkdtemp(prefix="testcase_smoke_")
    try:
        base = json.load(open(CASES, encoding="utf-8"))

        # 1) 单 sheet + 覆盖矩阵
        out = os.path.join(tmpdir, "ok.xlsx")
        code, log = run(CASES, out)
        check("单 sheet 生成通过", code == 0 and os.path.isfile(out), log[-400:])
        if not os.path.isfile(out):
            return report()
        sheets = g.read_xlsx(out)
        check("单 sheet+矩阵结构", [s[0] for s in sheets] == [g.DEFAULT_SHEET, g.MATRIX_SHEET],
              str([s[0] for s in sheets]))
        if len(sheets) == 2:
            title = str(sheets[1][1][0][0])
            check("矩阵首行含术语说明", "Acceptance Criteria" in title and "验收标准" in title, title[:40])
            check("矩阵表头为中文「验收点编号」", sheets[1][1][1][:5] == g.MATRIX_HEADERS,
                  str(sheets[1][1][1][:5]))
        check("表头 14 列", sheets[0][1][0][:14] == g.HEADERS)
        with zipfile.ZipFile(out) as z:
            dim = g.ET.fromstring(z.read("xl/worksheets/sheet1.xml")).find(g.NS + "dimension")
        check("dimension 覆盖全部行",
              dim is not None and dim.get("ref") == f"A1:N{len(sheets[0][1])}",
              dim.get("ref") if dim is not None else "missing")
        if os.path.isfile(EXPECTED):
            exp = g.read_xlsx(EXPECTED)
            same = ([s[0] for s in exp] == [s[0] for s in sheets]
                    and all([r[:14] for r in a[1]] == [r[:14] for r in b[1]]
                            for a, b in zip(exp, sheets)))
            check("与 expected.xlsx 逐格一致", same)
        else:
            print("SKIP 未找到 examples/expected.xlsx")

        # 2) 关闭矩阵 → 单 sheet
        spec = json.loads(json.dumps(base))
        spec["meta"]["include_matrix"] = False
        p = dump(spec, os.path.join(tmpdir, "nomatrix.json"))
        o2 = os.path.join(tmpdir, "nomatrix.xlsx")
        code, log = run(p, o2)
        ok = code == 0 and os.path.isfile(o2) and [s[0] for s in g.read_xlsx(o2)] == [g.DEFAULT_SHEET]
        check("关闭矩阵只出一张 sheet", ok, log[-300:])

        # 3) 多 sheet 手动指定
        spec = build_multi(base)
        p = dump(spec, os.path.join(tmpdir, "multi.json"))
        o3 = os.path.join(tmpdir, "multi.xlsx")
        code, log = run(p, o3)
        check("多 sheet 生成通过", code == 0 and os.path.isfile(o3), log[-400:])
        if os.path.isfile(o3):
            ms = g.read_xlsx(o3)
            check("多 sheet 名称与顺序",
                  [s[0] for s in ms] == ["v1.28.0冒烟测试用例（张三）", "v1.28.0SIT测试用例（张三）"],
                  str([s[0] for s in ms]))
            check("多 sheet 不生成矩阵", g.MATRIX_SHEET not in [s[0] for s in ms])
            if len(ms) == 2:
                s1, s2 = ms[0][1], ms[1][1]
                check("各 sheet 独立编号", s1[1][0] == "1" and s2[1][0] == "1")
                check("Label 按 sheet 生效", s1[1][5] == "冒烟测试" and s2[1][5] == "SIT测试",
                      f"{s1[1][5]} / {s2[1][5]}")
                check("TestRepoPath 按 sheet 生效（缺省继承 meta）",
                      s1[1][1] == base["meta"]["repo_path"] and s2[1][1].startswith("项目测试用例集/"))

        # 3.5) 环境/造数泄漏：只警告，不阻断
        spec = json.loads(json.dumps(base))
        spec["cases"][0]["data"] = "DEV 环境已有单号 XS20261224001"
        p = dump(spec, os.path.join(tmpdir, "envleak.json"))
        o4 = os.path.join(tmpdir, "envleak.xlsx")
        code, log = run(p, o4)
        check("环境泄漏给 WARN 但不阻断", code == 0 and "WARN:" in log and os.path.isfile(o4), log[-300:])

        # 3.6) 需求号按原值写入；矩阵无 AC 时跳过
        spec = json.loads(json.dumps(base))
        spec["meta"]["requirement"] = "REQ-2026-001"
        p = dump(spec, os.path.join(tmpdir, "reqwarn.json"))
        code, log = run(p, os.path.join(tmpdir, "reqwarn.xlsx"))
        check("需求号按原值写入不阻断", code == 0 and os.path.isfile(os.path.join(tmpdir, "reqwarn.xlsx")), log[-300:])

        spec = json.loads(json.dumps(base))
        spec["meta"]["ac_list"] = []
        p = dump(spec, os.path.join(tmpdir, "noac.json"))
        o5 = os.path.join(tmpdir, "noac.xlsx")
        code, log = run(p, o5)
        names = [s[0] for s in g.read_xlsx(o5)] if os.path.isfile(o5) else []
        check("ac_list 空不生成空矩阵且 WARN", code == 0 and g.MATRIX_SHEET not in names and "WARN:" in log,
              log[-300:])

        # 3.7) 默认文件名规整（不落盘，仅测函数）
        stem = g._safe_stem("REQ-10001兑现/开票:改造")
        check("默认文件名剔除非法字符", stem == "REQ-10001兑现-开票-改造", stem)
        long_stem = g._safe_stem("REQ-10001" + "超长需求名" * 40)
        check("默认文件名限长", len(long_stem) <= 70, str(len(long_stem)))

        # 4) 异常场景：必须拦截且不落盘
        scenarios = []

        def mutate(mutator, tag):
            spec = json.loads(json.dumps(base))
            mutator(spec)
            jp = dump(spec, os.path.join(tmpdir, f"bad_{tag}.json"))
            target = os.path.join(tmpdir, f"bad_{tag}.xlsx")
            scenarios.append((tag, target, run(jp, target)))

        mutate(lambda s: s["cases"][0].__setitem__("data", "含\x0b控制符"), "ctrl")
        mutate(lambda s: s["meta"].__setitem__("component", ""), "nocomp")
        mutate(lambda s: s["cases"][2].__setitem__("action", "打开单据"), "nonumber")
        mutate(lambda s: s["cases"][3].__setitem__("data", "同第4条单据"), "selfref")
        mutate(lambda s: s["meta"]["ac_list"].append({"id": "AC-99", "desc": "无人覆盖", "type": "正向"}), "acmiss")
        mutate(lambda s: s["meta"].__setitem__("sheets", [{"sheet_name": "坏/名字", "cases": s["cases"]}]), "badsheet")
        mutate(lambda s: s["meta"].__setitem__("sheets", "单个字符串"), "sheetstype")

        for tag, target, (code, log) in scenarios:
            check(f"异常场景[{tag}] 拦截且不落盘",
                  code == 1 and not os.path.exists(target),
                  f"exit={code} exists={os.path.exists(target)} {log[-160:]}")
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)
    return report()


def report():
    failed = [r for r in results if not r[1]]
    print(f"\n合计 {len(results)} 项，通过 {len(results) - len(failed)}，失败 {len(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
