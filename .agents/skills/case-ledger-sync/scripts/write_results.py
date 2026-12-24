# -*- coding: utf-8 -*-
"""回写 标准测试用例 xlsx 的执行结果：填「执行结果」列（第 14 列）并按结果整行着色。

用法:
    python write_results.py <用例.xlsx> <results.json> [--force]

results.json:
    [{"sheet": "研发自测用例", "row": 2, "id": "TC-001", "status": "通过", "text": "通过"}]
    id 可选但强烈建议：带 id 时与 A 列编号比对，不符整批中止（防插行导致结果错位）。

着色（整行填充，字体不动）:
    通过=FFC6EFCE(绿)  部分通过=FFFFEB9C(黄)  不通过/阻塞=FFFFC7CE(红)  跳过=FFD9D9D9(灰)
已填「执行结果」的行默认跳过（续跑安全），--force 覆盖。
先写临时文件回读校验（zip 完整 / XML 良构 / 结果文本 / 行填充色），全部通过才覆盖目标。
覆盖前复制「<原名>.bak.xlsx」备份，用 copyfile 覆盖（不删除原文件），
任何写入异常或回读校验失败都从备份还原，原文件不会因回写失败而丢失；
目标文件被 Excel 占用时自动另存「<原名>-修正版.xlsx」，原文件保持不动。
重复回写复用等价 fill/xf 不膨胀；结果文本超长时行高自适应。
纯标准库 zipfile，无 openpyxl 依赖。
"""
import copy
import json
import math
import os
import re
import shutil
import sys
import zipfile
from xml.etree import ElementTree as ET

NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
RNS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
PRNS = "{http://schemas.openxmlformats.org/package/2006/relationships}"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"

FILLS = {"通过": "FFC6EFCE", "部分通过": "FFFFEB9C", "不通过": "FFFFC7CE",
         "阻塞": "FFFFC7CE", "跳过": "FFD9D9D9"}
STATUS_ORDER = ["通过", "部分通过", "不通过", "阻塞", "跳过"]
RESULT_COL = 13
SUMMARY_RE = re.compile(r"^\s*(合\s*计|总\s*计|小\s*计|total|sum)\s*[:：]?\s*$", re.I)

ET.register_namespace("", "http://schemas.openxmlformats.org/spreadsheetml/2006/main")


def col_letter(idx):
    s = ""
    n = idx + 1
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def col_idx(ref):
    m = re.match(r"([A-Z]+)", ref)
    n = 0
    for ch in m.group(1):
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def display_units(s):
    return sum(2 if ord(ch) > 127 else 1 for ch in s)


def est_height(text):
    lines = 0
    for seg in text.split("\n"):
        lines += max(1, math.ceil(display_units(seg) / 9))
    return min(409, max(15, lines * 15 + 6))


def xml_bytes(root):
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            + ET.tostring(root, encoding="unicode")).encode("utf-8")


XMLNS_RE = re.compile(r'xmlns:([A-Za-z_][\w.-]*)="([^"]+)"')
_registered_prefixes = set()


def keep_namespace_prefixes(raw):
    """沿用原文件的命名空间前缀，再解析。

    ElementTree 默认把未注册的命名空间改写成 ns0/ns1…，而 `mc:Ignorable="x14ac"`
    这类属性的值是对**前缀**的引用，前缀一改就变成悬空引用，Excel 打开会提示
    「发现不可读取的内容/需要修复」。真实 Excel/WPS 存出的文件行上普遍带
    `x14ac:dyDescent`，所以这里必须先按原文注册前缀。
    """
    text = raw.decode("utf-8") if isinstance(raw, (bytes, bytearray)) else raw
    for prefix, uri in XMLNS_RE.findall(text):
        if prefix in _registered_prefixes:
            continue
        try:
            ET.register_namespace(prefix, uri)
            _registered_prefixes.add(prefix)
        except ValueError:
            pass
    return ET.fromstring(text)



def cell_text(c, shared):
    t = c.get("t")
    if t == "inlineStr":
        isel = c.find(NS + "is")
        return "".join(x.text or "" for x in isel.iter(NS + "t")) if isel is not None else ""
    if t == "s":
        v = c.find(NS + "v")
        if v is not None and v.text and v.text.isdigit() and int(v.text) < len(shared):
            return shared[int(v.text)]
        return ""
    v = c.find(NS + "v")
    return v.text if v is not None else ""


