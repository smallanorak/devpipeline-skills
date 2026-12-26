#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""用例 → 接口自动映射：扫后端仓库建路由索引，再按用例文本自动生成执行计划。

两步用法（也可一步跑完）：

    # 1) 建索引（扫一次，可复用；换分支后重扫）
    python scripts/api_index.py --repo D:\\workspaces\\your-service --out api_index.json

    # 2) 用例 → plan.json（不写死任何 URL，全靠匹配）
    python scripts/api_index.py --cases cases.json --index api_index.json --base-url https://api.example.internal/api --out plan.json

一步（直接把 xlsx 喂进来，内部先 read_cases）：

    python scripts/api_index.py --repo D:\\workspaces\\your-service --xlsx 用例.xlsx --base-url ... --out plan.json

匹配依据（按权重）：接口中文描述（@ApiOperation/@Operation/@ApiOperationSupport/Javadoc）
与用例「用例名+描述+步骤+预期」的中文相似度 0.55；英文词（路径段/方法名/字段）重合 0.20；
路径段命中 0.15；请求方法意图一致（查询→GET、提交→POST…）0.10。
用例里写明了 URL（如 `GET /calculation/invoice/list`）的直接满分命中。

输出：--out 写 plan.json（可直接喂 scripts/run_plan.mjs）；stdout 打印映射报告
（每条用例选中的接口、置信度、备选、断言来源），低置信条目带 review:true 仍会给出请求，
失败时可据此解释，不需要用户人工指定接口。
"""
import argparse
import glob
import json
import os
import re
import sys

NS_HTTP = {"GET", "POST", "PUT", "DELETE", "PATCH"}

# 跨语言/同义提示：用例用中文，接口描述常夹英文（content-language/export/approve…）
SYNONYM_HINTS = [
    ({"英文", "英文版", "en_us", "english", "英语"}, {"language", "lang", "i18n", "多语言", "语言"}),
    ({"导出", "下载", "excel"}, {"export", "download", "导出"}),
    ({"导入", "上传", "excel"}, {"import", "upload"}),
    ({"审批", "审批流", "流程"}, {"approve", "workflow", "flow", "审批"}),
    ({"菜单", "导航"}, {"menu", "导航"}),
    ({"列表", "分页", "查询"}, {"list", "page", "query"}),
    ({"详情", "明细"}, {"detail", "info", "明细"}),
    ({"删除", "作废"}, {"delete", "remove", "delete"}),
    ({"新增", "创建", "新建"}, {"add", "create", "save"}),
    ({"附件", "文件"}, {"file", "attachment", "upload"}),
]


def synonym_hit(text, route_blob):
    """用例文本与接口描述/路径之间的同义桥接，命中返回命中的词对。"""
    lt, lb = text.lower(), route_blob.lower()
    hits = []
    for zh_set, en_set in SYNONYM_HINTS:
        left = any(w in lt for w in zh_set)
        right = any(w in lb for w in en_set)
        if left and right:
            hits.extend([w for w in zh_set if w in lt][:1])
    return hits

INTENT = [
    ({"查询", "获取", "列表", "详情", "导出", "搜索", "查看", "加载", "下载", "分页", "树"}, {"GET"}),
    ({"新增", "新建", "创建", "提交", "保存", "导入", "上传", "发起", "审批", "计算", "生成"}, {"POST"}),
    ({"修改", "更新", "编辑", "调整", "变更", "启用", "停用"}, {"PUT", "POST"}),
    ({"删除", "移除", "清空", "作废"}, {"DELETE", "POST"}),
]

MAPPING_ANN = re.compile(
    r"@(Get|Post|Put|Delete|Patch|Request)Mapping\s*(?:\(([^)]*)\))?", re.S)
CLASS_DECL = re.compile(r"\b(?:public\s+)?(?:final\s+)?class\s+(\w+)")
METHOD_SIG = re.compile(r"(?:public|protected)\s+[\w<>\[\],.\s?]+\s+(\w+)\s*\(")
DESC_PATTERNS = [
    re.compile(r"@ApiOperation\s*\(\s*(?:value\s*=\s*)?\"([^\"]{1,120})\""),
    re.compile(r"@Operation\s*\([^)]*summary\s*=\s*\"([^\"]{1,120})\""),
]
JAVADOC_RE = re.compile(r"/\*\*(.{0,400}?)\*/", re.S)


def javadoc_text(chunk):
    """取 chunk 里最后一段 Javadoc 的正文（去掉每行前的 * 与 @tag）。"""
    found = JAVADOC_RE.findall(chunk)
    if not found:
        return ""
    body = found[-1]
    lines = []
    for ln in body.splitlines():
        ln = re.sub(r"^\s*\*+\s?", "", ln).strip()
        if not ln or ln.startswith("@"):
            continue
        lines.append(ln)
    return " ".join(lines)[:120]


def strip_punct(s):
    return re.sub(r"[^\w\u4e00-\u9fff]+", "", s or "")


def cjk_bigrams(s):
    s = re.sub(r"[^\u4e00-\u9fff]", "", s or "")
    return {s[i:i + 2] for i in range(len(s) - 1)}


def en_tokens(s):
    return {w.lower() for w in re.findall(r"[A-Za-z]{3,}", s or "")}


def camel_words(name):
    return [w.lower() for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])", name or "") if len(w) >= 3]


def norm_path(p):
    p = (p or "").strip()
    p = re.sub(r"\{[^}]*\}", "{id}", p)
    p = re.sub(r"/+", "/", p)
    if p and not p.startswith("/"):
        p = "/" + p
    return p.rstrip("/") or "/"


def ann_args(raw):
    """从注解参数里取 path 与 method。"""
    path = ""
    m = re.search(r"(?:value|path)\s*=\s*(\{[^}]*\}|\"[^\"]*\")", raw)
    if m:
        seg = re.findall(r"\"([^\"]*)\"", m.group(1))
        path = seg[0] if seg else ""
    else:
        m = re.search(r"^\s*\"([^\"]*)\"", raw)
        if m:
            path = m.group(1)
    http = ""
    m = re.search(r"method\s*=\s*(?:\{[^}]*\}|RequestMethod\.\w+)", raw)
    if m:
        ms = re.findall(r"RequestMethod\.(GET|POST|PUT|DELETE|PATCH)", m.group(0))
        http = ms[0] if ms else ""
    return path, http


def split_params(sig):
    """按顶层逗号切分方法参数（忽略泛型/注解括号内的逗号）。"""
    out, depth, cur = [], 0, []
    for ch in sig:
        if ch in "(<[{":
            depth += 1
        elif ch in ")>]}":
            depth -= 1
        if ch == "," and depth == 0:
            out.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    if cur:
        out.append("".join(cur))
    return [s.strip() for s in out if s.strip()]


def parse_params(sig_params):
    """解析参数及其位置；@RequestBody 取参数名与 DTO 类型。"""
    out = []
    for seg in split_params(sig_params):
        tail = re.search(r"(\w+)\s*$", seg)
        name = tail.group(1) if tail else ""
        typed = re.search(r"([A-Z]\w*)\s+" + re.escape(name) + r"\s*$", seg) if name else None
        type_name = typed.group(1) if typed else ""
        m = re.search(r"@(RequestParam|PathVariable|RequestBody|RequestHeader)", seg)
        if m:
            kind = m.group(1)
            if kind == "RequestBody":
                out.append({"in": "body", "name": name, "type": type_name})
                continue
            explicit = re.search(r"(?:value\s*=\s*)?\"([\w.]+)\"", seg)
            pname = explicit.group(1) if explicit else name
            loc = {"RequestParam": "query", "PathVariable": "path",
                   "RequestHeader": "header"}[kind]
            out.append({"in": loc, "name": pname})
            continue
        if name and name not in ("String", "int", "long", "Integer", "Long", "boolean"):
            out.append({"in": "query", "name": name})
    return out


def read_signature(src, open_paren):
    """从 '(' 位置读到与之配对的 ')'，返回参数文本（注解里的括号不会截断）。"""
    depth, i = 0, open_paren
    while i < len(src):
        if src[i] == "(":
            depth += 1
        elif src[i] == ")":
            depth -= 1
            if depth == 0:
                return src[open_paren + 1:i]
        i += 1
    return ""


def parse_java(path):
    try:
        src = open(path, "r", encoding="utf-8", errors="replace").read()
    except OSError:
        return []
    cls_m = CLASS_DECL.search(src)
    if not cls_m:
        return []
    class_name = cls_m.group(1)
    head = src[:cls_m.start()]
    class_path = ""
    for m in MAPPING_ANN.finditer(head):
        p, _ = ann_args(m.group(2) or "")
        if p:
            class_path = p
    routes = []
    last_end = 0
    for m in MAPPING_ANN.finditer(src):
        ann, raw = m.group(1), m.group(2) or ""
        if m.start() < cls_m.start():
            last_end = m.end()
            continue
        mpath, http = ann_args(raw)
        http = http or (ann.upper() if ann != "Request" else "GET")
        if http not in NS_HTTP:
            http = "GET"
        sig = METHOD_SIG.search(src, m.end(), m.end() + 800)
        if not sig:
            continue
        handler = sig.group(1)
        if handler == "class":
            continue
        sig_params = read_signature(src, sig.end() - 1)
        # 描述只在本方法的注解区里找：从上一条映射/上一个方法的 `}` 之后开始，
        # 避免把上一个方法的 @ApiOperation 误配到当前接口（否则主权重信号全错）
        region_start = max(last_end, src.rfind("}", 0, m.start()) + 1, m.start() - 400)
        back = src[region_start:m.start()]
        desc = ""
        for pat in DESC_PATTERNS:
            found = pat.findall(back)
            if found:
                desc = found[-1].strip()
                break
        if not desc:
            desc = javadoc_text(back)
        full = norm_path((class_path or "") + "/" + (mpath or ""))
        routes.append({
            "http": http,
            "path": full,
            "class": class_name,
            "handler": handler,
            "desc": desc,
            "params": parse_params(sig_params),
            "file": path,
            "line": src.count("\n", 0, m.start()) + 1,
        })
        last_end = sig.end()
    return routes


TYPE_FIELD = re.compile(
    r"(?:private|protected)\s+(?!static)([\w<>,.\[\]\s?]+?)\s+(\w+)\s*(?:=[^;]*)?;")


def scan_types(root, patterns=("**/*.java",)):
    """扫 DTO/VO 字段，供 @RequestBody 自动生成请求体骨架。"""
    files = []
    for pat in patterns:
        files.extend(glob.glob(os.path.join(root, pat), recursive=True))
    types = {}
    for f in files:
        if not os.path.isfile(f):
            continue
        try:
            src = open(f, "r", encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        for m in CLASS_DECL.finditer(src):
            cname = m.group(1)
            brace = src.find("{", m.end())
            if brace < 0:
                continue
            body, depth, i = [], 1, brace + 1
            while i < len(src) and depth > 0:
                if src[i] == "{":
                    depth += 1
                elif src[i] == "}":
                    depth -= 1
                elif depth == 1:
                    body.append(src[i])
                i += 1
            fields = []
            for fm in TYPE_FIELD.finditer("".join(body)):
                ftype, fname = fm.group(1).strip(), fm.group(2)
                if fname in ("serialVersionUID",):
                    continue
                fields.append({"name": fname, "type": ftype})
            if fields:
                types.setdefault(cname, fields[:40])
    return types


def scan_repo(root, patterns=("**/*.java",)):
    files = []
    for pat in patterns:
        files.extend(glob.glob(os.path.join(root, pat), recursive=True))
    files = [f for f in files if os.path.isfile(f)]
    routes, seen = [], set()
    for f in files:
        for r in parse_java(f):
            key = (r["http"], r["path"], r["handler"])
            if key in seen:
                continue
            seen.add(key)
            routes.append(r)
    routes.sort(key=lambda r: (r["path"], r["http"]))
    return routes


def route_text(r):
    seg = [s for s in r["path"].split("/") if s and not s.startswith("{")]
    return {
        "desc": r.get("desc") or "",
        "en": en_tokens(r["path"]) | set(camel_words(r["handler"])) | en_tokens(r.get("desc") or ""),
        "segs": [s.lower() for s in seg],
    }


def case_text(cells):
    name, desc, action, result = cells[1], cells[4], cells[6], cells[7]
    return " ".join([name, desc, action, result])


def intent_methods(text):
    hit = set()
    for words, methods in INTENT:
        if any(w in text for w in words):
            hit |= methods
    return hit


def explicit_paths(text):
    return [norm_path(m) for m in re.findall(r"(/[A-Za-z][\w/{}-]*(?:/[\w/{}-]+)*)", text or "")]


def score(cells, route):
    text = case_text(cells)
    rtext = route_text(route)
    detail = {}

    # 1) 用例里写死了 URL：直接命中
    for p in explicit_paths(text):
        if route["path"].endswith(p) or p.endswith(route["path"]):
            return 1.0, {"explicit": True, "path": p}

    # 2) 中文描述相似度：以接口描述为分母并做上限截断，
    #    否则长描述（带参数说明的那种）会把命中稀释掉
    cb = cjk_bigrams(text)
    rb = cjk_bigrams(rtext["desc"]) | cjk_bigrams(route.get("handler") or "")
    inter = cb & rb
    desc_s = min(1.0, len(inter) / max(1, min(len(rb), 6))) if (rb and cb) else 0.0
    detail["desc"] = round(desc_s, 3)
    detail["descHit"] = "、".join(sorted(inter)[:6])

    # 3) 英文词重合（路径段/方法名/字段）
    ce = en_tokens(text)
    en_s = len(ce & rtext["en"]) / max(1, len(ce & rtext["en"]) + 2) if (ce & rtext["en"]) else 0.0
    detail["en"] = round(en_s, 3)
    detail["enHit"] = "、".join(sorted(ce & rtext["en"])[:6])

    # 4) 路径段命中
    seg_hit = [s for s in rtext["segs"] if len(s) >= 3 and s in text.lower()]
    path_s = len(seg_hit) / max(1, len(rtext["segs"])) if rtext["segs"] else 0.0
    detail["path"] = round(path_s, 3)
    detail["pathHit"] = "、".join(seg_hit[:6])

    # 5) 请求方法意图；用例没写动作动词时优先 GET（只读），
    #    写接口本来就要额外确认，默认偏向不会改数据的那个
    want = intent_methods(text)
    if want:
        intent_s = 1.0 if route["http"] in want else 0.0
    else:
        intent_s = 0.8 if route["http"] == "GET" else 0.45
    detail["intent"] = intent_s

    # 6) 同义/跨语言桥接（用例写「英文菜单」，接口描述写 content-language 这种）
    blob = " ".join([rtext["desc"], route["path"], route["handler"]])
    syn_hits = synonym_hit(text, blob)
    syn_s = 1.0 if syn_hits else 0.0
    detail["synonym"] = syn_s
    detail["synonymHit"] = "、".join(syn_hits[:4])

    total = 0.50 * desc_s + 0.18 * en_s + 0.12 * path_s + 0.10 * intent_s + 0.10 * syn_s
    # 意图相反（用例是查询，接口却是 POST/PUT/DELETE）时降权，避免把只读用例
    # 派到「保存/删除」这类会改数据的接口上
    if want and route["http"] not in want:
        detail["intentPenalty"] = True
        total *= 0.6
    return round(min(total, 0.99), 4), detail


def derive_expect(result_text, baseline_code=200):
    """从「预期结果」列抽机械断言：点路径=值、裸 code/status/msg、HTTP 状态码。

    注意：`status` 在 run_plan 里代表 HTTP 状态码，业务响应里的 status 字段统一写成
    `resp.status`（run_plan 会剥掉 `resp.` 前缀去响应体里取），避免两种语义撞车。
    """
    expect, src = {}, []
    txt = result_text or ""

    def cast(v):
        return int(v) if re.fullmatch(r"-?\d+", v) else v

    for m in re.finditer(r"([A-Za-z_]\w*(?:\.\w+)+)\s*[=＝:：]\s*([\w\u4e00-\u9fff.\-]+)", txt):
        expect[m.group(1)] = cast(m.group(2))
        src.append("结果列 %s=%s" % (m.group(1), m.group(2)))
    for m in re.finditer(r"(?<![\w.])(code|status|msg|message|success)\s*[=＝:：]\s*([\w\u4e00-\u9fff.\-]+)", txt):
        key, val = m.group(1), m.group(2)
        if key == "status":
            key = "resp.status"
        if key in ("code", "resp.status") or key not in expect:
            expect[key] = cast(val)
            src.append("结果列 %s=%s" % (key, val))
    st = re.search(r"(?:HTTP|状态码)\s*[:：=]?\s*([1-5]\d{2})", txt, re.I)
    if st:
        expect["status"] = int(st.group(1))
        src.append("结果列 HTTP %s" % st.group(1))
    else:
        expect.setdefault("status", 200)
        src.append("基线 status=200")
    if baseline_code is not None:
        expect.setdefault("code", baseline_code)
        src.append("基线 code=%s" % baseline_code)
    return expect, src


def build_url(base, path):
    base = (base or "").rstrip("/")
    return (base + path) if base else path


def make_requests(cells, route, base, baseline_code, types=None):
    expect, esrc = derive_expect(cells[7], baseline_code)
    types = types or {}
    params = route.get("params") or []
    body, query, hints = {}, {}, []
    for p in params:
        if p["in"] == "body":
            fields = types.get(p.get("type") or "", [])
            if fields:
                for f in fields:
                    body[f["name"]] = None
                hints.append("请求体字段取自 %s：%s" % (
                    p["type"], "、".join("%s(%s)" % (f["name"], f["type"]) for f in fields[:12])))
            else:
                body[p["name"]] = None
                hints.append("请求体类型 %s 的字段未扫到，按 Data 列补" % (p.get("type") or "?"))
        elif p["in"] == "query":
            query[p["name"]] = None
        elif p["in"] == "path":
            hints.append("路径参数 %s 待填" % p["name"])
    url = build_url(base, route["path"])
    if query:
        qs = "&".join("%s=" % k for k in query)
        url = url + ("&" if "?" in url else "?") + qs
    req = {
        "name": (route.get("desc") or route["handler"])[:40],
        "method": route["http"],
        "url": url,
        "expect": expect,
        "assertSource": esrc,
        "route": {"path": route["path"], "handler": route["handler"], "class": route["class"]},
    }
    if body:
        req["body"] = body
    if hints:
        req["bodyHint"] = "；".join(hints)
    return req


def main(argv):
    ap = argparse.ArgumentParser(description="用例 → 接口自动映射")
    ap.add_argument("--repo", help="后端仓库根目录（扫 *.java 建索引）")
    ap.add_argument("--include", action="append", default=[],
                    help="额外扫描的 glob，如 **/controller/**/*.java")
    ap.add_argument("--index", help="已有 api_index.json（跳过扫描）")
    ap.add_argument("--out-index", default="api_index.json", help="索引输出路径")
    ap.add_argument("--cases", help="read_cases.py 输出的 cases JSON")
    ap.add_argument("--xlsx", help="直接给 xlsx（内部读取全部用例）")
    ap.add_argument("--sheets", help="配合 --xlsx：精确 sheet 过滤")
    ap.add_argument("--base-url", default="", help="网关前缀，如 https://api.example.internal/api")
    ap.add_argument("--out", default="plan.json", help="plan.json 输出路径")
    ap.add_argument("--concurrency", type=int, default=1)
    ap.add_argument("--expect-code", type=int, default=200, help="基线业务码断言；-1 表示不加")
    ap.add_argument("--min-score", type=float, default=0.35, help="低于该分数标记 review")
    ap.add_argument("--unmapped-score", type=float, default=0.2,
                    help="低于该分数视为未匹配到接口（按阻塞处理，不发出请求）")
    ap.add_argument("--top", type=int, default=3, help="报告里保留的备选数")
    ap.add_argument("--report", help="映射报告另存路径")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args(argv)

    types = {}
    if args.index:
        idx = json.load(open(args.index, encoding="utf-8"))
        routes = idx["routes"]
        types = idx.get("types") or {}
    elif args.repo:
        if not os.path.isdir(args.repo):
            print(json.dumps({"error": "仓库目录不存在: %s" % args.repo}, ensure_ascii=False))
            return 1
        patterns = tuple(args.include) or ("**/*.java",)
        routes = scan_repo(args.repo, patterns)
        types = scan_types(args.repo, patterns)
        if not routes:
            print(json.dumps({"error": "未扫到任何 @*Mapping 接口，确认仓库路径与语言",
                              "repo": args.repo}, ensure_ascii=False))
            return 1
        json.dump({"version": 1, "root": os.path.abspath(args.repo), "count": len(routes),
                   "routes": routes, "types": types}, open(args.out_index, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
    else:
        print(json.dumps({"error": "需要 --repo 或 --index"}, ensure_ascii=False))
        return 2

    if not args.cases and not args.xlsx:
        print(json.dumps({"indexed": len(routes), "index": args.out_index,
                          "hint": "未给 --cases/--xlsx，只建了索引"}, ensure_ascii=False, indent=1))
        return 0

    if args.cases:
        data = json.load(open(args.cases, encoding="utf-8"))
    else:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import read_cases as rc  # noqa: E402
        cmd = [args.xlsx]
        if args.sheets:
            cmd += ["--sheets", args.sheets]
        buf = __import__("io").StringIO()
        old = sys.stdout
        sys.stdout = buf
        try:
            rc.main(cmd)
        finally:
            sys.stdout = old
        data = json.loads(buf.getvalue())

    # --cases 既接受 read_cases 的 {"cases":[...]}，也接受裸数组（results/plan 手工整理时常见）
    cases = data if isinstance(data, list) else (data.get("cases") or [])
    baseline_code = None if args.expect_code is None or args.expect_code < 0 else args.expect_code
    plan = {"concurrency": args.concurrency, "baseUrl": args.base_url, "cases": []}
    mapping, low = [], []
    for c in cases:
        cells = c["cells"]
        scored = []
        for r in routes:
            s, d = score(cells, r)
            scored.append((s, d, r))
        scored.sort(key=lambda x: -x[0])
        best_s, best_d, best_r = scored[0] if scored else (0.0, {}, None)
        second = scored[1][0] if len(scored) > 1 else 0.0
        # 置信判定：过阈值 + 与次优拉开相对差距（绝对差在低分区间过于苛刻）
        margin = (best_s - second) / best_s if best_s > 0 else 0.0
        weak = best_s < args.unmapped_score
        confident = (best_s >= args.min_score and margin >= 0.08) or best_s >= 0.75
        case_type = (cells[8] or "").strip().upper()
        ui_noiface = weak or (case_type == "UI" and best_s < 0.75)
        entry = {
            "id": c.get("id"), "sheet": c.get("sheet"), "row": c.get("row"),
            "case": cells[1], "action": cells[6], "result": cells[7],
            "route": {"http": best_r["http"], "path": best_r["path"],
                      "handler": best_r["handler"], "class": best_r["class"],
                      "desc": best_r.get("desc", ""), "file": best_r["file"], "line": best_r["line"]},
            "score": best_s, "detail": best_d, "review": not confident,
            "second": second, "margin": round(margin, 3),
            "unmapped": bool(ui_noiface),
            "reason": ("未匹配到可信接口（最高分 %.2f），按「阻塞：无接口可映射」处理" % best_s)
                      if ui_noiface else "",
            "alternatives": [
                {"http": r["http"], "path": r["path"], "desc": r.get("desc", ""), "score": s}
                for s, d, r in scored[1:1 + args.top]
            ],
        }
        if not confident:
            low.append(entry)
        mapping.append(entry)
        plan["cases"].append({
            "id": c.get("id"), "sheet": c.get("sheet"), "row": c.get("row"),
            "requests": [] if ui_noiface or not best_r
            else [make_requests(cells, best_r, args.base_url, baseline_code, types)],
            "mappingScore": best_s,
            "unmapped": bool(ui_noiface),
        })

    json.dump(plan, open(args.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    report = {
        "indexedRoutes": len(routes),
        "cases": len(cases),
        "mapped": len([m for m in mapping if m["route"]["path"]]),
        "review": len(low),
        "plan": args.out,
        "mapping": mapping,
    }
    if args.report:
        json.dump(report, open(args.report, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if not args.quiet:
        print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
