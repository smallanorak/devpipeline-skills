#!/usr/bin/env node
// 单请求 HTTP 执行器（Node >= 18，无需依赖）。
// 用法:
//   node call_api.mjs <req.json> [--insecure] [--timeout-ms 30000] [--max-body N]
//                     [--extract a.b[0].c] [--follow N] [--allow-danger]
//   无文件参数时从 stdin 读 req.json。
// req.json: {"method":"POST","url":"...","headers":{...},"body":<对象或字符串>}
//   body 为对象时自动 JSON 序列化并补 content-type: application/json。
//   req.json 读入后立即删除（含 token 的请求头不残留），中断执行也不落盘。
// 输出: {"status","durationMs","headers","bodyText","truncated","extract","redirects","error"}
//   --max-body 0   不截断（列表/导出类用例用，配合 --extract 更省 token）
//   --extract      只输出 JSON 路径命中的值，断言字段在 4000 字节之后也不会丢
//   --follow N     跟随 3xx（默认 0 不跟随）；落到 /login、sso、cas 视为认证失效，标记
//   --allow-danger 放行 DELETE 与删数/停用类路径；未加该参数时直接拦截（blocked:true, exit 4）
// 默认不走系统代理（内网域名须直连）；--use-proxy 恢复环境变量代理（外网目标用，需 Node >= 24）。
// Node 24 的 http 模块启动时读 HTTP_PROXY 等环境变量并自动走代理，
// 运行时删 process.env 无效，须带 NODE_USE_ENV_PROXY=0 重启自身一次。
import { readFileSync, unlinkSync, appendFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { request as httpRequest } from "node:http";
import { request as httpsRequest } from "node:https";

const argv = process.argv.slice(2);
let specPath = null;
let insecure = false;
let useProxy = false;
let allowDanger = false;
let timeoutMs = 30000;
let maxBody = 4000;
let extractPath = null;
let followMax = 0;
let logPath = null;
let caseId = "";
let seq = 0;
const unknownArgs = [];
for (let i = 0; i < argv.length; i++) {
  const a = argv[i];
  if (a === "--insecure") insecure = true;
  else if (a === "--use-proxy") useProxy = true;
  else if (a === "--allow-danger") allowDanger = true;
  else if (a === "--timeout-ms") timeoutMs = parseInt(argv[++i] || "0", 10) || 30000;
  else if (a === "--max-body") maxBody = parseInt(argv[++i] || "0", 10);
  else if (a === "--extract") extractPath = argv[++i] || null;
  else if (a === "--follow") followMax = parseInt(argv[++i] || "0", 10) || 0;
  else if (a === "--log") logPath = argv[++i] || null;
  else if (a === "--case") caseId = argv[++i] || "";
  else if (a === "--seq") seq = parseInt(argv[++i] || "0", 10) || 0;
  else if (!a.startsWith("-")) specPath = a;
  else unknownArgs.push(a); // 拼错的开关不再静默忽略
}

// --use-proxy 依赖 Node 24+ 的 env proxy 支持，低版本静默走直连会让人误判环境不通
const nodeMajor = parseInt(process.versions.node.split(".")[0], 10);
if (useProxy && nodeMajor < 24) {
  console.log(
    JSON.stringify(
      {
        error: `--use-proxy 需要 Node >= 24，当前 ${process.versions.node}`,
        hint: "升级 Node，或改走不带代理的直连地址",
      },
      null,
      1
    )
  );
  process.exit(3);
}

if (
  !useProxy &&
  process.env.NODE_USE_ENV_PROXY !== "0" &&
  (process.env.HTTP_PROXY || process.env.HTTPS_PROXY || process.env.http_proxy || process.env.https_proxy)
) {
  const r = spawnSync(process.execPath, process.argv.slice(1), {
    env: { ...process.env, NODE_USE_ENV_PROXY: "0" },
    stdio: "inherit",
  });
  process.exit(r.status ?? 1);
}

let raw;
if (specPath) {
  raw = readFileSync(specPath, "utf8");
  // req.json 含 Authorization（token），读入后立即删除，执行中断也不残留
  try {
    unlinkSync(specPath);
  } catch {}
} else {
  raw = await new Promise((resolve) => {
    let d = "";
    process.stdin.setEncoding("utf8");
    process.stdin.on("data", (c) => (d += c));
    process.stdin.on("end", () => resolve(d));
  });
}
const spec = JSON.parse(raw);

function pick(obj, path) {
  if (obj == null) return undefined;
  const parts = String(path).replace(/\[(\d+)\]/g, ".$1").split(".").filter(Boolean);
  let cur = obj;
  for (const p of parts) {
    if (cur == null) return undefined;
    cur = cur[p];
  }
  return cur;
}

const DANGER_RE = /\/(delete|remove|disable|drop|reset|clear|purge)\b/i;
const method = (spec.method || "GET").toUpperCase();
const pathname = (() => {
  try {
    return new URL(spec.url).pathname;
  } catch {
    return spec.url || "";
  }
})();

// 写操作护栏：删数/停用类请求必须显式放行，避免"确认了才跑"只停留在文字约束
if (!allowDanger && (method === "DELETE" || DANGER_RE.test(pathname))) {
  console.log(
    JSON.stringify(
      {
        blocked: true,
        reason: `高风险请求被拦截：${method} ${pathname}`,
        hint: "确认该用例属于已确认的高风险清单后，重新执行并加 --allow-danger",
      },
      null,
      1
    )
  );
  process.exit(4);
}

function send(spec, url) {
  const mod = url.protocol === "https:" ? httpsRequest : httpRequest;
  const headers = Object.assign({}, spec.headers || {});
  headers["accept-encoding"] = headers["accept-encoding"] || "identity";
  let bodyBuf = null;
  if (spec.body !== undefined && spec.body !== null) {
    if (typeof spec.body === "string") {
      bodyBuf = Buffer.from(spec.body, "utf8");
      headers["content-type"] = headers["content-type"] || "text/plain";
    } else {
      bodyBuf = Buffer.from(JSON.stringify(spec.body), "utf8");
      headers["content-type"] = headers["content-type"] || "application/json";
    }
    headers["content-length"] = String(bodyBuf.length);
  }
  const started = Date.now();
  return new Promise((resolve) => {
    const req = mod(
      url,
      { method: (spec.method || "GET").toUpperCase(), headers, rejectUnauthorized: !insecure },
      (res) => {
        const chunks = [];
        let size = 0;
        res.on("data", (c) => {
          chunks.push(c);
          size += c.length;
        });
        res.on("end", () => {
          const body = Buffer.concat(chunks).toString("utf8");
          const keep = maxBody > 0 ? body.slice(0, maxBody) : body;
          resolve({
            status: res.statusCode,
            durationMs: Date.now() - started,
            headers: res.headers,
            bodyText: keep,
            truncated: size > Buffer.byteLength(keep, "utf8"),
            size,
            full: body,
            error: null,
          });
        });
      }
    );
    req.setTimeout(timeoutMs, () => req.destroy(new Error("timeout after " + timeoutMs + "ms")));
    req.on("error", (e) =>
      resolve({
        status: 0,
        durationMs: Date.now() - started,
        headers: {},
        bodyText: "",
        truncated: false,
        size: 0,
        error: String((e && e.message) || e),
      })
    );
    if (bodyBuf) req.write(bodyBuf);
    req.end();
  });
}

let url = new URL(spec.url);
let result = await send(spec, url);
const redirects = [];
let cur = spec;
for (let i = 0; i < followMax; i++) {
  if (![301, 302, 303, 307, 308].includes(result.status)) break;
  const loc = result.headers.location;
  if (!loc) break;
  const next = new URL(loc, url);
  redirects.push({ from: url.href, status: result.status, to: next.href });
  const nextMethod = result.status === 303 || (result.status <= 302 && (cur.method || "GET").toUpperCase() === "POST")
    ? "GET"
    : cur.method;
  cur = { ...cur, method: nextMethod, url: next.href, body: nextMethod === "GET" ? undefined : cur.body };
  url = next;
  result = await send(cur, url);
}

const out = {
  status: result.status,
  durationMs: result.durationMs,
  headers: result.headers,
  bodyText: result.bodyText,
  truncated: result.truncated,
  size: result.size,
  error: result.error,
};
if (redirects.length) out.redirects = redirects;
if (extractPath) {
  // 用完整 body 解析（不受 --max-body 截断影响），只把命中的值回给上层
  let parsed = null;
  try {
    parsed = JSON.parse(result.full ?? result.bodyText);
  } catch {
    out.extractError = "响应不是合法 JSON";
  }
  if (parsed !== null) {
    out.extract = pick(parsed, extractPath);
    if (out.extract === undefined) out.extractError = `路径不存在：${extractPath}`;
  }
}
if (redirects.length && /(login|sso|cas)/i.test(url.pathname)) {
  out.authRedirect = true;
  out.hint = "被重定向到登录页，按会话失效处理：重登后重放";
}

// 执行台账：只记 method/path/status/业务码/耗时/取值，绝不记 headers 与 body
if (logPath) {
  let bizCode = null;
  try {
    const j = JSON.parse(result.full ?? result.bodyText);
    if (j && typeof j === "object" && "code" in j) bizCode = j.code;
  } catch {}
  const entry = {
    ts: new Date().toISOString(),
    case: caseId || undefined,
    seq: seq || undefined,
    method,
    path: url.pathname + (url.search || ""),
    status: result.status,
    code: bizCode,
    durationMs: result.durationMs,
    truncated: result.truncated,
    ...(out.extract !== undefined ? { extract: out.extract } : {}),
    ...(out.authRedirect ? { authRedirect: true } : {}),
    ...(result.error ? { error: result.error } : {}),
  };
  try {
    appendFileSync(logPath, JSON.stringify(entry) + "\n", "utf8");
  } catch (e) {
    out.logError = String(e && e.message ? e.message : e);
  }
}

if (unknownArgs.length) out.unknownArgs = unknownArgs;

console.log(JSON.stringify(out, null, 1));