def parse_workbook(entries):
    wb = keep_namespace_prefixes(entries["xl/workbook.xml"])
    rels = ET.fromstring(entries["xl/_rels/workbook.xml.rels"])
    relmap = {r.get("Id"): r.get("Target") for r in rels.findall(PRNS + "Relationship")}
    sheets = []
    for sh in wb.find(NS + "sheets"):
        target = relmap[sh.get(RNS + "id")]
        if not target.startswith("xl/"):
            target = "xl/" + target.lstrip("/")
        sheets.append((sh.get("name"), target))
    return sheets


def verify_written(path, seen, skipped):
    """回读校验已写文件，返回错误列表（空 = 通过）。"""
    errors = []
    with zipfile.ZipFile(path) as z:
        if z.testzip() is not None:
            errors.append("zip 成员损坏")
        for n in z.namelist():
            if n.endswith((".xml", ".rels")):
                try:
                    ET.fromstring(z.read(n))
                except ET.ParseError as e:
                    errors.append(f"XML 解析失败 {n}: {e}")
        if not errors:
            style_root = ET.fromstring(z.read("xl/styles.xml"))
            xfs = style_root.find(NS + "cellXfs").findall(NS + "xf")
            fills = style_root.find(NS + "fills").findall(NS + "fill")
            skip_keys = {(s["sheet"], s["row"]) for s in skipped}
            all_entries = {n: z.read(n) for n in z.namelist()}
            for name, target in parse_workbook(all_entries):
                root2 = ET.fromstring(all_entries[target])
                rows2 = {}
                for row_el in root2.iter(NS + "row"):
                    rn = row_el.get("r")
                    if rn:
                        rows2[int(rn)] = row_el
                for (sn, rn), (st, txt) in seen.items():
                    if sn != name or rn not in rows2 or (sn, rn) in skip_keys:
                        continue
                    got_text = ""
                    fill_ok = False
                    for c in rows2[rn].findall(NS + "c"):
                        if col_idx(c.get("r")) == RESULT_COL:
                            t = c.get("t")
                            if t == "s":
                                v = c.find(NS + "v")
                                if v is not None and v.text:
                                    sroot = ET.fromstring(all_entries["xl/sharedStrings.xml"])
                                    sis = sroot.findall(NS + "si")
                                    if int(v.text) < len(sis):
                                        got_text = "".join(x.text or "" for x in sis[int(v.text)].iter(NS + "t"))
                            else:
                                isel = c.find(NS + "is")
                                got_text = "".join(x.text or "" for x in isel.iter(NS + "t")) if isel is not None else ""
                        s = c.get("s")
                        if s is not None and int(s) < len(xfs) and xfs[int(s)].get("applyFill") == "1":
                            fid = xfs[int(s)].get("fillId")
                            if fid and int(fid) < len(fills):
                                fg = fills[int(fid)].find(NS + "patternFill/" + NS + "fgColor")
                                if fg is not None and fg.get("rgb") == FILLS[st]:
                                    fill_ok = True
                    if txt not in got_text:
                        errors.append(f"{sn} 行 {rn} 执行结果文本回读不符")
                    if not fill_ok:
                        errors.append(f"{sn} 行 {rn} 行填充色回读不符 ({st})")
    return errors


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 2
    xlsx, res_path = argv[0], argv[1]
    force = "--force" in argv[2:]

    for label, p in (("用例文件", xlsx), ("results 文件", res_path)):
        if not os.path.exists(p):
            print(json.dumps({"error": f"{label}不存在: {p}"}, ensure_ascii=False))
            return 1
    try:
        with open(res_path, encoding="utf-8") as f:
            results = json.load(f)
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        print(json.dumps({"error": f"results 文件解析失败: {e}"}, ensure_ascii=False))
        return 1
    if not isinstance(results, list):
        print(json.dumps({"error": "results 须为 JSON 数组"}, ensure_ascii=False))
        return 1
    seen = {}
    ids = {}
    missing_ids = []
    for r in results:
        if r.get("status") not in FILLS:
            print(json.dumps({"error": f"非法 status: {r.get('status')!r} (允许 {'/'.join(STATUS_ORDER)})"}, ensure_ascii=False))
            return 1
        if not isinstance(r.get("row"), int) or r["row"] < 2:
            print(json.dumps({"error": f"非法 row: {r.get('row')!r}"}, ensure_ascii=False))
            return 1
        seen[(r.get("sheet"), r["row"])] = (r["status"], str(r.get("text") or "").strip() or r["status"])
        if r.get("id"):
            ids[(r.get("sheet"), r["row"])] = str(r["id"]).strip()
        else:
            missing_ids.append((r.get("sheet"), r["row"]))

    # id 是行号漂移校验的唯一依据：缺了就退化成「按行号盲写」，插行即错位。
    # 因此缺 id 一律整批拒绝，而不是静默跳过校验（宁可报错，不要写错）。
    if missing_ids:
        print(json.dumps({"error": "results 条目缺少 id（用例编号），无法校验行号漂移，已中止（未写入任何行）",
                          "missing": [{"sheet": s, "row": n} for s, n in missing_ids[:20]],
                          "hint": "按 read_cases 输出的 cases[].id 补齐后重试"},
                         ensure_ascii=False))
        return 2

    with zipfile.ZipFile(xlsx) as z:
        entries = {n: z.read(n) for n in z.namelist()}
    sheets = parse_workbook(entries)
    sheet_map = {name: target for name, target in sheets}
    for name, _ in seen:
        if name not in sheet_map:
            print(json.dumps({"error": f"sheet 不存在: {name!r}（现有: {[s[0] for s in sheets]}）"}, ensure_ascii=False))
            return 1

    shared_root = None
    shared = []
    if "xl/sharedStrings.xml" in entries:
        shared_root = keep_namespace_prefixes(entries["xl/sharedStrings.xml"])
        shared = ["".join(t.text or "" for t in si.iter(NS + "t")) for si in shared_root.findall(NS + "si")]

    styles = keep_namespace_prefixes(entries["xl/styles.xml"])
    fills_el = styles.find(NS + "fills")
    xfs_el = styles.find(NS + "cellXfs")
    xf_snapshot = xfs_el.findall(NS + "xf")

    used = []
    for (st, _) in seen.values():
        if st not in used:
            used.append(st)

    # fillId 必须等于实际追加位置（此前用 STATUS_ORDER 枚举序号，状态为子集时越界）；
    # 等价 fill/xf 直接复用，--force 重跑不膨胀 styles
    status_fill = {}
    fill_snap = fills_el.findall(NS + "fill")
    for st in STATUS_ORDER:
        if st not in used:
            continue
        reuse = None
        for idx, f in enumerate(fill_snap):
            pf = f.find(NS + "patternFill")
            if pf is not None and pf.get("patternType") == "solid":
                fg = pf.find(NS + "fgColor")
                if fg is not None and fg.get("rgb") == FILLS[st]:
                    reuse = idx
                    break
        if reuse is not None:
            status_fill[st] = reuse
            continue
        f = ET.SubElement(fills_el, NS + "fill")
        pf = ET.SubElement(f, NS + "patternFill")
        pf.set("patternType", "solid")
        fg = ET.SubElement(pf, NS + "fgColor")
        fg.set("rgb", FILLS[st])
        bg = ET.SubElement(pf, NS + "bgColor")
        bg.set("indexed", "64")
        status_fill[st] = len(fill_snap)
        fill_snap.append(f)
    fills_el.set("count", str(len(fill_snap)))

    xf_map = {}
    xf_serials = [ET.tostring(x) for x in xf_snapshot]

    def get_xf(orig_s, fill_id):
        key = (orig_s, fill_id)
        if key not in xf_map:
            src = xf_snapshot[orig_s] if 0 <= orig_s < len(xf_snapshot) else xf_snapshot[0]
            new = copy.deepcopy(src)
            new.set("fillId", str(fill_id))
            new.set("applyFill", "1")
            serial = ET.tostring(new)
            hit = next((i for i, s in enumerate(xf_serials) if s == serial), None)
            if hit is not None:
                xf_map[key] = hit
            else:
                xfs_el.append(new)
                xf_map[key] = len(xf_serials)
                xf_serials.append(serial)
        return xf_map[key]

    si_index = {}
    for i, s in enumerate(shared):
        si_index.setdefault(s, i)

    def append_shared(text):
        # 复用已有 sharedString，避免每次 --force 追加重复条目把文件撑大
        if text in si_index:
            return si_index[text]
        si = ET.SubElement(shared_root, NS + "si")
        t = ET.SubElement(si, NS + "t")
        t.set(XML_SPACE, "preserve")
        t.text = text
        idx = len(shared_root.findall(NS + "si")) - 1
        si_index[text] = idx
        shared.append(text)   # 保持 shared 与 si 顺序对齐，便于回读新写入的单元格
        return idx

    updated, skipped, coverage = [], [], []

    for name, target in sheet_map.items():
        rows_wanted = {row: (st, txt) for (sn, row), (st, txt) in seen.items() if sn == name}
        if not rows_wanted:
            continue
        root = keep_namespace_prefixes(entries[target])
        rows_by_num = {}
        for row_el in root.iter(NS + "row"):
            rn = row_el.get("r")
            if rn:
                rows_by_num[int(rn)] = row_el
        # 行号 + 用例编号双校验：读取与回写之间插行/删行会让结果整体错位，
        # 编号不符直接整批中止（fail-closed），不做"先写了再说"
        mismatch = []
        for rn in rows_wanted:
            want = ids.get((name, rn))
            row_el = rows_by_num.get(rn)
            if not want or row_el is None:
                continue
            first = row_el.find(NS + "c")
            got = cell_text(first, shared).strip() if first is not None else ""
            if got != want:
                mismatch.append({"sheet": name, "row": rn, "expected": want, "actual": got})
        if mismatch:
            print(json.dumps({"error": "用例编号与行号不匹配，已中止（未写入任何行，请重新读用例后回写）",
                              "mismatch": mismatch[:20], "count": len(mismatch)},
                             ensure_ascii=False, indent=1))
            return 2
        for rn, (st, txt) in rows_wanted.items():
            if rn not in rows_by_num:
                print(json.dumps({"error": f"{name} 行 {rn} 不存在"}, ensure_ascii=False))
                return 1
            row_el = rows_by_num[rn]
            result_cell = None
            for c in row_el.findall(NS + "c"):
                if col_idx(c.get("r")) == RESULT_COL:
                    result_cell = c
                    break
            if result_cell is not None and cell_text(result_cell, shared).strip() and not force:
                skipped.append({"sheet": name, "row": rn, "status": st, "reason": "已有执行结果，未带 --force 跳过"})
                continue
            base_s = None
            for c in row_el.findall(NS + "c"):
                if col_idx(c.get("r")) == 1 and c.get("s") is not None:
                    base_s = int(c.get("s"))
                    break
            if result_cell is None:
                result_cell = ET.Element(NS + "c")
                result_cell.set("r", f"{col_letter(RESULT_COL)}{rn}")
                if shared_root is not None:
                    result_cell.set("t", "s")
                    v = ET.SubElement(result_cell, NS + "v")
                    v.text = str(append_shared(txt))
                else:
                    result_cell.set("t", "inlineStr")
                    isel = ET.SubElement(result_cell, NS + "is")
                    t = ET.SubElement(isel, NS + "t")
                    t.set(XML_SPACE, "preserve")
                    t.text = txt
                if base_s is not None:
                    result_cell.set("s", str(base_s))
                insert_at = len(row_el)
                for i, c in enumerate(row_el):
                    if col_idx(c.get("r")) > RESULT_COL:
                        insert_at = i
                        break
                row_el.insert(insert_at, result_cell)
            else:
                if result_cell.get("t") == "s" and shared_root is not None:
                    v = result_cell.find(NS + "v")
                    if v is None:
                        v = ET.SubElement(result_cell, NS + "v")
                    v.text = str(append_shared(txt))
                else:
                    for child in list(result_cell):
                        result_cell.remove(child)
                    result_cell.set("t", "inlineStr")
                    isel = ET.SubElement(result_cell, NS + "is")
                    t = ET.SubElement(isel, NS + "t")
                    t.set(XML_SPACE, "preserve")
                    t.text = txt
            new_ht = est_height(txt)
            if new_ht >= 36 and new_ht > float(row_el.get("ht") or 15):
                row_el.set("ht", str(int(new_ht)))
                row_el.set("customHeight", "1")
            fill_id = status_fill[st]
            for c in row_el.findall(NS + "c"):
                orig_s = int(c.get("s")) if c.get("s") is not None else 0
                c.set("s", str(get_xf(orig_s, fill_id)))
            updated.append({"sheet": name, "row": rn, "status": st})

        max_r = max(rows_by_num)
        dim = root.find(NS + "dimension")
        if dim is not None:
            dim.set("ref", f"A1:{col_letter(RESULT_COL)}{max_r}")
        entries[target] = xml_bytes(root)

        # 覆盖度：这个 sheet 里有多少条用例、多少条已有结果（漏回写一眼能看出来）
        total = filled = 0
        for rn2, r2 in rows_by_num.items():
            if rn2 < 2:
                continue
            cells2 = r2.findall(NS + "c")
            a_cell = next((c for c in cells2 if col_idx(c.get("r")) == 0), None)
            if a_cell is None or not cell_text(a_cell, shared).strip():
                continue
            a_txt = cell_text(a_cell, shared)
            if SUMMARY_RE.match(a_txt):
                # 首列「合计/总计/小计」的汇总行与 read_cases 口径一致，不计入用例数
                continue
            total += 1
            rc2 = next((c for c in cells2 if col_idx(c.get("r")) == RESULT_COL), None)
            if rc2 is not None and cell_text(rc2, shared).strip():
                filled += 1
        coverage.append({"sheet": name, "rows": total, "filled": filled, "empty": total - filled})

    xfs_el.set("count", str(len(xfs_el.findall(NS + "xf"))))
    entries["xl/styles.xml"] = xml_bytes(styles)
    if shared_root is not None:
        # count 是共享字符串的引用总数，uniqueCount 才是条目数（此前把两者都写成条目数）
        refs = 0
        for n, d in entries.items():
            if n.startswith("xl/worksheets/") and n.endswith(".xml"):
                refs += d.count(b't="s"')
        shared_root.set("count", str(refs))
        shared_root.set("uniqueCount", str(len(shared_root.findall(NS + "si"))))
        entries["xl/sharedStrings.xml"] = xml_bytes(shared_root)

    # 先写临时文件并回读校验，全部通过后才覆盖目标（校验失败原文件不动）。
    tmp_path = xlsx + ".tmp-check"
    try:
        with zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED) as z:
            for n, d in entries.items():
                z.writestr(n, d)
    except PermissionError:
        print(json.dumps({"error": f"无法写临时文件: {tmp_path}"}, ensure_ascii=False))
        return 1
    errors = verify_written(tmp_path, seen, skipped)
    if errors:
        try:
            os.remove(tmp_path)
        except OSError:
            pass
        print(json.dumps({"error": "回写内容校验未通过，原文件未改动", "errors": errors},
                         ensure_ascii=False, indent=1))
        return 1

    # 本机 MoveFile 类操作会被 AV/DSM 过滤器拦（WinError 17），覆盖沿用生成器验证过的
    # 「先删目标、再直写目标」模式；被 Excel 占用（PermissionError）时另存 -修正版。
    # 落盘：不删除原文件，先用 copyfile 覆盖（打开失败则不截断原文件），
    # 覆盖前复制 .bak，任何异常都把 .bak 还原回去，杜绝「原文件已删、写入失败」的空窗。
    written = xlsx
    base, ext = os.path.splitext(xlsx)
    backup = base + ".bak" + ext
    try:
        shutil.copy2(xlsx, backup)
    except OSError:
        backup = None  # 备份失败不阻断，但覆盖失败时无法还原，需在结果中告警

    def _cleanup():
        for p in (tmp_path,):
            try:
                os.remove(p)
            except OSError:
                pass

    def _restore():
        if not backup:
            return False
        try:
            shutil.copyfile(backup, xlsx)
            return True
        except OSError:
            return False

    try:
        shutil.copyfile(tmp_path, written)
    except PermissionError:
        written = base + "-修正版" + ext
        try:
            shutil.copyfile(tmp_path, written)
        except OSError as e:
            _restore()
            _cleanup()
            if backup:
                try:
                    os.remove(backup)
                except OSError:
                    pass
            print(json.dumps({"error": f"输出文件被占用（请关闭 Excel 后重试）: {written}",
                              "detail": str(e)}, ensure_ascii=False))
            return 1
    except OSError as e:
        restored = _restore()
        _cleanup()
        if restored and backup:
            try:
                os.remove(backup)
            except OSError:
                pass
        print(json.dumps({"error": "写入目标文件失败，已用备份还原原文件",
                          "detail": str(e), "restored": restored}, ensure_ascii=False))
        return 1
    _cleanup()

    errors = verify_written(written, seen, skipped)
    if errors and backup and written == xlsx:
        # 回读校验失败：用备份还原，避免交付一个坏文件
        try:
            shutil.copyfile(backup, xlsx)
        except OSError:
            pass
    if backup:
        try:
            os.remove(backup)
        except OSError:
            pass
    print(json.dumps({
        "path": written,
        "updated": updated,
        "skipped": skipped,
        "coverage": coverage,
        "verified": not errors,
        "errors": errors,
        "restored": bool(errors and backup),
    }, ensure_ascii=False, indent=1))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
