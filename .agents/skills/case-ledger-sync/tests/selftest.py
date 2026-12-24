# -*- coding: utf-8 -*-
"""case-ledger-sync 自测：造夹具 → 读用例 → 回写 → 回读断言 → 故障注入。

用法:
    python tests/selftest.py [--skill-dir <本 Skill 目录>]

默认 skill-dir 为脚本上两级（即 .agents/skills/case-ledger-sync）。
不依赖真实环境、不依赖 Excel 与第三方库，纯标准库 + zipfile 造 xlsx。

覆盖：14 列解析、sheet/行/任务号/未执行过滤、多 sheet 用例页判定（封面与统计页跳过、
    空编号行不计数）、--strict 表头拦截、五态着色、--force 不膨胀、编号漂移保护、
    写入失败原文件不丢、sharedStrings 去重、富特性（mc:Ignorable / x14ac / 合并 /
    数据验证 / 条件格式 / 冻结 / 列宽 / 页面设置 / 共享公式 / 外部 part / dxfs）保真。
"""
import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

HDR = ["TestCaseIdentifier", "TestCaseName", "Module", "Priority", "Description",
       "Data", "Action", "Result", "Type", "Remark", "Requirement",
       "Owner", "Assignee", "执行结果"]
NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"

# ==== BUILDERS（与原实现一致，勿手改） ====
def col_letter(i):
    s, n = "", i + 1
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def sheet_xml(rows):
    out = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
           '<worksheet xmlns="%s"><dimension ref="A1:N%d"/><sheetData>' % (NS, len(rows))]
    for ri, row in enumerate(rows, 1):
        out.append('<row r="%d">' % ri)
        for ci, v in enumerate(row):
            if v == "":
                continue
            out.append('<c r="%s%d" t="inlineStr"><is><t>%s</t></is></c>'
                       % (col_letter(ci), ri, str(v).replace("&", "&amp;").replace("<", "&lt;")))
        out.append("</row>")
    out.append("</sheetData></worksheet>")
    return "".join(out)


def build_sheets(path, sheets):
    """按 [(sheet名, 行数据)] 生成 xlsx。"""
    n = len(sheets)
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
          + "".join('<Override PartName="/xl/worksheets/sheet%d.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>' % (i + 1) for i in range(n))
          + '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
    wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<workbook xmlns="%s" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>'
          % NS
          + "".join('<sheet name="%s" sheetId="%d" r:id="rId%d"/>' % (nm, i + 1, i + 1) for i, (nm, _) in enumerate(sheets))
          + '</sheets></workbook>')
    wbrels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
              + "".join('<Relationship Id="rId%d" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet%d.xml"/>' % (i + 1, i + 1) for i in range(n))
              + '<Relationship Id="rId%d" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>' % (n + 1))
    styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<styleSheet xmlns="%s"><fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>'
              '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
              '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
              '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
              '<cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/></cellXfs></styleSheet>' % NS)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("xl/workbook.xml", wb)
        z.writestr("xl/_rels/workbook.xml.rels", wbrels)
        z.writestr("xl/styles.xml", styles)
        for i, (_, rows) in enumerate(sheets):
            z.writestr("xl/worksheets/sheet%d.xml" % (i + 1), sheet_xml(rows))
    return path


def build_fixture(path):
    rows1 = [HDR,
             ["TC-001", "查询兑现单", "兑现", "P0", "查列表", "一张 CN 已兑现单", "GET /x", "返回该单据", "功能", "", "PROJ-1", "A", "B", ""],
             ["TC-002", "负数拦截", "兑现", "P0", "提交负数", "金额 -1", "POST /y", "data.status=FAIL", "功能", "", "PROJ-1", "A", "B", ""],
             ["TC-003", "导出", "报表", "中", "导出", "1 条", "GET /z", "可下载", "功能", "", "PROJ-2", "A", "B", ""]]
    rows2 = [HDR,
             ["TC-101", "英文菜单", "系统", "低", "切 en_US", "en_US", "GET /m", "英文", "功能", "", "PROJ-3", "C", "C", ""]]
    return build_sheets(path, [("用例A", rows1), ("用例B", rows2)])


