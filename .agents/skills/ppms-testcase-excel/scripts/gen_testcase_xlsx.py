# -*- coding: utf-8 -*-
"""PPMS 标准测试用例 Excel 生成器（纯标准库 zipfile，无需 openpyxl/pandas）。

用法（在技能根目录或任意目录，用绝对路径调用均可）:
    python <技能目录>/scripts/gen_testcase_xlsx.py <cases.json> [输出.xlsx]

cases.json 结构（完整示例见 ../examples/cases.json，多 sheet 示例见 ../examples/cases-multi-sheet.json）:

  单 sheet（默认形态）:
    meta.output           输出路径（缺省: <桌面>/PPMS-<需求号><需求名>-标准测试用例.xlsx）
    meta.requirement      需求号（可空，如 PPMS-10001；不提供时留空，不编造）
    meta.requirement_name 需求名（可空）
    meta.fix_version      版本（可空；以用户告知为准，不提供时留空）
    meta.component        所属模块（必填）
    meta.sheet_name       sheet 名（缺省「研发自测用例」）
    meta.label            Label 列取值（缺省「研发自测用例」）
    meta.repo_path        TestRepoPath 列取值（缺省「研发自测用例」）
    meta.assignee         指派账号（缺省留空待指派）
    meta.ac_list          验收点清单（Acceptance Criteria）[{"id","desc","type"}]，id 形如 AC-01
    meta.include_matrix   true 时追加「覆盖矩阵」sheet（缺省 false）
    cases                 用例数组，字段: summary/priority/description/action/data/result/ac[]

  多 sheet（必须手动指定；仅用于对齐历史 PPMS 多 sheet 交付形态）:
    meta.sheets = [
      {"sheet_name": "...", "label": "...", "repo_path": "...", "assignee": "...",
       "cases": [ ...同单 sheet 的用例对象... ]},
      ...
    ]
    - 多 sheet 模式下顶层 cases 不再使用；覆盖矩阵与验收点映射不参与（会在输出里提示）
    - 各 sheet 独立编号（都从 1 开始），「同第N条」在各自 sheet 内解析

优先级取值: 高 / 中 / 低。写盘前校验不过则不落盘；写盘采用
「先写 .tmp → 回读校验 → 原子替换」，校验不过绝不留下坏文件；
目标目录不支持文件重命名（如重定向桌面）时改为直接写入。
"""
import datetime
import json
import math
import os
import re
import sys
import zipfile
from xml.etree import ElementTree as ET
from xml.sax.saxutils import escape

HEADERS = [
    "TestCaseIdentifier", "TestRepoPath", "Summary", "Priority", "Component",
    "Label", "Description", "Action", "Data", "Result", "Requirement",
    "Fix_version", "Assignee", "执行结果",
]
COL_WIDTHS = [10, 34, 36, 8, 10, 10, 42, 46, 34, 46, 12, 10, 12, 10]

MATRIX_SHEET = "覆盖矩阵"
MATRIX_HEADERS = ["验收点编号", "验收点描述", "覆盖类型", "对应用例", "覆盖说明"]
MATRIX_TITLE = ("验收点覆盖矩阵｜验收点即 Acceptance Criteria（需求验收标准）；"
                "编号沿用 AC-01 递增（AC 是该编号的前缀，非缩写要求）；每个验收点至少 1 条用例覆盖")
MATRIX_WIDTHS = [12, 48, 12, 22, 40]

DEFAULT_SHEET = "研发自测用例"
DEFAULT_LABEL = "研发自测用例"
DEFAULT_REPO = "研发自测用例"
PRIORITIES = {"高", "中", "低"}
CASE_FIELDS = ("summary", "priority", "description", "action", "data", "result")
MAX_CELL_CHARS = 30000          # Excel 单元格上限 32767，留安全余量
RE_ILLEGAL_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")
RE_NUMBERED = re.compile(r"^\s*\d+\s*[.、．)）]")
RE_CROSS = re.compile(r"同\s*第\s*(\d+)\s*条")
RE_LEGACY_CROSS = re.compile(r"同\s*(?:SIT|冒烟)\s*-\s*(\d+)")
# 环境泄漏检查（警告不阻断）：用例只写数据条件，不写环境与造数
RE_ENV_LEAK = re.compile(
    r"(?i)\bDEV\b|\bUAT\b|测试环境|预发环境|生产环境|接口桩|打桩|桩服务|\bstub\b|\bmock\b|"
    r"日志开关|环境变量|部署|服务器|数据库实例|IP\s*地址|造数"
)

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
RNS = "{http://schemas.openxmlformats.org/package/2006/relationships}"


