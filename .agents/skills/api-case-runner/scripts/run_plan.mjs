#!/usr/bin/env node
// 批量执行器：一份计划一次跑完，做机械断言，只把未命中项留给上层判读。
// 用法:
//   node run_plan.mjs <plan.json> [--concurrency 3] [--results out.jsonl] [--log run.jsonl]
//                     [--max-body 0] [--timeout-ms 30000] [--allow-danger] [--insecure]
// plan.json:
//   {"concurrency":3,
//    "cases":[
//      {"id":"TC-001","sheet":"研发自测用例","row":2,
//       "requests":[
//         {"name":"列表","method":"GET","url":"https://.../api/calculation/invoice/list",
//          "headers":{"Authorization":"Bearer ...","clientid":"..."},
//          "body":null,"extract":"data.status",
//          "expect":{"status":200,"code":200,"data.status":"OK"}}]}]}
//   expect 取值规则: "status" 比 HTTP 状态；其余按点路径取 JSON 字段。
//     期望值为数组 => 实际值需命中其一；字符串 /正则/ => 正则匹配；否则严格等值。
// 输出: stdout 打印汇总 JSON；--results 写每请求一行(含 assertFailed)；--log 写台账(不含 headers/body)。
import { readFileSync, appendFileSync, writeFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { request as httpRequest } from "node:http";
import { request as httpsRequest } from "node:https";

const argv = process.argv.slice(2);
let planPath = null;
let concurrency = 3;
let resultsPath = null;
let logPath = null;
let maxBody = 0;
let timeoutMs = 30000;
let allowDanger = false;
let insecure = false;
let authFile = null;
for (let i = 0; i < argv.length; i++) {
  const a = argv[i];
  if (a === "--concurrency") concurrency = parseInt(argv[++i] || "3", 10) || 3;
  else if (a === "--results") resultsPath = argv[++i] || null;
  else if (a === "--log") logPath = argv[++i] || null;
  else if (a === "--auth-from") authFile = argv[++i] || null;
  else if (a === "--max-body") maxBody = parseInt(argv[++i] || "0", 10);
  else if (a === "--timeout-ms") timeoutMs = parseInt(argv[++i] || "30000", 10) || 30000;
  else if (a === "--allow-danger") allowDanger = true;
  else if (a === "--insecure") insecure = true;
  else if (!a.startsWith("-")) planPath = a;
}

// 凭据只在运行时注入：plan.json 里永远只有 <token> 占位，token 不落盘
let auth = null;
if (authFile) {
  const raw = JSON.parse(readFileSync(authFile, "utf8"));
  auth = { token: raw.token || raw.access_token, clientId: raw.clientId || raw.client_id };
  if (!auth.token) {
    console.log(JSON.stringify({ error: "--auth-from 文件里没有 token", file: authFile }));
    process.exit(2);
  }
}
if (!planPath) {
  console.log(JSON.stringify({ error: "缺少 plan.json 路径" }));
  process.exit(2);
}

if (
  process.env.NODE_USE_ENV_PROXY !== "0" &&
  (process.env.HTTP_PROXY || process.env.HTTPS_PROXY || process.env.http_proxy || process.env.https_proxy)
) {
  const r = spawnSync(process.execPath, process.argv.slice(1), {
    env: { ...process.env, NODE_USE_ENV_PROXY: "0" },
    stdio: "inherit",
  });
  process.exit(r.status ?? 1);
}

const plan = JSON.parse(readFileSync(planPath, "utf8"));
const cases = plan.cases || [{ id: "adhoc", requests: plan.requests || [] }];
if (plan.concurrency) concurrency = plan.concurrency;

const DANGER_RE = /\/(delete|remove|disable|drop|reset|clear|purge)\b/i;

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

function eq(actual, expected) {
  // 数组对数组：期望每个值都能在实际数组里找到（包含关系）
  if (Array.isArray(expected) && Array.isArray(actual)) return expected.every((e) => actual.some((a) => eq(a, e)));
  // 期望数组、实际单值：命中其一即可
  if (Array.isArray(expected)) return expected.some((e) => eq(actual, e));
  // 实际是数组、期望单值：同样按命中其一处理（枚举/状态集合场景）
  if (Array.isArray(actual)) return actual.some((a) => eq(a, expected));
  if (typeof expected === "string" && expected.length > 1 && expected.startsWith("/") && expected.endsWith("/")) {
    return new RegExp(expected.slice(1, -1)).test(String(actual));
  }
  if (actual === expected) return true;
  if (actual == null) return false;
  return String(actual) === String(expected);
}

function send(req, url) {
  const mod = url.protocol === "https:" ? httpsRequest : httpRequest;
  const headers = Object.assign({}, req.headers || {});
  // 占位符替换：plan.json 里写 <token>，运行时用 --auth-from 注入真实凭据
  if (auth) {
    const hv = headers["Authorization"] || headers["authorization"];
    if (!hv || /<token>/i.test(hv)) headers["Authorization"] = `Bearer ${auth.token}`;
    if (!headers["clientid"] && auth.clientId) headers["clientid"] = auth.clientId;
  }
  headers["accept-encoding"] = headers["accept-encoding"] || "identity";
  let bodyBuf = null;
  if (req.body !== undefined && req.body !== null) {
    bodyBuf = Buffer.from(typeof req.body === "string" ? req.body : JSON.stringify(req.body), "utf8");
    headers["content-type"] = headers["content-type"] || (typeof req.body === "string" ? "text/plain" : "application/json");
    headers["content-length"] = String(bodyBuf.length);
  }
  const started = Date.now();
  return new Promise((resolve) => {
    const r = mod(url, { method: (req.method || "GET").toUpperCase(), headers, rejectUnauthorized: !insecure }, (res) => {
      const chunks = [];
      res.on("data", (c) => chunks.push(c));
      res.on("end", () => {
        const body = Buffer.concat(chunks).toString("utf8");
        resolve({
          status: res.statusCode,
          durationMs: Date.now() - started,
          body,
          truncated: maxBody > 0 && Buffer.byteLength(body, "utf8") > maxBody,
          error: null,
        });
      });
    });
    r.setTimeout(timeoutMs, () => r.destroy(new Error("timeout after " + timeoutMs + "ms")));
    r.on("error", (e) =>
      resolve({ status: 0, durationMs: Date.now() - started, body: "", truncated: false, error: String(e.message || e) })
    );
    if (bodyBuf) r.write(bodyBuf);
    r.end();
  });
}

async function runOne(caseDef, req, seq) {
  const started = Date.now();
  const pathname = (() => {
    try {
      return new URL(req.url).pathname;
    } catch {
      return req.url;
    }
  })();
  const base = {
    case: caseDef.id,
    sheet: caseDef.sheet,
    row: caseDef.row,
    seq,
    name: req.name,
    method: (req.method || "GET").toUpperCase(),
    path: pathname,
  };
  if (!allowDanger && (base.method === "DELETE" || DANGER_RE.test(pathname))) {
    return { ...base, blocked: true, pass: false, durationMs: 0, failed: [{ reason: "高风险请求未放行(--allow-danger)" }] };
  }
  const res = await send(req, new URL(req.url));
  let parsed = null;
  try {
    parsed = JSON.parse(res.body);
  } catch {}
  const failed = [];
  if (res.error) failed.push({ reason: res.error });
  for (const [k, want] of Object.entries(req.expect || {})) {
    // `resp.` 前缀表示「响应体里的同名字段」，用来和 HTTP 状态码 status 区分开
    const actual = k === "status" ? res.status : pick(parsed, k.startsWith("resp.") ? k.slice(5) : k);
    if (!eq(actual, want)) failed.push({ field: k, expect: want, actual });
  }
  const out = {
    ...base,
    status: res.status,
    code: parsed && typeof parsed === "object" && "code" in parsed ? parsed.code : null,
    durationMs: res.durationMs,
    pass: failed.length === 0 && !res.error,
    failed,
  };
  if (req.extract) out.extract = pick(parsed, req.extract);
  return out;
}

async function runCase(caseDef) {
  const out = [];
  const reqs = caseDef.requests || [];
  for (let i = 0; i < reqs.length; i++) {
    out.push(await runOne(caseDef, reqs[i], i + 1));
  }
  return out;
}

const startedAt = Date.now();
const queue = [...cases];
const all = [];
async function worker() {
  while (queue.length) {
    const c = queue.shift();
    const rows = await runCase(c);
    all.push(...rows);
  }
}
await Promise.all(Array.from({ length: Math.max(1, Math.min(concurrency, cases.length)) }, worker));

if (resultsPath) {
  writeFileSync(resultsPath, all.map((r) => JSON.stringify(r)).join("\n") + "\n", "utf8");
}
if (logPath) {
  const lines = all
    .map((r) =>
      JSON.stringify({
        ts: new Date().toISOString(),
        case: r.case,
        sheet: r.sheet,
        row: r.row,
        seq: r.seq,
        method: r.method,
        path: r.path,
        status: r.status,
        code: r.code,
        durationMs: r.durationMs,
        pass: r.pass,
        ...(r.blocked ? { blocked: true } : {}),
      })
    )
    .join("\n");
  appendFileSync(logPath, lines + "\n", "utf8");
}

const requests = all.length;
const passed = all.filter((r) => r.pass).length;
const blocked = all.filter((r) => r.blocked).length;
const caseIds = [...new Set(all.map((r) => r.case))];
const casePass = caseIds.filter((id) => all.filter((r) => r.case === id).every((r) => r.pass)).length;
console.log(
  JSON.stringify(
    {
      cases: caseIds.length,
      casePassed: casePass,
      caseFailed: caseIds.length - casePass,
      requests,
      requestsPassed: passed,
      requestsFailed: requests - passed,
      blocked,
      elapsedMs: Date.now() - startedAt,
      results: resultsPath,
      log: logPath,
      // 只把未命中的请求带回给上层判读，避免整份响应塞进上下文
      failed: all.filter((r) => !r.pass),
    },
    null,
    1
  )
);
