# -*- coding: utf-8 -*-
"""testcase-executor 自测：造夹具 → 读用例 → 回写 → 回读断言 → 故障注入。

用法:
    python selftest.py [--skill-dir <技能包目录>]

默认 skill-dir 为脚本同级目录的上一级（即 testcase-executor/）。
覆盖：14 列解析、sheet/行过滤、--todo、子集状态着色、--force 不膨胀样式、
      写入失败时原文件不丢（P0 回归）。
"""
import argparse
import contextlib
import hashlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import zipfile
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HDR = ["TestCaseIdentifier", "TestCaseName", "Module", "Priority", "Description",
       "Data", "Action", "Result", "Type", "Remark", "Requirement",
       "Owner", "Assignee", "执行结果"]
NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"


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


def build_fake_java_repo(root):
    for rel, body in JAVA_FIXTURES.items():
        p = os.path.join(root, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(body)
    return root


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


def run(args, **kw):
    r = subprocess.run([sys.executable] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", **kw)
    return r


class Checker:
    def __init__(self):
        self.failed = []

    def ok(self, cond, name, detail=""):
        print(("  PASS  " if cond else "  FAIL  ") + name + (("  -> " + detail) if detail and not cond else ""))
        if not cond:
            self.failed.append(name)


class _ApiStub(BaseHTTPRequestHandler):
    """HTTP 桩：/big 大响应（尾字段）、/redirect 302、其余回显方法。"""
    def log_message(self, *a):
        pass

    def _send(self, code, payload=None, headers=None):
        b = b"" if payload is None else json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(code)
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)

    def do_GET(self):
        if self.path.startswith("/big"):
            payload = {"code": 200, "data": {
                "rows": [{"id": i, "name": "单据%d" % i} for i in range(2000)],
                "tail_flag": "TAIL_MARKER_9999"}}
            self._send(200, payload)
        elif self.path.startswith("/whoami"):
            self._send(200, {"code": 200, "data": {
                "auth": self.headers.get("Authorization"),
                "clientid": self.headers.get("clientid")}})
        elif self.path.startswith("/redirect"):
            self._send(302, None, {"location": "/big"})
        else:
            self._send(200, {"code": 200, "path": self.path})

    def do_POST(self):
        n = int(self.headers.get("content-length") or 0)
        self.rfile.read(n)
        self._send(200, {"code": 200, "method": "POST"})

    do_DELETE = do_POST


class _LoginStub(BaseHTTPRequestHandler):
    """最小登录桩：/system/login 校验 tester/p@ss，其余返回 404。"""
    def log_message(self, *a):
        pass

    def do_POST(self):
        n = int(self.headers.get("content-length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except Exception:
            body = {}
        if self.path.startswith("/system/login") and body.get("username") == "tester" \
                and body.get("password") == "p@ss":
            resp = {"code": 200, "msg": "ok", "data": {"access_token": "TOKEN-ABC", "expire_in": 7200}}
        elif self.path.startswith("/system/login"):
            resp = {"code": 401, "msg": "用户名或密码错误", "data": None}
        else:
            resp = {"code": 404, "msg": "no"}
        b = json.dumps(resp, ensure_ascii=False).encode()
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)


def _write_env_conf(path, port, password="p@ss", username="", user_sql=""):
    c = {"envs": {"dev": {
        "baseUrl": "http://127.0.0.1:%d/api" % port,
        "loginUrl": "http://127.0.0.1:%d/system/login" % port,
        "clientId": "cid-1",
        "db": {"host": "127.0.0.1", "port": 5432, "database": "appdb", "user": "u", "cmd": ""},
        "autoLogin": {"username": username, "userSql": user_sql, "password": password,
                      "passwordEnv": "TESTCASE_SELFTEST_PASSWORD"}}}}
    with open(path, "w", encoding="utf-8") as f:
        json.dump(c, f, ensure_ascii=False)


def _run_json(args):
    r = subprocess.run([sys.executable] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    line = (r.stdout or "").strip().splitlines()
    try:
        return r.returncode, json.loads(line[-1]) if line else {}
    except json.JSONDecodeError:
        return r.returncode, {"raw": r.stdout[:300], "stderr": r.stderr[:300]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--skill-dir", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--keep", action="store_true")
    a = ap.parse_args()
    sd = os.path.abspath(a.skill_dir)

    def _resolve(name):
        """脚本可位于本 Skill，也可位于同仓的 case-ledger-sync（两 Skill 共仓时）。"""
        for c in (os.path.join(sd, "scripts", name),
                  os.path.join(os.path.dirname(sd), "case-ledger-sync", "scripts", name),
                  os.path.join(os.path.dirname(sd), "api-case-runner", "scripts", name)):
            if os.path.exists(c):
                return c
        return os.path.join(sd, "scripts", name)
    read_cases = _resolve("read_cases.py")
    write_results = _resolve("write_results.py")
    for p in (read_cases, write_results):
        if not os.path.exists(p):
            print("找不到脚本:", p)
            return 2
    ck = Checker()
    tmp = tempfile.mkdtemp(prefix="testcase-selftest-")
    try:
        fixture = os.path.join(tmp, "cases.xlsx")
        build_fixture(fixture)
        print("[1] read_cases")

        r = run([read_cases, fixture])
        data = json.loads(r.stdout)
        ck.ok(data["count"] == 4, "全部用例 4 条", str(data["count"]))
        ck.ok(data["cases"][0]["cells"][0] == "TC-001", "首列解析正确")
        ck.ok(len(data["cases"][0]["cells"]) == 14, "每行补齐 14 列")

        r = run([read_cases, fixture, "--sheet", "用例B"])
        ck.ok(json.loads(r.stdout)["count"] == 1, "--sheet 过滤")

        r = run([read_cases, fixture, "--requirement", "proj-2"])
        ck.ok(json.loads(r.stdout)["count"] == 1, "--requirement 忽略大小写")

        r = run([read_cases, fixture, "--rows", "2,4"])
        ck.ok(json.loads(r.stdout)["count"] == 3, "--rows 过滤（两个 sheet 的 2 行 + 4 行）",
              str(json.loads(r.stdout)["count"]))

        print("[2] write_results 正常回写")
        target = os.path.join(tmp, "w.xlsx")
        shutil.copy(fixture, target)
        res = os.path.join(tmp, "res.json")
        with open(res, "w", encoding="utf-8") as f:
            json.dump([{"sheet": "用例A", "row": 2, "id": "TC-001", "status": "通过", "text": "通过"},
                       {"sheet": "用例A", "row": 3, "id": "TC-002", "status": "阻塞", "text": "阻塞：前置造数缺失"},
                       {"sheet": "用例A", "row": 4, "id": "TC-003", "status": "跳过", "text": "跳过：场景不明确"}],
                      f, ensure_ascii=False)
        before = style_counts(target)
        r = run([write_results, target, res])
        out = json.loads(r.stdout)
        ck.ok(r.returncode == 0 and out["verified"] is True, "回写校验通过", r.stdout[:300])
        ck.ok(style_counts(target)[0] == before[0] + 3, "三种状态只新增 3 个 fill（含跳过灰）",
              str(style_counts(target)))

        print("[3] --force 重跑不膨胀 / 续跑安全 / 编号错位保护")
        r = run([write_results, target, res])
        ck.ok(json.loads(r.stdout)["skipped"] and len(json.loads(r.stdout)["skipped"]) == 3,
              "无 --force 时跳过已填行")
        c1 = style_counts(target)
        r = run([write_results, target, res, "--force"])
        ck.ok(style_counts(target) == c1, "--force 后 fills/cellXfs 不增长",
              "%s -> %s" % (c1, style_counts(target)))
        r = run([read_cases, target, "--todo"])
        ck.ok(json.loads(r.stdout)["count"] == 1, "--todo 只剩未执行行", str(json.loads(r.stdout)["count"]))

        drift = os.path.join(tmp, "drift.json")
        with open(drift, "w", encoding="utf-8") as f:
            json.dump([{"sheet": "用例A", "row": 2, "id": "TC-999", "status": "通过", "text": "通过"}],
                      f, ensure_ascii=False)
        digest_before = hashlib.md5(open(target, "rb").read()).hexdigest()
        r = run([write_results, target, drift, "--force"])
        ck.ok(r.returncode == 2 and "不匹配" in r.stdout, "编号不符整批中止（exit 2）", r.stdout[:200])
        ck.ok(hashlib.md5(open(target, "rb").read()).hexdigest() == digest_before,
              "中止时文件未被改动")

        print("[4] 故障注入：写目标失败时原文件必须存活")
        victim = os.path.join(tmp, "v.xlsx")
        shutil.copy(fixture, victim)
        digest = hashlib.md5(open(victim, "rb").read()).hexdigest()
        spec = importlib.util.spec_from_file_location("wr", write_results)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        real_copyfile = shutil.copyfile
        real_zipfile = zipfile.ZipFile
        state = {"fired": False}
        victim_name = os.path.basename(victim)

        def fire(dst):
            if os.path.basename(dst) == victim_name and not state["fired"]:
                state["fired"] = True
                raise OSError(28, "No space left on device (simulated)")

        def boom_copy(src, dst, *ar, **kw):
            fire(dst)
            return real_copyfile(src, dst, *ar, **kw)

        class BoomZip(real_zipfile):
            def __init__(self, file, mode="r", *ar, **kw):
                if "w" in mode or "a" in mode:
                    fire(str(file))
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
            shutil.copyfile = real_copyfile
            zipfile.ZipFile = real_zipfile
        ck.ok(os.path.exists(victim), "原文件仍存在")
        ck.ok(os.path.exists(victim) and hashlib.md5(open(victim, "rb").read()).hexdigest() == digest,
              "原文件内容未被破坏")
        ck.ok(rc != 0, "失败返回非 0")

        print("[5] 非标准表头 fail-fast（可选增强，未实现时仅告警）")
        bad = os.path.join(tmp, "bad.xlsx")
        shutil.copy(fixture, bad)
        items = {n: zipfile.ZipFile(bad).read(n) for n in zipfile.ZipFile(bad).namelist()}
        items["xl/worksheets/sheet1.xml"] = items["xl/worksheets/sheet1.xml"].decode().replace(
            "TestCaseIdentifier", "编号").encode()
        with zipfile.ZipFile(bad, "w", zipfile.ZIP_DEFLATED) as z:
            for n, d in items.items():
                z.writestr(n, d)
        r = run([read_cases, bad])
        strict = r.returncode != 0
        print("       当前行为: exit=%d, stderr=%s" % (r.returncode, r.stderr.strip()[:80]))
        ck.ok(True, "（信息项）非标准表头是否阻断: %s" % ("是" if strict else "否，仅 WARN"))
        r2 = run([read_cases, bad, "--strict"])
        ck.ok(r2.returncode == 2 and "表头不符合" in r2.stdout, "--strict 对非标准表头报错退出", r2.stdout[:200])
        r3 = run([read_cases, fixture])
        ck.ok(json.loads(r3.stdout).get("warnings") == [], "标准文件 warnings 为空")

        print("[6] auto_login 自动登录（账号自动获取，不向用户二次确认）")
        al = _resolve("auto_login.py")
        if not os.path.exists(al):
            ck.ok(False, "auto_login.py 存在（v1.3.0 起）")
        else:
            port = 18082
            srv = ThreadingHTTPServer(("127.0.0.1", port), _LoginStub)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                env = dict(os.environ)
                for k in ("TESTCASE_PASSWORD", "TESTCASE_SELFTEST_PASSWORD"):
                    env.pop(k, None)

                def al_run(args):
                    r = subprocess.run([sys.executable, al] + args, capture_output=True, text=True,
                                       encoding="utf-8", errors="replace", env=env)
                    lines = (r.stdout or "").strip().splitlines()
                    try:
                        return r.returncode, json.loads(lines[-1]) if lines else {}
                    except json.JSONDecodeError:
                        return r.returncode, {"raw": (r.stdout or "")[:300]}

                cfg = os.path.join(tmp, "env.local.json")
                _write_env_conf(cfg, port, username="tester")
                rc, o = al_run(["--env", "dev", "--config", cfg])
                ck.ok(rc == 0 and o.get("token") == "TOKEN-ABC", "配置账号+口令换到 token", o)
                ck.ok(o.get("account", {}).get("source") == "config", "账号来源标记 config", o.get("account"))

                _write_env_conf(cfg, port, username="", user_sql="SELECT user_name FROM sys_user LIMIT 1")
                rc, o = al_run(["--env", "dev", "--config", cfg, "--db-cmd", "echo tester"])
                ck.ok(rc == 0 and o.get("account", {}).get("source") == "db",
                      "账号由环境库自动取（db.cmd 模拟）", o)
                ck.ok(o.get("account", {}).get("username") == "tester", "库返回的账号被直接采用")

                _write_env_conf(cfg, port, username="tester", password="wrong")
                rc, o = al_run(["--env", "dev", "--config", cfg])
                ck.ok(rc != 0 and o.get("stage") == "login", "口令错误判 login 失败", o)
                ck.ok("wrong" not in json.dumps(o, ensure_ascii=False), "错误输出不含口令明文", o)

                _write_env_conf(cfg, port, username="tester", password="")
                rc, o = al_run(["--env", "dev", "--config", cfg])
                ck.ok(rc != 0 and o.get("stage") == "config", "缺口令一次补齐即可（stage=config）", o)

                _write_env_conf(cfg, port, username="tester")
                rc, o = al_run(["--env", "dev", "--config", cfg, "--dry-run"])
                ck.ok(rc == 0 and o.get("dryRun") is True and "token" not in o,
                      "--dry-run 只解析不发请求、不返回 token", o)

                rc, o = al_run(["--env", "dev", "--config", cfg, "--discover", "--db-cmd",
                                "echo sys_user.user_name"])
                ck.ok(rc == 0 and o.get("candidates") == ["sys_user.user_name"], "--discover 返回候选表/列", o)
            finally:
                srv.shutdown()
                srv.server_close()

        print("[7] call_api 响应抽取 / 重定向 / 写操作护栏")
        api = _resolve("call_api.mjs")
        node = shutil.which("node")
        if not api or not os.path.exists(api) or not node:
            ck.ok(True, "（信息项）未装 Node，跳过 call_api 用例")
        else:
            port = 18083
            api_srv = ThreadingHTTPServer(("127.0.0.1", port), _ApiStub)
            threading.Thread(target=api_srv.serve_forever, daemon=True).start()
            try:
                def api_run(spec, args):
                    p = os.path.join(tmp, "req.json")
                    with open(p, "w", encoding="utf-8") as f:
                        json.dump(spec, f, ensure_ascii=False)
                    r = subprocess.run([node, api, p] + args, capture_output=True, text=True,
                                       encoding="utf-8", errors="replace")
                    try:
                        return r.returncode, json.loads(r.stdout)
                    except json.JSONDecodeError:
                        return r.returncode, {"raw": (r.stdout or "")[:200]}

                base = "http://127.0.0.1:%d" % port
                rc, o = api_run({"method": "GET", "url": base + "/big"}, ["--extract", "data.tail_flag"])
                ck.ok(o.get("extract") == "TAIL_MARKER_9999", "被截断的响应仍能取到末尾字段", o.get("extractError"))
                ck.ok(o.get("truncated") is True, "默认 4000 字节截断标记正确")

                rc, o = api_run({"method": "GET", "url": base + "/big"}, ["--max-body", "0"])
                ck.ok(o.get("truncated") is False and o.get("size") > 10000, "--max-body 0 输出全量")

                rc, o = api_run({"method": "GET", "url": base + "/redirect"}, ["--follow", "3"])
                ck.ok(o.get("status") == 200 and o.get("redirects"), "302 跟随到目标", o)

                rc, o = api_run({"method": "DELETE", "url": base + "/echo"}, [])
                ck.ok(rc == 4 and o.get("blocked") is True, "未放行时 DELETE 被拦截（exit 4）", o)

                rc, o = api_run({"method": "DELETE", "url": base + "/echo"}, ["--allow-danger"])
                ck.ok(rc == 0 and o.get("status") == 200, "--allow-danger 后放行", o)

                ck.ok(not os.path.exists(os.path.join(tmp, "req.json")), "req.json 读后即删")
            finally:
                api_srv.shutdown()
                api_srv.server_close()
        print("[8] 项目文件多 sheet：封面/统计页不误判，跨 sheet 回写有覆盖度")
        proj = build_project_fixture(os.path.join(tmp, "project.xlsx"))
        r = run([read_cases, proj])
        d = json.loads(r.stdout)
        ck.ok(d["count"] == 5, "只取 3+2 条真用例（封面/统计/合计行不算）", str(d["count"]))
        infos = d.get("infos") or []
        skipped_sheets = {i["sheet"] for i in infos if i.get("action") == "skipped"}
        ck.ok(skipped_sheets == {"封面", "统计"}, "封面/统计页被跳过并记入 infos", str(skipped_sheets))
        sk_rows = [i for i in infos if i.get("action") == "skipped_rows"]
        ck.ok(sk_rows and sk_rows[0]["rows"] == 2, "用例页内 2 行合计/空编号行被跳过",
              str(sk_rows))
        ck.ok({c["sheet"] for c in d["cases"]} == {"研发自测用例", "系统用例"}, "用例跨两个 sheet 汇总")

        r = run([read_cases, proj, "--sheets", "系统用例"])
        ck.ok(json.loads(r.stdout)["count"] == 2, "--sheets 精确过滤只取系统用例", r.stdout[:120])
        r = run([read_cases, proj, "--sheets", "研发自测用例"])
        ck.ok(json.loads(r.stdout)["count"] == 3, "--sheets 精确过滤只取研发自测用例")

        pw = os.path.join(tmp, "pw.xlsx")
        shutil.copy(proj, pw)
        pres = os.path.join(tmp, "pres.json")
        with open(pres, "w", encoding="utf-8") as f:
            json.dump([{"sheet": "研发自测用例", "row": 2, "id": "TC-001", "status": "通过", "text": "通过"},
                       {"sheet": "研发自测用例", "row": 3, "id": "TC-002", "status": "不通过", "text": "不通过：-1 未拦"},
                       {"sheet": "系统用例", "row": 2, "id": "TC-101", "status": "通过", "text": "通过"}],
                      f, ensure_ascii=False)
        r = run([write_results, pw, pres])
        o = json.loads(r.stdout)
        cov = {c["sheet"]: c for c in o.get("coverage", [])}
        ck.ok(o.get("verified") is True, "跨 sheet 回写校验通过", r.stdout[:300])
        ck.ok(cov.get("研发自测用例", {}).get("rows") == 3 and cov["研发自测用例"]["filled"] == 2
              and cov["研发自测用例"]["empty"] == 1, "研发自测用例覆盖度 3/2/1", str(cov.get("研发自测用例")))
        ck.ok(cov.get("系统用例", {}).get("rows") == 2 and cov["系统用例"]["filled"] == 1
              and cov["系统用例"]["empty"] == 1, "系统用例覆盖度 2/1/1", str(cov.get("系统用例")))
        r = run([read_cases, pw, "--todo"])
        ck.ok(json.loads(r.stdout)["count"] == 2, "--todo 跨 sheet 仅剩 2 条未执行",
              str(json.loads(r.stdout)["count"]))

        print("[8b] sharedStrings 去重：反复 --force 不膨胀")
        sstf = build_sst_fixture(os.path.join(tmp, "sst.xlsx"))
        s0 = sst_stats(sstf)
        with open(pres, "w", encoding="utf-8") as f:
            json.dump([{"sheet": "用例A", "row": 2, "id": "TC-001", "status": "通过", "text": "通过"},
                       {"sheet": "用例A", "row": 3, "id": "TC-002", "status": "通过", "text": "通过"}],
                      f, ensure_ascii=False)
        for i in range(3):
            r = run([write_results, sstf, pres] + ([] if i == 0 else ["--force"]))
            ck.ok(json.loads(r.stdout)["verified"] is True, "第 %d 次回写校验通过" % (i + 1))
        s1 = sst_stats(sstf)
        ck.ok(s1[0] == s0[0] + 1, "只新增 1 个共享字符串（「通过」复用）", "%s -> %s" % (s0, s1))
        ck.ok(s1[1] == 40 and s1[2] == s1[0], "count=引用总数、uniqueCount=条目数", str(s1))

        print("[9] call_api 执行台账 + 代理版本护栏")
        if not node:
            ck.ok(True, "（信息项）未装 Node，跳过")
        else:
            port = 18085
            log_srv = ThreadingHTTPServer(("127.0.0.1", port), _ApiStub)
            threading.Thread(target=log_srv.serve_forever, daemon=True).start()
            try:
                lp = os.path.join(tmp, "run.jsonl")
                base = "http://127.0.0.1:%d" % port
                spec = {"method": "POST", "url": base + "/echo",
                        "headers": {"Authorization": "Bearer SECRET-TOKEN"}, "body": {"a": 1}}

                def api_log(spec_obj, extra):
                    p = os.path.join(tmp, "req2.json")
                    with open(p, "w", encoding="utf-8") as f:
                        json.dump(spec_obj, f, ensure_ascii=False)
                    return subprocess.run([node, api, p] + extra, capture_output=True, text=True,
                                          encoding="utf-8", errors="replace")

                api_log(spec, ["--log", lp, "--case", "TC-007", "--seq", "1"])
                api_log(spec, ["--log", lp, "--case", "TC-007", "--seq", "2", "--typo-flag"])
                led = open(lp, encoding="utf-8").read() if os.path.exists(lp) else ""
                lines = [json.loads(x) for x in led.strip().splitlines()]
                ck.ok(len(lines) == 2, "台账按请求逐行追加", str(len(lines)))
                ck.ok(lines[0]["case"] == "TC-007" and lines[0]["seq"] == 1, "台账带 case/seq")
                ck.ok(all("SECRET-TOKEN" not in led for _ in [0]) and "headers" not in led
                      and "body" not in led, "台账不含 token/headers/body")
                r = api_log(spec, ["--typo-flag"])
                ck.ok(json.loads(r.stdout).get("unknownArgs") == ["--typo-flag"], "拼错的开关被回报",
                      r.stdout[:150])
                r = api_log(spec, ["--use-proxy"])
                o = json.loads(r.stdout) if r.stdout.strip().startswith("{") else {}
                major = int(subprocess.run([node, "-p", "process.versions.node.split('.')[0]"],
                                           capture_output=True, text=True).stdout.strip() or 0)
                if major < 24:
                    ck.ok(r.returncode == 3 and "Node >= 24" in json.dumps(o, ensure_ascii=False),
                          "Node<24 下 --use-proxy 明确报错（exit 3）", r.stdout[:150])
                else:
                    ck.ok(True, "（信息项）Node>=24，跳过代理版本护栏")
            finally:
                log_srv.shutdown()
                log_srv.server_close()

        print("[10] run_plan 批量执行")
        runplan = _resolve("run_plan.mjs")
        if not node or not os.path.exists(runplan):
            ck.ok(False, "run_plan.mjs 存在（v1.3.0 起）")
        else:
            port = 18086
            srv3 = ThreadingHTTPServer(("127.0.0.1", port), _ApiStub)
            threading.Thread(target=srv3.serve_forever, daemon=True).start()
            try:
                base = "http://127.0.0.1:%d" % port
                plan = {"concurrency": 3, "cases": [
                    {"id": "TC-001", "sheet": "研发自测用例", "row": 2,
                     "requests": [{"method": "GET", "url": base + "/echo", "expect": {"status": 200, "code": 200}}]},
                    {"id": "TC-002", "sheet": "研发自测用例", "row": 3,
                     "requests": [{"method": "GET", "url": base + "/echo?x=1", "expect": {"code": 200}},
                                  {"method": "GET", "url": base + "/echo", "expect": {"code": 500}}]},
                    {"id": "TC-101", "sheet": "系统用例", "row": 2,
                     "requests": [{"method": "DELETE", "url": base + "/del", "expect": {"status": 200}}]},
                ]}
                pp = os.path.join(tmp, "plan.json")
                with open(pp, "w", encoding="utf-8") as f:
                    json.dump(plan, f, ensure_ascii=False)
                rp_res = os.path.join(tmp, "results.jsonl")
                rp_log = os.path.join(tmp, "rp.jsonl")
                r = subprocess.run([node, runplan, pp, "--results", rp_res, "--log", rp_log],
                                   capture_output=True, text=True, encoding="utf-8", errors="replace")
                o = json.loads(r.stdout)
                ck.ok(o["cases"] == 3 and o["requests"] == 4, "3 用例 4 请求", o)
                ck.ok(o["casePassed"] == 1 and o["blocked"] == 1 and o["requestsFailed"] == 2,
                      "通过/拦截/失败计数正确（TC-002 断言不符 + DELETE 拦截）", o)
                ck.ok(len(open(rp_res, encoding="utf-8").read().strip().splitlines()) == 4,
                      "results.jsonl 4 行")
                ck.ok(len(open(rp_log, encoding="utf-8").read().strip().splitlines()) == 4,
                      "批量台账 4 行")
                r = subprocess.run([node, runplan, pp, "--allow-danger"],
                                   capture_output=True, text=True, encoding="utf-8", errors="replace")
                o = json.loads(r.stdout)
                ck.ok(o["blocked"] == 0 and o["casePassed"] == 2, "放行后 DELETE 不再拦截", o["blocked"])
            finally:
                srv3.shutdown()
                srv3.server_close()

        print("[11] 富特性文件回写保真（真实 Excel 存出的样子）")
        rich = build_rich_fixture(os.path.join(tmp, "rich.xlsx"))
        rres = os.path.join(tmp, "rrich.json")
        with open(rres, "w", encoding="utf-8") as f:
            json.dump([{"sheet": "用例A", "row": 2, "id": "TC-001", "status": "通过", "text": "通过"},
                       {"sheet": "用例A", "row": 3, "id": "TC-002", "status": "不通过", "text": "不通过：x"}],
                      f, ensure_ascii=False)
        r = run([write_results, rich, rres])
        ck.ok(r.returncode == 0 and json.loads(r.stdout)["verified"] is True, "富特性文件回写成功",
              r.stdout[:200])
        zz = zipfile.ZipFile(rich)
        sh = zz.read("xl/worksheets/sheet1.xml").decode()
        ck.ok("A3:B3" in sh, "合并单元格保留")
        ck.ok("dataValidation" in sh and "P0,P1,P2" in sh, "数据验证保留")
        ck.ok("conditionalFormatting" in sh, "条件格式保留")
        ck.ok("<pane" in sh, "冻结窗格保留")
        ck.ok("<col " in sh, "列宽保留")
        ck.ok('t="shared"' in sh, "共享公式保留")
        ck.ok('xmlns:x14ac=' in sh and 'mc:Ignorable="x14ac"' in sh,
              "mc:Ignorable 前缀引用未失效（ns0/ns1 改写会导致 Excel 报修复）")
        ck.ok("x14ac:dyDescent" in sh, "x14ac 行属性与前缀保留")
        ck.ok("xl/media/image1.png" in zz.namelist(), "工作表外的 part 原样保留")
        ck.ok("dxfs" in zz.read("xl/styles.xml").decode(), "styles 的 dxfs 保留")

        print("[12] 用例 → 接口自动映射（扫仓库注解，不人工指定 URL）")
        api_index = _resolve("api_index.py")
        if not os.path.exists(api_index):
            ck.ok(False, "api_index.py 存在（v1.4.0 起）")
        else:
            repo = build_fake_java_repo(os.path.join(tmp, "repo"))
            apx = os.path.join(tmp, "api_cases.json")
            with open(apx, "w", encoding="utf-8") as f:
                json.dump({"files": ["f.xlsx"], "count": len(API_CASES), "warnings": [],
                           "infos": [], "cases": API_CASES}, f, ensure_ascii=False)
            apidx = os.path.join(tmp, "api_index.json")
            applan = os.path.join(tmp, "api_plan.json")
            aprep = os.path.join(tmp, "api_map.json")
            r = run([api_index, "--repo", repo, "--out-index", apidx, "--quiet"])
            idx = json.load(open(apidx, encoding="utf-8")) if os.path.exists(apidx) else {}
            ck.ok(r.returncode == 0 and idx.get("count", 0) >= 5, "扫到 5 个以上接口",
                  str(idx.get("count")))
            paths = {(x["http"], x["path"]) for x in idx.get("routes", [])}
            ck.ok(("GET", "/calculation/invoice/list") in paths, "类级 @RequestMapping + 方法级路径拼接正确")
            ck.ok(any(x["desc"] == "查询兑现单分页列表" for x in idx.get("routes", [])),
                  "Javadoc 描述被抽到（无 @ApiOperation 也能用）")
            ck.ok(idx.get("types", {}).get("InvoiceDTO"), "@RequestBody 的 DTO 字段被扫到")

            r = run([api_index, "--cases", apx, "--index", apidx, "--base-url", "http://h/api",
                     "--out", applan, "--report", aprep, "--quiet"])
            mp = json.load(open(aprep, encoding="utf-8")) if os.path.exists(aprep) else {}
            plan2 = json.load(open(applan, encoding="utf-8")) if os.path.exists(applan) else {}
            by_id = {m["id"]: m for m in mp.get("mapping", [])}
            ck.ok(r.returncode == 0 and plan2.get("cases"), "生成 plan.json", r.stdout[:200])
            ck.ok(by_id.get("TC-001", {}).get("route", {}).get("path") == "/calculation/invoice/list",
                  "中文「查询兑现单列表」自动匹配到 /invoice/list",
                  str(by_id.get("TC-001", {}).get("route")))
            ck.ok(by_id.get("TC-002", {}).get("route", {}).get("path") == "/calculation/invoice/submit",
                  "「负数金额提交拦截」自动匹配到 /invoice/submit",
                  str(by_id.get("TC-002", {}).get("route")))
            ck.ok(by_id.get("TC-101", {}).get("score") == 1.0,
                  "用例里写明 URL 的直接命中（满分）",
                  str(by_id.get("TC-101", {}).get("score")))
            ck.ok(by_id.get("TC-102", {}).get("unmapped") is True,
                  "纯 UI 用例（打印水印）判为未匹配，不硬凑接口")
            req = next((c for c in plan2.get("cases", []) if c["id"] == "TC-002"), {})
            rq = (req.get("requests") or [{}])[0]
            ck.ok(set(rq.get("body") or {}) == {"orderNo", "amount", "remark"},
                  "POST 请求体按 DTO 字段自动生成骨架", str(rq.get("body")))
            ck.ok(rq.get("expect", {}).get("data.status") == "FAIL", "断言从「预期结果」列解析出来",
                  str(rq.get("expect")))
            q1 = next((c for c in plan2.get("cases", []) if c["id"] == "TC-001"), {})
            ck.ok("/invoice/list?pageNum=&pageSize=&status=" in ((q1.get("requests") or [{}])[0].get("url") or ""),
                  "GET 查询参数按 @RequestParam 拼到 URL",
                  str((q1.get("requests") or [{}])[0].get("url")))
            ck.ok(all(c["requests"] for c in plan2["cases"] if c["id"] != "TC-102"),
                  "未匹配的用例不发请求（不凑数）")

            print("[13] run_plan --auth-from：plan 里只留占位，token 运行时注入")
            runplan = _resolve("run_plan.mjs")
            if not node or not os.path.exists(runplan):
                ck.ok(False, "run_plan.mjs 存在")
            else:
                port = 18087
                srv4 = ThreadingHTTPServer(("127.0.0.1", port), _ApiStub)
                threading.Thread(target=srv4.serve_forever, daemon=True).start()
                try:
                    base = "http://127.0.0.1:%d" % port
                    plan3 = {"cases": [{"id": "TC-900", "requests": [
                        {"method": "GET", "url": base + "/whoami",
                         "headers": {"Authorization": "Bearer <token>"},
                         "expect": {"status": 200, "resp.data.auth": "Bearer T-REAL"}}]}]}
                    p3 = os.path.join(tmp, "plan3.json")
                    with open(p3, "w", encoding="utf-8") as f:
                        json.dump(plan3, f, ensure_ascii=False)
                    authf = os.path.join(tmp, "auth.json")
                    with open(authf, "w", encoding="utf-8") as f:
                        json.dump({"token": "T-REAL", "clientId": "C-1"}, f)
                    r = subprocess.run([node, runplan, p3, "--auth-from", authf],
                                       capture_output=True, text=True, encoding="utf-8", errors="replace")
                    o = json.loads(r.stdout)
                    ck.ok(o["requestsPassed"] == 1, "占位被替换成真实 token 后断言通过", o.get("failed"))
                    body_txt = open(p3, encoding="utf-8").read()
                    ck.ok('"Authorization": "Bearer <token>"' in body_txt,
                          "plan.json 保持 <token> 占位，真实 token 只在内存里")
                    r = subprocess.run([node, runplan, p3], capture_output=True, text=True,
                                       encoding="utf-8", errors="replace")
                    o = json.loads(r.stdout)
                    ck.ok(o["requestsFailed"] == 1, "不给 --auth-from 时不冒充已认证（断言失败而非绿灯）", o)
                finally:
                    srv4.shutdown()
                    srv4.server_close()

    finally:
        if not a.keep:
            shutil.rmtree(tmp, ignore_errors=True)

    print("\n结果: %s" % ("全部通过" if not ck.failed else "失败 %d 项: %s" % (len(ck.failed), ck.failed)))
    return 0 if not ck.failed else 1


if __name__ == "__main__":
    sys.exit(main())