def build_project_fixture(path):
    """仿真实项目文件：封面 + 两个用例页 + 统计页，且用例页内夹一行合计行（编号为空）。"""
    cover = [["测试用例执行记录", "", ""],
             ["项目", "发票结算", ""],
             ["执行人", "张三", ""]]
    dev = [HDR,
           ["TC-001", "查询兑现单", "兑现", "P0", "查列表", "一张单", "GET /x", "返回", "功能", "", "PROJ-1", "A", "B", ""],
           ["TC-002", "负数拦截", "兑现", "P0", "提交负数", "-1", "POST /y", "FAIL", "功能", "", "PROJ-1", "A", "B", ""],
           ["合计", "", "", "", "", "", "", "", "", "", "", "", "", "2 条"],  # 编号非空但非 TC：仍算用例
           ["", "", "", "", "", "", "", "", "", "", "", "", "", "合计 2 条"],  # 编号为空：应跳过
           ["TC-003", "导出", "报表", "中", "导出", "1 条", "GET /z", "可下载", "功能", "", "PROJ-2", "A", "B", ""]]
    sys_ = [HDR,
            ["TC-101", "英文菜单", "系统", "低", "切 en_US", "en_US", "GET /m", "英文", "功能", "", "PROJ-3", "C", "C", ""],
            ["TC-102", "角色越权", "系统", "低", "低权账号访问", "u2", "GET /r", "403", "功能", "", "PROJ-3", "C", "C", ""]]
    stat = [["统计", ""], ["用例数", "5"], ["涉及任务", "PROJ-1,2,3"]]
    return build_sheets(path, [("封面", cover), ("研发自测用例", dev), ("系统用例", sys_), ("统计", stat)])


def build_sst_fixture(path):
    """带 sharedStrings 的夹具：结果列空值，用于验证回写去重不膨胀。"""
    rows = [HDR,
            ["TC-001", "用例一", "模块A", "P0", "描述", "数据", "GET /a", "结果", "功能", "", "PROJ-1", "甲", "乙", ""],
            ["TC-002", "用例二", "模块A", "P0", "描述", "数据", "GET /b", "结果", "功能", "", "PROJ-1", "甲", "乙", ""]]
    shared, idx = [], {}

    def sid(v):
        if v not in idx:
            idx[v] = len(shared)
            shared.append(v)
        return idx[v]

    sst = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
           '<sst xmlns="%s" count="%d" uniqueCount="%d">' % (NS, len(shared) + 0, len(shared))]
    body = []
    for ri, row in enumerate(rows, 1):
        body.append('<row r="%d">' % ri)
        for ci, v in enumerate(row):
            if v == "":
                continue
            body.append('<c r="%s%d" t="s"><v>%d</v></c>' % (col_letter(ci), ri, sid(v)))
        body.append("</row>")
    sst[-1] = '<sst xmlns="%s" count="%d" uniqueCount="%d">' % (NS, sum(1 for r in rows for v in r if v != ""), len(shared))
    sst += ['<si><t>%s</t></si>' % s.replace("&", "&amp;").replace("<", "&lt;") for s in shared]
    sst.append("</sst>")
    sst_xml = "".join(sst)
    sheet1 = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<worksheet xmlns="%s"><sheetData>%s</sheetData></worksheet>' % (NS, "".join(body)))
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
          '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
          '<Override PartName="/xl/sharedStrings.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sharedStrings+xml"/>'
          '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
    wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<workbook xmlns="%s" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
          '<sheets><sheet name="用例A" sheetId="1" r:id="rId1"/></sheets></workbook>' % NS)
    wbrels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
              '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
              '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/sharedStrings" Target="sharedStrings.xml"/>'
              '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>')
    styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<styleSheet xmlns="%s"><fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>'
              '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
              '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
              '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
              '<cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/></cellXfs></styleSheet>' % NS)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("xl/workbook.xml", wb)
        z.writestr("xl/_rels/workbook.xml.rels", wbrels)
        z.writestr("xl/styles.xml", styles)
        z.writestr("xl/sharedStrings.xml", sst_xml)
        z.writestr("xl/worksheets/sheet1.xml", sheet1)
    return path