# ---------------------------------------------------------------- 文本与排版

def sanitize(value):
    """去除 XML 非法控制字符（Excel/WPS 会因此拒绝打开）。"""
    return RE_ILLEGAL_XML.sub("", str(value))


def display_units(s):
    return sum(2 if ord(ch) > 127 else 1 for ch in s)


def est_height(values, widths=COL_WIDTHS):
    """按列宽与显示宽度估算行高（保留近似，避免长文本被截断）。"""
    max_lines = 1
    for idx, v in enumerate(values):
        if v is None:
            continue
        w = max(widths[idx] - 1, 4)
        lines = 0
        for seg in str(v).split("\n"):
            lines += max(1, math.ceil(display_units(seg) / w))
        max_lines = max(max_lines, lines)
    return min(409, max(20, max_lines * 15 + 8))


def col_letter(idx):
    s = ""
    n = idx + 1
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _cell(ref, style, value, numeric=False):
    if numeric:
        return f'<c r="{ref}" s="{style}"><v>{int(value)}</v></c>'
    return (
        f'<c r="{ref}" s="{style}" t="inlineStr">'
        f'<is><t xml:space="preserve">{escape(sanitize(value))}</t></is></c>'
    )


def _wrap_sheet(cols_def, rows_xml, last_row, last_col_letter):
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        f'<dimension ref="A1:{last_col_letter}{last_row}"/>'
        '<sheetViews><sheetView workbookViewId="0">'
        '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
        '</sheetView></sheetViews>'
        f"<cols>{cols_def}</cols>"
        "<sheetData>" + "".join(rows_xml) + "</sheetData>"
        "</worksheet>"
    )


def build_sheet(cases, sheet):
    rows_xml = ['<row r="1" ht="30" customHeight="1">'
                + "".join(_cell(f"{col_letter(i)}1", "1", h) for i, h in enumerate(HEADERS))
                + "</row>"]
    for n, rec in enumerate(cases, start=2):
        values = [
            n - 1, sheet["repo_path"], rec["summary"], rec["priority"],
            sheet["component"], sheet["label"], rec["description"], rec["action"],
            rec["data"], rec["result"], sheet["requirement"], sheet["fix_version"],
            sheet["assignee"], "",
        ]
        ht = est_height([str(v) for v in values[:13]])
        cells = [_cell(f"A{n}", "3", n - 1, numeric=True)]
        for i in range(1, 14):
            v = values[i]
            if v == "" or v is None:
                continue
            style = "3" if i in (3, 4, 5, 10, 11) else "2"
            cells.append(_cell(f"{col_letter(i)}{n}", style, v))
        rows_xml.append(
            f'<row r="{n}" ht="{ht}" customHeight="1">' + "".join(cells) + "</row>"
        )
    cols_def = "".join(
        f'<col min="{i+1}" max="{i+1}" width="{w}" customWidth="1"/>'
        for i, w in enumerate(COL_WIDTHS)
    )
    return _wrap_sheet(cols_def, rows_xml, len(cases) + 1, "N")


def build_matrix_sheet(matrix_rows):
    rows_xml = [f'<row r="1" ht="30" customHeight="1">'
                + _cell("A1", "3", MATRIX_TITLE) + "</row>",
                '<row r="2" ht="30" customHeight="1">'
                + "".join(_cell(f"{col_letter(i)}2", "1", h) for i, h in enumerate(MATRIX_HEADERS))
                + "</row>"]
    for n, row in enumerate(matrix_rows, start=3):
        ht = est_height(row, MATRIX_WIDTHS)
        cells = [_cell(f"{col_letter(i)}{n}", "2" if i in (1, 4) else "3", v)
                 for i, v in enumerate(row)]
        rows_xml.append(
            f'<row r="{n}" ht="{ht}" customHeight="1">' + "".join(cells) + "</row>"
        )
    cols_def = "".join(
        f'<col min="{i+1}" max="{i+1}" width="{w}" customWidth="1"/>'
        for i, w in enumerate(MATRIX_WIDTHS)
    )
    return _wrap_sheet(cols_def, rows_xml, len(matrix_rows) + 2, "E")


STYLES = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
    '<fonts count="2">'
    '<font><sz val="10"/><name val="微软雅黑"/></font>'
    '<font><b/><sz val="10"/><name val="微软雅黑"/></font>'
    '</fonts>'
    '<fills count="3">'
    '<fill><patternFill patternType="none"/></fill>'
    '<fill><patternFill patternType="gray125"/></fill>'
    '<fill><patternFill patternType="solid"><fgColor rgb="FFD9D9D9"/></patternFill></fill>'
    '</fills>'
    '<borders count="2">'
    '<border/>'
    '<border><left style="thin"><color rgb="FFBFBFBF"/></left>'
    '<right style="thin"><color rgb="FFBFBFBF"/></right>'
    '<top style="thin"><color rgb="FFBFBFBF"/></top>'
    '<bottom style="thin"><color rgb="FFBFBFBF"/></bottom></border>'
    '</borders>'
    '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
    '<cellXfs count="4">'
    '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
    '<xf numFmtId="0" fontId="1" fillId="2" borderId="1" xfId="0" applyFont="1" applyFill="1" applyBorder="1" applyAlignment="1">'
    '<alignment horizontal="center" vertical="center" wrapText="1"/></xf>'
    '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1">'
    '<alignment vertical="top" wrapText="1"/></xf>'
    '<xf numFmtId="0" fontId="0" fillId="0" borderId="1" xfId="0" applyBorder="1" applyAlignment="1">'
    '<alignment horizontal="center" vertical="top" wrapText="1"/></xf>'
    '</cellXfs>'
    '</styleSheet>'
)

ROOT_RELS = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
    '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
    '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
    '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>'
    '</Relationships>'
)


def content_types(sheet_count):
    types = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
        '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
        '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>',
        '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>',
    ]
    for i in range(1, sheet_count + 1):
        types.append(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        )
    types.append('</Types>')
    return "".join(types)


def _attr(value):
    """XML 属性值转义（含双引号）。"""
    return escape(sanitize(value), {'"': "&quot;"})


def workbook_xml(sheet_names):
    sheets = "".join(
        f'<sheet name="{_attr(n)}" sheetId="{i+1}" r:id="rId{i+1}"/>'
        for i, n in enumerate(sheet_names)
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<sheets>{sheets}</sheets></workbook>"
    )


def workbook_rels(sheet_count):
    rels = "".join(
        f'<Relationship Id="rId{i+1}" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
        f'Target="worksheets/sheet{i+1}.xml"/>'
        for i in range(sheet_count)
    )
    return (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + rels +
        f'<Relationship Id="rId{sheet_count+1}" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>'
        '</Relationships>'
    )


def doc_props(spec_meta):
    now = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    title = sanitize(" ".join(p for p in (spec_meta.get("requirement"), spec_meta.get("requirement_name")) if p)) or "PPMS 测试用例"
    core = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties '
        'xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        f'<dc:title>{escape(title)}</dc:title>'
        '<dc:creator>ppms-testcase-excel</dc:creator>'
        '<cp:lastModifiedBy>ppms-testcase-excel</cp:lastModifiedBy>'
        f'<dcterms:created xsi:type="dcterms:W3CDTF">{now}</dcterms:created>'
        f'<dcterms:modified xsi:type="dcterms:W3CDTF">{now}</dcterms:modified>'
        '</cp:coreProperties>'
    )
    app = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
        '<Application>ppms-testcase-excel</Application>'
        f'<Company>{escape(sanitize(spec_meta.get("component") or ""))}</Company>'
        '</Properties>'
    )
    return core, app


# ---------------------------------------------------------------- 读回

def _col_idx(ref):
    m = re.match(r"([A-Z]+)", ref)
    n = 0
    for ch in m.group(1):
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def read_xlsx(path):
    """读回 xlsx，返回 [(sheet名, 行列表)]，每行补足到 14 列。"""
    z = zipfile.ZipFile(path)
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        root = ET.fromstring(z.read("xl/sharedStrings.xml"))
        for si in root.findall(NS + "si"):
            shared.append("".join(t.text or "" for t in si.iter(NS + "t")))
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    relmap = {r.get("Id"): r.get("Target") for r in rels.findall(RNS + "Relationship")}
    sheets = []
    for sh in wb.find(NS + "sheets"):
        rid = sh.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
        target = relmap[rid]
        if not target.startswith("xl/"):
            target = "xl/" + target.lstrip("/")
        sheets.append((sh.get("name"), target))
    out = []
    for name, target in sheets:
        root = ET.fromstring(z.read(target))
        rows = []
        for row in root.iter(NS + "row"):
            cells = {}
            for c in row.findall(NS + "c"):
                idx = _col_idx(c.get("r"))
                t = c.get("t")
                v = c.find(NS + "v")
                if t == "inlineStr":
                    isel = c.find(NS + "is")
                    txt = "".join(x.text or "" for x in isel.iter(NS + "t")) if isel is not None else ""
                elif t == "s":
                    txt = shared[int(v.text)] if v is not None else ""
                else:
                    txt = v.text if v is not None else ""
                cells[idx] = txt or ""
            if cells:
                maxc = max(cells)
                rows.append([cells.get(i, "") for i in range(max(maxc + 1, 14))])
        out.append((name, rows))
    return out