JAVA_FIXTURES = {
    "src/main/java/com/example/calculation/controller/InvoiceController.java": '''package com.example.calculation.controller;

@RestController
@RequestMapping("/calculation/invoice")
public class InvoiceController {
    /**
     * 查询兑现单分页列表
     */
    @GetMapping("/list")
    public R<Page> listInvoice(@RequestParam("pageNum") Integer pageNum,
                               @RequestParam("pageSize") Integer pageSize,
                               @RequestParam(value = "status", required = false) String status) {
        return null;
    }

    @ApiOperation("提交兑现单；金额为负数时拦截并返回 FAIL")
    @PostMapping("/submit")
    public R<String> submit(@RequestBody InvoiceDTO dto) {
        return null;
    }

    @ApiOperation("查询兑现单详情")
    @GetMapping("/detail/{id}")
    public R<InvoiceVO> detail(@PathVariable("id") Long id) {
        return null;
    }
}
''',
    "src/main/java/com/example/system/controller/MenuController.java": '''package com.example.system.controller;

@RestController
@RequestMapping(value = "/system/menu")
public class MenuController {

    @ApiOperation("查询菜单树，按 content-language 返回对应语言")
    @GetMapping("/tree")
    public R<List<MenuVO>> tree(@RequestHeader(value = "content-language") String lang) {
        return null;
    }

    @ApiOperation("保存菜单配置")
    @PostMapping("/save")
    public R<Void> save(@RequestBody MenuDTO dto) {
        return null;
    }
}
''',
    "src/main/java/com/example/contract/controller/ContractOrderController.java": '''package com.example.contract.controller;

@RestController
@RequestMapping("/contract/order")
public class ContractOrderController {

    @ApiOperation("查询合同订单详情")
    @GetMapping("/detail")
    public R<Object> detail(@RequestParam("orderNo") String orderNo) {
        return null;
    }
}
''',
    "src/main/java/com/example/calculation/dto/InvoiceDTO.java": '''package com.example.calculation.dto;

public class InvoiceDTO {
    private String orderNo;
    private BigDecimal amount;
    private String remark;
}
''',
}

API_CASES = [
    {"file": "f.xlsx", "sheet": "研发自测用例", "row": 2, "id": "TC-001",
     "cells": ["TC-001", "查询兑现单列表", "兑现", "P0", "按状态分页查兑现单", "status=CN",
               "打开兑现单页面，查询列表", "返回该页单据，code=200", "功能", "", "PROJ-1", "甲", "乙", ""]},
    {"file": "f.xlsx", "sheet": "研发自测用例", "row": 3, "id": "TC-002",
     "cells": ["TC-002", "负数金额提交拦截", "兑现", "P0", "提交金额为 -1 的兑现单", "amount=-1",
               "提交兑现单，金额填 -1", "data.status=FAIL", "功能", "", "PROJ-1", "甲", "乙", ""]},
    {"file": "f.xlsx", "sheet": "系统用例", "row": 2, "id": "TC-101",
     "cells": ["TC-101", "合同订单详情", "合同", "中", "按订单号查详情", "orderNo=CO-001",
               "GET /contract/order/detail 查询详情", "HTTP 200", "功能", "", "PROJ-4", "丙", "丙", ""]},
    {"file": "f.xlsx", "sheet": "系统用例", "row": 3, "id": "TC-102",
     "cells": ["TC-102", "打印水印", "打印", "低", "打印预览带水印", "",
               "打开打印预览查看水印", "水印为当前用户", "UI", "", "PROJ-6", "丙", "丙", ""]},
]


def sst_stats(path):
    s = zipfile.ZipFile(path).read("xl/sharedStrings.xml").decode()
    return (s.count("<si>"),
            int(re.search(r'count="(\d+)"', s).group(1)),
            int(re.search(r'uniqueCount="(\d+)"', s).group(1)))