# ---------------------------------------------------------------- spec 归一

class SpecShapeError(ValueError):
    """spec 结构不符合约定（如 sheets 不是数组），归一阶段即中断。"""


def normalize_sheets(spec):
    """把单 sheet / 多 sheet 两种写法统一成 sheet 列表，返回 (sheets, notes)。"""
    meta = spec.get("meta") or {}
    base = {
        "requirement": str(meta.get("requirement") or "").strip(),
        "requirement_name": str(meta.get("requirement_name") or "").strip(),
        "fix_version": str(meta.get("fix_version") or "").strip(),
        "component": str(meta.get("component") or "").strip(),
        "assignee": str(meta.get("assignee") or "").strip(),
    }
    notes = []
    sheets = []
    raw_sheets = meta.get("sheets")
    if raw_sheets is not None:
        if not isinstance(raw_sheets, list):
            raise SpecShapeError("meta.sheets 必须是数组（多 sheet 手动指定；不写即单 sheet）")
        if any(not isinstance(x, dict) for x in raw_sheets):
            raise SpecShapeError("meta.sheets 每个元素必须是对象")
    if meta.get("sheets"):
        for i, s in enumerate(meta["sheets"], start=1):
            sheet = dict(base)
            sheet.update({
                "sheet_name": str(s.get("sheet_name") or f"{DEFAULT_SHEET}{i}").strip(),
                "label": str(s.get("label") or DEFAULT_LABEL).strip(),
                "repo_path": str(s.get("repo_path") or meta.get("repo_path") or DEFAULT_REPO).strip(),
                "assignee": str(s.get("assignee") or base["assignee"]).strip(),
                "cases": s.get("cases") or [],
            })
            sheets.append(sheet)
        if spec.get("cases"):
            notes.append("多 sheet 模式下顶层 cases 被忽略（用例请写在各 sheet 的 cases 内）")
        if meta.get("include_matrix"):
            notes.append("多 sheet 模式下不生成覆盖矩阵（矩阵仅用于单 sheet 内部自证）")
    else:
        sheet = dict(base)
        sheet.update({
            "sheet_name": str(meta.get("sheet_name") or DEFAULT_SHEET).strip(),
            "label": str(meta.get("label") or DEFAULT_LABEL).strip(),
            "repo_path": str(meta.get("repo_path") or DEFAULT_REPO).strip(),
            "cases": spec.get("cases") or [],
        })
        sheets.append(sheet)
    return sheets, notes


# ---------------------------------------------------------------- 校验

def _iter_cross_refs(text):
    return [int(m) for m in RE_CROSS.findall(text)]


def _validate_cases(cases, where):
    """校验单个 sheet 的用例数组，返回错误列表。"""
    errors = []
    if not cases:
        errors.append(f"{where} 无用例：每个 sheet 至少一条")
        return errors
    total = len(cases)
    for i, rec in enumerate(cases, start=1):
        if not isinstance(rec, dict):
            errors.append(f"{where} 第{i}条不是对象")
            continue
        for key in CASE_FIELDS:
            val = str(rec.get(key, "") or "")
            if RE_ILLEGAL_XML.search(val):
                errors.append(f"{where} 第{i}条 {key} 含非法控制字符（\\x00-\\x08/\\x0b/\\x0c/\\x0e-\\x1f），请清理后重试")
            if len(val) > MAX_CELL_CHARS:
                errors.append(f"{where} 第{i}条 {key} 长度 {len(val)} 超过单格上限 {MAX_CELL_CHARS}，请拆分")
            if not val.strip():
                errors.append(f"{where} 第{i}条 缺少必填字段 {key}")
        pr = str(rec.get("priority", ""))
        if pr not in PRIORITIES:
            errors.append(f"{where} 第{i}条 Priority 取值非法（允许 高/中/低）: {pr!r}")
        for key in ("action", "result"):
            val = str(rec.get(key, "") or "")
            if val.strip():
                bad = [ln for ln in val.split("\n") if ln.strip() and not RE_NUMBERED.match(ln)]
                if bad:
                    errors.append(
                        f"{where} 第{i}条 {key} 存在未编号行（须 `1. ` 形式逐行编号）: {bad[0][:24]!r}"
                    )
        text = "".join(str(rec.get(k, "")) for k in CASE_FIELDS)
        for ref in _iter_cross_refs(text):
            if ref < 1 or ref > total:
                errors.append(f"{where} 第{i}条 交叉引用「同第{ref}条」超出本 sheet 编号范围 1~{total}")
            elif ref == i:
                errors.append(f"{where} 第{i}条 交叉引用指向自身「同第{i}条」，应引用其它用例或直接写明数据")
        if RE_LEGACY_CROSS.search(text):
            errors.append(f"{where} 第{i}条 存在旧式交叉引用「同 SIT/冒烟-N」，须改为「同第N条」")
    return errors


def lint_spec(spec):
    """不阻断的检查项：环境泄漏 / 需求号格式 / 空覆盖矩阵。返回警告列表。"""
    warnings = []
    meta = spec.get("meta") or {}
    try:
        sheets, _notes = normalize_sheets(spec)
    except SpecShapeError:
        return warnings

    req = str(meta.get("requirement") or "").strip()
    if req and not re.fullmatch(r"PPMS-\d+", req):
        warnings.append(
            f"meta.requirement 不是 PPMS-<数字> 形状（{req!r}）：确认无误可忽略，"
            "脚本按原值写入 Requirement 列"
        )

    if meta.get("include_matrix") and len(sheets) == 1 and not (meta.get("ac_list") or []):
        warnings.append("include_matrix 已开启但 meta.ac_list 为空：不会生成「覆盖矩阵」sheet")

    for s in sheets:
        for i, rec in enumerate(s["cases"], start=1):
            if not isinstance(rec, dict):
                continue
            for key in ("data", "description"):
                val = str(rec.get(key, "") or "")
                hits = sorted({m.group(0) for m in RE_ENV_LEAK.finditer(val)})
                if hits:
                    warnings.append(
                        f"[{s['sheet_name']}] 第{i}条 {key} 含环境/造数表述 {hits}："
                        "用例只写数据条件（对象类型+状态+关键取值），环境与造数方式留给执行阶段"
                    )
    return warnings


def validate_spec(spec):
    """写盘前校验完整 spec，返回错误列表（空 = 通过）。"""
    meta = spec.get("meta") or {}
    errors = []
    try:
        sheets, _notes = normalize_sheets(spec)
    except SpecShapeError as e:
        return [str(e)]

    if not str(meta.get("component") or "").strip():
        errors.append("meta.component 为空：Component 列必填（需求所属模块）")
    for key in ("requirement", "fix_version", "assignee", "requirement_name"):
        if RE_ILLEGAL_XML.search(str(meta.get(key) or "")):
            errors.append(f"meta.{key} 含非法控制字符，请清理")

    if meta.get("sheets") is None and not isinstance(spec.get("cases"), list):
        return errors + [f"cases 必须是数组，实际是 {type(spec.get('cases')).__name__}"]

    names = [s["sheet_name"] for s in sheets]
    if len(set(names)) != len(names):
        errors.append(f"sheet 名重复: {names}")
    for n in names:
        if not n:
            errors.append("存在空 sheet 名")
        elif re.search(r"[\\/?*\[\]:]", n) or len(n) > 31:
            errors.append(f"sheet 名非法（Excel 限制：不超过 31 字符，不可含 \\ / ? * [ ] :）: {n!r}")

    for s in sheets:
        errors += _validate_cases(s["cases"], f"[{s['sheet_name']}]")

    # AC / 覆盖矩阵（仅单 sheet）
    ac_list = meta.get("ac_list") or []
    if len(sheets) == 1 and ac_list:
        cases = sheets[0]["cases"]
        ids = [str(a.get("id", "")).strip() for a in ac_list]
        if any(not x for x in ids):
            errors.append("meta.ac_list 存在空 id")
        dup = {x for x in ids if ids.count(x) > 1}
        if dup:
            errors.append(f"meta.ac_list 存在重复 id: {sorted(dup)}")
        id_set = set(ids)
        covered = {x: [] for x in ids}
        for i, rec in enumerate(cases, start=1):
            if not isinstance(rec, dict):
                continue
            acs = rec.get("ac") or []
            if isinstance(acs, str):
                acs = [acs]
            if not acs and meta.get("include_matrix"):
                errors.append(f"第{i}条 未标注 ac（开启了覆盖矩阵时每条用例须映射到验收点）")
            for a in acs:
                a = str(a).strip()
                if a not in id_set:
                    errors.append(f"第{i}条 ac={a!r} 不在 meta.ac_list 中")
                else:
                    covered[a].append(i)
        if meta.get("include_matrix"):
            missing = [x for x in ids if not covered[x]]
            if missing:
                errors.append(f"验收点未被任何用例覆盖: {missing}")
    return errors