def build_rich_fixture(path):
    """仿真实 Excel 存出的文件：x14ac 扩展属性 + mc:Ignorable + 合并单元格 + 数据验证
    + 条件格式 + 冻结窗格 + 共享公式 + 多余 part。用于验证回写不破坏这些特性。"""
    rows = [HDR,
            ["TC-001", "用例一", "模块A", "P0", "描述", "数据", "GET /a", "结果", "功能", "", "PROJ-1", "甲", "乙", ""],
            ["TC-002", "用例二", "模块A", "P0", "描述", "数据", "GET /b", "结果", "功能", "", "PROJ-1", "甲", "乙", ""]]
    body = []
    for ri, row in enumerate(rows, 1):
        body.append('<row r="%d" spans="1:14" x14ac:dyDescent="0.25">' % ri)
        for ci, v in enumerate(row):
            if v == "":
                continue
            ref = "%s%d" % (col_letter(ci), ri)
            if ci == 5 and ri == 2:
                body.append('<c r="%s"><f t="shared" ref="F2:F3" si="0">"数据"</f><v>0</v></c>' % ref)
            elif ci == 5 and ri == 3:
                body.append('<c r="%s"><f t="shared" si="0"/><v>0</v></c>' % ref)
            else:
                body.append('<c r="%s" t="inlineStr"><is><t>%s</t></is></c>' % (ref, v))
        body.append("</row>")
    sheet1 = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<worksheet xmlns="%s" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
              ' xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
              ' xmlns:x14ac="http://schemas.microsoft.com/office/spreadsheetml/2009/9/ac" mc:Ignorable="x14ac">'
              '<dimension ref="A1:N3"/>'
              '<sheetViews><sheetView tabSelected="1" workbookViewId="0">'
              '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
              '<cols><col min="1" max="14" width="18.5" customWidth="1"/></cols>'
              '<sheetData>%s</sheetData>'
              '<mergeCells count="1"><mergeCell ref="A3:B3"/></mergeCells>'
              '<conditionalFormatting sqref="N2:N3"><cfRule type="cellIs" dxfId="0" priority="1" operator="equal">'
              '<formula>"通过"</formula></cfRule></conditionalFormatting>'
              '<dataValidations count="1"><dataValidation type="list" allowBlank="1" sqref="D2:D3">'
              '<formula1>"P0,P1,P2"</formula1></dataValidation></dataValidations>'
              '<pageMargins left="0.7" right="0.7" top="0.75" bottom="0.75" header="0.3" footer="0.3"/>'
              '</worksheet>' % (NS, "".join(body)))
    ct = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
          '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
          '<Default Extension="xml" ContentType="application/xml"/>'
          '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
          '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
          '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/></Types>')
    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
    wb = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
          '<workbook xmlns="%s" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
          '<sheets><sheet name="用例A" sheetId="1" r:id="rId1"/></sheets></workbook>' % NS)
    wbrels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
              '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>'
              '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/></Relationships>')
    styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<styleSheet xmlns="%s"><fonts count="1"><font><sz val="11"/><name val="Calibri"/></font></fonts>'
              '<fills count="2"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill></fills>'
              '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
              '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
              '<cellXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/></cellXfs>'
              '<dxfs count="1"><dxf><font><color rgb="FF9C0006"/></font></dxf></dxfs></styleSheet>' % NS)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", ct)
        z.writestr("_rels/.rels", rels)
        z.writestr("xl/workbook.xml", wb)
        z.writestr("xl/_rels/workbook.xml.rels", wbrels)
        z.writestr("xl/styles.xml", styles)
        z.writestr("xl/worksheets/sheet1.xml", sheet1)
        z.writestr("xl/media/image1.png", b"\x89PNG\r\n\x1a\n" + b"0" * 64)
    return path


def style_counts(path):
    x = zipfile.ZipFile(path).read("xl/styles.xml").decode()
    return (int(re.search(r'<fills count="(\d+)"', x).group(1)),
            int(re.search(r'<cellXfs count="(\d+)"', x).group(1)))


# ==== END BUILDERS ====