def verify_xlsx(path, sheet_specs, matrix_rows=None):
    """回读校验。sheet_specs = [{"meta": <sheet meta>, "count": N}, ...]。"""
    errors = []
    z = zipfile.ZipFile(path)
    bad = z.testzip()
    if bad is not None:
        errors.append(f"zip 成员损坏: {bad}")
    for n in z.namelist():
        if n.endswith((".xml", ".rels")):
            try:
                ET.fromstring(z.read(n))
            except ET.ParseError as e:
                errors.append(f"XML 解析失败（文件已损坏）{n}: {e}")
    if errors:
        return errors

    expected = [s["meta"]["sheet_name"] for s in sheet_specs]
    if matrix_rows is not None:
        expected = expected + [MATRIX_SHEET]
    sheets = read_xlsx(path)
    if [s[0] for s in sheets] != expected:
        errors.append(f"sheet 名不符合（应为 {expected}）: {[s[0] for s in sheets]}")
        return errors

    for idx, spec in enumerate(sheet_specs):
        m = spec["meta"]
        count = spec["count"]
        name, rows = sheets[idx]
        if not rows:
            errors.append(f"{name} 为空表")
            continue
        if rows[0][:14] != HEADERS:
            errors.append(f"{name} 表头不符合 14 列标准")
        if len(rows) - 1 != count:
            errors.append(f"{name} 行数 {len(rows) - 1} != 用例数 {count}")

        req, ver = m["requirement"], m["fix_version"]
        comp, repo, label = m["component"], m["repo_path"], m["label"]
        assignee = m["assignee"]
        for i, r in enumerate(rows[1:], start=1):
            for c in range(12):
                if c == 10 and not req:
                    continue
                if c == 11 and not ver:
                    continue
                if not str(r[c]).strip():
                    errors.append(f"{name} 第{i}条 第{c+1}列({HEADERS[c]})必填为空")
            if str(r[0]).strip() != str(i):
                errors.append(f"{name} 第{i}条 TestCaseIdentifier 应为 {i}，实际 {r[0]!r}")
            if r[1] != repo:
                errors.append(f"{name} 第{i}条 TestRepoPath 不符合: {r[1]!r}")
            if r[5] != label:
                errors.append(f"{name} 第{i}条 Label 应为 {label}，实际 {r[5]!r}")
            if r[4] != comp:
                errors.append(f"{name} 第{i}条 Component 不符合: {r[4]!r}")
            if r[3] not in PRIORITIES:
                errors.append(f"{name} 第{i}条 Priority 取值非法（允许 高/中/低）: {r[3]!r}")
            if req and r[10] != req:
                errors.append(f"{name} 第{i}条 Requirement 不符合: {r[10]!r}")
            if ver and r[11] != ver:
                errors.append(f"{name} 第{i}条 Fix_version 不符合: {r[11]!r}")
            if str(r[12]).strip() != assignee.strip():
                errors.append(f"{name} 第{i}条 Assignee 应为 {assignee!r}，实际 {r[12]!r}")
            if str(r[13]).strip():
                errors.append(f"{name} 第{i}条 「执行结果」列必须留空，实际 {r[13]!r}")
            for c in (7, 9):
                val = str(r[c])
                bad_lines = [ln for ln in val.split("\n") if ln.strip() and not RE_NUMBERED.match(ln)]
                if bad_lines:
                    errors.append(
                        f"{name} 第{i}条 第{c+1}列({HEADERS[c]})存在未编号行: {bad_lines[0][:24]!r}"
                    )

        full_text = "".join("".join(str(x) for x in r) + "\n" for r in rows[1:])
        for ref in _iter_cross_refs(full_text):
            if ref < 1 or ref > count:
                errors.append(f"{name} 交叉引用「同第{ref}条」超出本 sheet 编号范围 1~{count}")
        for mm in RE_LEGACY_CROSS.findall(full_text):
            errors.append(f"{name} 旧式交叉引用「同 SIT/冒烟-{mm}」：须改为「同第{mm}条」")

    if matrix_rows is not None:
        mname, mrows = sheets[len(sheet_specs)]
        if mrows and mrows[0][:5] == MATRIX_HEADERS:
            # 旧版矩阵：首行直接是表头，无术语说明行
            errors.append(f"{mname} 为旧版矩阵（首行直接是表头、缺术语说明行），请重新生成升级格式")
            offset = 1
        else:
            if not mrows or "验收点" not in str(mrows[0][0]):
                errors.append(f"{mname} 缺少首行说明（应写明「验收点即 Acceptance Criteria（需求验收标准）」）")
            if len(mrows) < 2 or mrows[1][:5] != MATRIX_HEADERS:
                errors.append(f"{mname} 表头不符合覆盖矩阵规范")
            offset = 2
        if len(mrows) - offset != len(matrix_rows):
            errors.append(f"{mname} 行数 {len(mrows) - offset} != 验收点数 {len(matrix_rows)}")
        for i, mrow in enumerate(mrows[offset:], start=1):
            if not str(mrow[3]).strip():
                errors.append(f"{mname} 第{i}条 验收点 {mrow[0]!r} 无用例覆盖")
    return errors


def build_matrix_rows(meta, cases):
    """验收点 × 用例 覆盖矩阵。"""
    covered = {}
    for i, rec in enumerate(cases, start=1):
        acs = rec.get("ac") or []
        if isinstance(acs, str):
            acs = [acs]
        for a in acs:
            covered.setdefault(str(a).strip(), []).append((i, str(rec.get("priority", ""))))
    rows = []
    for ac in meta.get("ac_list") or []:
        aid = str(ac.get("id", "")).strip()
        hits = covered.get(aid, [])
        nums = "、".join(str(h[0]) for h in hits) or "（未覆盖）"
        types = sorted({h[1] for h in hits}) if hits else []
        kind = str(ac.get("type") or "").strip()
        desc = str(ac.get("desc") or "").strip()
        note = f"覆盖 {len(hits)} 条用例" + (f"，最高优先级 {'/'.join(types)}" if types else "")
        rows.append([aid, desc, kind or "—", nums, note])
    return rows


# ---------------------------------------------------------------- 主流程

RE_BAD_FILENAME = re.compile(r'[\\/:*?"<>|\r\n\t]')


def _safe_stem(text, limit=70):
    """文件名规整：替换 Windows 非法字符、去首尾空格与点、限长。"""
    cleaned = RE_BAD_FILENAME.sub("-", str(text))
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip(" .")
    if len(cleaned) > limit:
        cleaned = cleaned[:limit].rstrip(" .-")
    return cleaned


def _resolve_output(meta, argv):
    if len(argv) > 2:
        return argv[2]
    out = meta.get("output")
    if out:
        return out
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    if not os.path.isdir(desktop):
        desktop = os.path.expanduser("~")
    raw = "".join(p for p in (meta.get("requirement") or "", meta.get("requirement_name") or "") if p)
    if raw:
        stem = str(raw) if str(raw).upper().startswith("PPMS-") else "PPMS-" + str(raw)
        safe = _safe_stem(stem) or "PPMS"
        if safe != stem:
            print(f"NOTE: 文件名含非法字符或过长，已规整为 {safe!r}")
    else:
        safe = "PPMS"
    return os.path.join(desktop, safe + "-标准测试用例.xlsx")


def _write_package(path, spec_meta, sheets, matrix_rows):
    names = [s["sheet_name"] for s in sheets] + ([MATRIX_SHEET] if matrix_rows is not None else [])
    core, app = doc_props(spec_meta)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types(len(names)))
        z.writestr("_rels/.rels", ROOT_RELS)
        z.writestr("docProps/core.xml", core)
        z.writestr("docProps/app.xml", app)
        z.writestr("xl/workbook.xml", workbook_xml(names))
        z.writestr("xl/_rels/workbook.xml.rels", workbook_rels(len(names)))
        z.writestr("xl/styles.xml", STYLES)
        for i, s in enumerate(sheets, start=1):
            z.writestr(f"xl/worksheets/sheet{i}.xml", build_sheet(s["cases"], s))
        if matrix_rows is not None:
            z.writestr(f"xl/worksheets/sheet{len(sheets)+1}.xml", build_matrix_sheet(matrix_rows))