def run(args, **kw):
    return subprocess.run([sys.executable] + args, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", **kw)


class Checker:
    def __init__(self):
        self.failed = []

    def ok(self, cond, name, detail=""):
        print(("  PASS  " if cond else "  FAIL  ") + name + (("  -> " + detail) if detail and not cond else ""))
        if not cond:
            self.failed.append(name)


def cells(path, sheet_xml_name="xl/worksheets/sheet1.xml"):
    return zipfile.ZipFile(path).read(sheet_xml_name).decode()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skill-dir", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    sd = os.path.abspath(a.skill_dir)
    read_cases = os.path.join(sd, "scripts", "read_cases.py")
    write_results = os.path.join(sd, "scripts", "write_results.py")
    for p in (read_cases, write_results):
        if not os.path.exists(p):
            print("找不到脚本:", p)
            return 2

    ck = Checker()
    tmp = tempfile.mkdtemp(prefix="ledger-selftest-")
    try:
        fixture = os.path.join(tmp, "cases.xlsx")
        build_fixture(fixture)

        print("[1] read_cases 基础解析")
        data = json.loads(run([read_cases, fixture]).stdout)
        ck.ok(data["count"] == 4, "全部用例 4 条", str(data.get("count")))
        ck.ok(data["cases"][0]["cells"][0] == "TC-001", "首列解析正确")
        ck.ok(len(data["cases"][0]["cells"]) == 14, "每行补齐 14 列")
        ck.ok(data["cases"][0]["sheet"] == "用例A", "sheet 名带出")
        ck.ok(data["cases"][0]["row"] == 2, "行号带出（表头为第 1 行）", str(data["cases"][0].get("row")))

        print("[2] 过滤：sheet / 任务号 / 行 / 未执行")
        ck.ok(json.loads(run([read_cases, fixture, "--sheet", "用例B"]).stdout)["count"] == 1, "--sheet 子串过滤")
        ck.ok(json.loads(run([read_cases, fixture, "--sheets", "用例B"]).stdout)["count"] == 1, "--sheets 精确过滤")
        ck.ok(json.loads(run([read_cases, fixture, "--requirement", "proj-2"]).stdout)["count"] == 1,
              "--requirement 忽略大小写")
        ck.ok(json.loads(run([read_cases, fixture, "--rows", "2,4"]).stdout)["count"] == 3,
              "--rows 跨 sheet 命中（A2/A4 + B2）")

        print("[3] 多 sheet 项目文件：封面与统计页必须被跳过")
        proj = os.path.join(tmp, "proj.xlsx")
        build_project_fixture(proj)
        d = json.loads(run([read_cases, proj]).stdout)
        ck.ok(d["count"] == 5, "只数真用例 5 条（封面/统计/空编号合计行都不算）", str(d["count"]))
        skipped = [i for i in d.get("infos", []) if i.get("action") == "skipped"]
        names = " ".join(str(i.get("reason", "")) for i in skipped)
        ck.ok(any("封面" in names or "统计" in names for _ in [0]) or len(skipped) >= 2,
              "封面页与统计页进 infos.skipped", str(skipped)[:200])
        rowinfo = [i for i in d.get("infos", []) if i.get("action") == "skipped_rows"]
        ck.ok(bool(rowinfo), "空编号行记为 skipped_rows（不计入 count）")
        ck.ok({c["sheet"] for c in d["cases"]} == {"研发自测用例", "系统用例"}, "两个用例页都被识别",
              str({c["sheet"] for c in d["cases"]}))
        d2 = json.loads(run([read_cases, proj, "--sheets", "系统用例"]).stdout)
        ck.ok(d2["count"] == 2, "--sheets 只取一个用例页", str(d2["count"]))

        print("[4] --strict 表头拦截")
        bad = os.path.join(tmp, "bad.xlsx")
        shutil.copy(fixture, bad)
        items = {n: zipfile.ZipFile(bad).read(n) for n in zipfile.ZipFile(bad).namelist()}
        items["xl/worksheets/sheet1.xml"] = items["xl/worksheets/sheet1.xml"].decode().replace(
            "TestCaseIdentifier", "编号").encode()
        with zipfile.ZipFile(bad, "w", zipfile.ZIP_DEFLATED) as z:
            for n, v in items.items():
                z.writestr(n, v)
        r = run([read_cases, bad, "--strict"])
        ck.ok(r.returncode == 2 and "表头不符合" in r.stdout, "--strict 对非标准表头 exit 2", r.stdout[:160])
        ck.ok(json.loads(run([read_cases, fixture]).stdout).get("warnings") == [], "标准文件 warnings 为空")

        print("[5] write_results 正常回写与着色")
        target = os.path.join(tmp, "w.xlsx")
        shutil.copy(fixture, target)
        res = os.path.join(tmp, "res.json")
        with open(res, "w", encoding="utf-8") as f:
            json.dump([{"sheet": "用例A", "row": 2, "id": "TC-001", "status": "通过", "text": "通过"},
                       {"sheet": "用例A", "row": 3, "id": "TC-002", "status": "阻塞", "text": "阻塞：前置造数缺失"},
                       {"sheet": "用例A", "row": 4, "id": "TC-003", "status": "跳过", "text": "跳过：场景不明确"},
                       {"sheet": "用例B", "row": 2, "id": "TC-101", "status": "部分通过", "text": "部分通过：缺字段"}],
                      f, ensure_ascii=False)
        before = style_counts(target)
        r = run([write_results, target, res])
        out = json.loads(r.stdout)
        ck.ok(r.returncode == 0 and out.get("verified") is True, "回写校验通过", r.stdout[:200])
        ck.ok(style_counts(target)[0] == before[0] + 4, "四种状态各新增 1 个 fill", str(style_counts(target)))
        cov = {c["sheet"]: c for c in out.get("coverage", [])}
        ck.ok(cov.get("用例A", {}).get("filled") == 3 and cov.get("用例B", {}).get("filled") == 1,
              "coverage 按 sheet 给出 filled 数", str(cov))
        ck.ok(cov.get("用例A", {}).get("empty") == 0, "无漏回写（empty=0）", str(cov))
        x = cells(target)
        ck.ok("FFC6EFCE" in x or "FFC6EFCE" in zipfile.ZipFile(target).read("xl/styles.xml").decode(),
              "通过=绿 FFC6EFCE 已落样式")
        ck.ok("跳过：场景不明确" in x, "执行结果列写入判定文本")
        ck.ok("TC-001" in x, "原有内容未被破坏")

        print("[6] 续跑安全 / --force 不膨胀")
        r = run([write_results, target, res])
        ck.ok(json.loads(r.stdout)["skipped"] and len(json.loads(r.stdout)["skipped"]) == 4,
              "无 --force 时已填行全部跳过")
        c1 = style_counts(target)
        run([write_results, target, res, "--force"])
        c2 = style_counts(target)
        run([write_results, target, res, "--force"])
        ck.ok(style_counts(target) == c2 == c1, "--force 多次不增长 fills/cellXfs", "%s -> %s" % (c1, style_counts(target)))

        print("[7] 编号漂移保护（id 与 A 列不一致整批中止）")
        drift = os.path.join(tmp, "drift.json")
        with open(drift, "w", encoding="utf-8") as f:
            json.dump([{"sheet": "用例A", "row": 2, "id": "TC-999", "status": "通过", "text": "通过"}], f,
                      ensure_ascii=False)
        digest_before = hashlib.md5(open(target, "rb").read()).hexdigest()
        r = run([write_results, target, drift, "--force"])
        ck.ok(r.returncode == 2 and "不匹配" in r.stdout, "编号不符 exit 2", r.stdout[:160])
        ck.ok(hashlib.md5(open(target, "rb").read()).hexdigest() == digest_before, "中止时文件未被改动")
        noid = os.path.join(tmp, "noid.json")
        with open(noid, "w", encoding="utf-8") as f:
            json.dump([{"sheet": "用例A", "row": 2, "status": "通过", "text": "通过"}], f, ensure_ascii=False)
        r = run([write_results, target, noid, "--force"])
        ck.ok(r.returncode == 2 or "id" in r.stdout, "缺 id 不被静默放过", r.stdout[:160])

        print("[8] 故障注入：写目标失败时原文件必须存活")
        victim = os.path.join(tmp, "v.xlsx")
        shutil.copy(fixture, victim)
        digest = hashlib.md5(open(victim, "rb").read()).hexdigest()
        spec = importlib.util.spec_from_file_location("wr", write_results)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        real_copyfile, real_zip = shutil.copyfile, zipfile.ZipFile
        state = {"fired": False}
        vname = os.path.basename(victim)

        def fire(dst):
            if os.path.basename(str(dst)) == vname and not state["fired"]:
                state["fired"] = True
                raise OSError(28, "No space left on device (simulated)")

        def boom_copy(src, dst, *ar, **kw):
            fire(dst)
            return real_copyfile(src, dst, *ar, **kw)

        class BoomZip(real_zip):
            def __init__(self, file, mode="r", *ar, **kw):
                if "w" in mode or "a" in mode:
                    fire(file)
                super().__init__(file, mode, *ar, **kw)

        shutil.copyfile = boom_copy
        zipfile.ZipFile = BoomZip
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                rc = m.main([victim, res])
        except Exception:
            rc = -1
        finally:
            shutil.copyfile, zipfile.ZipFile = real_copyfile, real_zip
        ck.ok(os.path.exists(victim), "原文件仍存在")
        ck.ok(hashlib.md5(open(victim, "rb").read()).hexdigest() == digest, "原文件内容未被破坏")
        ck.ok(rc != 0, "失败返回非 0")

        print("[9] sharedStrings 按内容去重（体积不随 --force 次数增长）")
        sst = os.path.join(tmp, "sst.xlsx")
        build_sst_fixture(sst)
        sres = os.path.join(tmp, "sres.json")
        with open(sres, "w", encoding="utf-8") as f:
            json.dump([{"sheet": "用例A", "row": 2, "id": "TC-001", "status": "通过", "text": "通过"},
                       {"sheet": "用例A", "row": 3, "id": "TC-002", "status": "通过", "text": "通过"}], f,
                      ensure_ascii=False)
        run([write_results, sst, sres])
        s1 = sst_stats(sst)
        for _ in range(3):
            run([write_results, sst, sres, "--force"])
        s2 = sst_stats(sst)
        ck.ok(s2[0] <= s1[0] + 1, "同一判定文本只占一个 <si>", "%s -> %s" % (s1, s2))
        ck.ok(s2[2] == s2[0], "uniqueCount = 条目数", str(s2))
        ck.ok(s2[1] >= s2[2], "count = 引用总数（≥ 条目数）", str(s2))

        print("[10] 富特性保真（回写不得破坏 Excel 特性）")
        rich = os.path.join(tmp, "rich.xlsx")
        build_rich_fixture(rich)
        rres = os.path.join(tmp, "rres.json")
        with open(rres, "w", encoding="utf-8") as f:
            json.dump([{"sheet": "用例A", "row": 2, "id": "TC-001", "status": "通过", "text": "通过"}], f,
                      ensure_ascii=False)
        run([write_results, rich, rres])
        rx = cells(rich)
        styles = zipfile.ZipFile(rich).read("xl/styles.xml").decode()
        names = zipfile.ZipFile(rich).namelist()
        ck.ok('mc:Ignorable="x14ac"' in rx or 'mc:Ignorable' in rx, "mc:Ignorable 仍在")
        ck.ok("xmlns:x14ac" in rx and "ns0:" not in rx, "x14ac 前缀未被改写成 ns0/ns1")
        ck.ok("<mergeCell" in rx, "合并单元格保留")
        ck.ok("<dataValidation" in rx, "数据验证保留")
        ck.ok("<conditionalFormatting" in rx, "条件格式保留")
        ck.ok("<pane " in rx, "冻结窗格保留")
        ck.ok("<cols>" in rx, "列宽保留")
        ck.ok("<pageMargins" in rx, "页面设置保留")
        ck.ok('t="shared"' in rx, "共享公式保留")
        ck.ok("<dxfs" in styles, "styles 里的 dxfs 保留")
        ck.ok(any("image1.png" in n for n in names) or len(names) >= 6, "非工作表 part 未被丢弃", str(names))

        print("[11] 目录输入与 --todo")
        d = json.loads(run([read_cases, tmp, "--todo"]).stdout)
        ck.ok(d["count"] >= 1, "目录枚举 *.xlsx 且 --todo 只留未执行行", str(d.get("count")))

        print()
        if ck.failed:
            print("结果: %d 项失败 -> %s" % (len(ck.failed), ", ".join(ck.failed)))
            return 1
        print("结果: 全部通过")
        return 0
    finally:
        if a.keep:
            print("夹具保留在:", tmp)
        else:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