def _direct_write(tmp, target):
    import shutil
    try:
        shutil.copyfile(tmp, target)
        print("NOTE: 目标目录不支持文件重命名（重定向桌面等），已改为直接写入")
        return True
    except PermissionError:
        print("ERROR: 输出文件被占用（请关闭 Excel 后重试）: " + target)
        return False
    except OSError as e:
        print("ERROR: 无法写入目标文件（路径非法、只读或磁盘不可写）: " + str(e))
        return False
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as f:
            spec = json.load(f)
    except FileNotFoundError:
        print(f"ERROR: 找不到 cases.json: {argv[1]}")
        return 1
    except json.JSONDecodeError as e:
        print(f"ERROR: cases.json 不是合法 JSON（第 {e.lineno} 行第 {e.colno} 列）: {e.msg}")
        return 1

    errors = validate_spec(spec)
    if errors:
        print("cases.json 校验未通过（未生成文件）:")
        for e in errors:
            print(" -", e)
        print(f"共 {len(errors)} 项问题，修正后重跑。")
        return 1

    meta = spec.get("meta") or {}
    sheets, notes = normalize_sheets(spec)
    for n in notes:
        print("NOTE:", n)
    for w in lint_spec(spec):
        print("WARN:", w)

    out = os.path.abspath(_resolve_output(meta, argv))
    out_dir = os.path.dirname(out)
    if not os.path.isdir(out_dir):
        print("ERROR: 输出目录不存在（meta.output 勿写死他人路径，可留空自动落本机桌面）: " + out_dir)
        return 1

    matrix_rows = None
    if len(sheets) == 1 and meta.get("include_matrix") and (meta.get("ac_list") or []):
        matrix_rows = build_matrix_rows(meta, sheets[0]["cases"])

    sheet_specs = [{"meta": s, "count": len(s["cases"])} for s in sheets]
    if os.path.exists(out):
        print(f"NOTE: 目标已存在，将覆盖 {out}（{os.path.getsize(out)} bytes）")

    tmp = out + ".tmp"
    if os.path.exists(tmp):
        os.remove(tmp)
    try:
        _write_package(tmp, meta, sheets, matrix_rows)
    except OSError as e:
        if os.path.exists(tmp):
            os.remove(tmp)
        print("ERROR: 写入失败（路径可能含非法字符、磁盘不可写或空间不足）: " + str(e))
        return 1
    errors = verify_xlsx(tmp, sheet_specs, matrix_rows)
    if errors:
        try:
            os.remove(tmp)
        except OSError:
            pass
        print("校验未通过（已丢弃临时文件，目标文件未被修改）:")
        for e in errors:
            print(" -", e)
        return 1

    target = out
    try:
        os.replace(tmp, target)
    except PermissionError:
        base, ext = os.path.splitext(out)
        target = base + "-修正版" + ext
        try:
            os.replace(tmp, target)
            print("NOTE: 原文件被 Excel 占用，已另存为修正版")
        except PermissionError:
            os.remove(tmp)
            print("ERROR: 输出文件被占用（请关闭 Excel 后重试）: " + target)
            return 1
        except OSError:
            if not _direct_write(tmp, target):
                return 1
    except OSError:
        if not _direct_write(tmp, target):
            return 1

    print("WROTE", target)
    total = 0
    for s in sheets:
        prio = {}
        for rec in s["cases"]:
            prio[rec.get("priority")] = prio.get(rec.get("priority"), 0) + 1
        total += len(s["cases"])
        print(f"sheet[{s['sheet_name']}] label={s['label']} cases={len(s['cases'])} "
              + " ".join(f"{k}={prio[k]}" for k in ("高", "中", "低") if k in prio))
    print("cases:", total, "sheets:", len(sheets))
    if matrix_rows is not None:
        print("matrix:", len(matrix_rows), "个验收点")
    print("校验通过: zip完整 / XML良构 / sheet名 / 表头14列 / 行数 / 必填列 / "
          "TestRepoPath·Label·Component·Fix_version·Requirement·Priority / 执行结果留空 / "
          "Assignee一致 / 编号 / 交叉引用" + (" / 覆盖矩阵" if matrix_rows is not None else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
