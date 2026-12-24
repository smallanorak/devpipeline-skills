---
name: api-case-runner
description: 接口用例批量执行。当需要把测试用例按后端真实接口跑一遍、并按用例预期逐条断言时使用：扫后端仓库的 Spring 注解自动建立路由索引，再按用例文本自动匹配出该调哪个接口（不让用户人工指定 URL），自动带出查询参数与请求体骨架、从预期结果列起草断言，批量并发执行并输出结构化的 results.jsonl。支持自动登录取 token 与占位注入、写操作默认拦截、请求台账与响应字段抽取。不适用于用例编写与用例台账回写（走 case-ledger-sync）、接口契约设计（走 api-contract）、单测与性能压测。
license: MIT
compatibility: Claude Code / Claude.ai / 通用 Agent Skills（SKILL.md）规范；api_index 与自动登录需 Python ≥ 3.9（纯标准库），执行器需 Node ≥ 18
metadata:
  stage: testing
  version: 0.5.0
---

# 接口用例批量执行（api-case-runner）

## 何时触发

- "按这批用例调接口验一遍"、"在 dev/UAT 回归"、"这几条用例跑一下"。
- 用户手里有用例（Excel 或 JSON），也有一个 Spring 后端仓库，希望自动找出每条用例对应的接口。

核心承诺：**不给 URL 也能跑**。接口路径从注解里扫出来，从用例文本里匹配出来，人是裁判不是录入员。

## 输入

| 输入 | 从哪来 | 缺了怎么办 |
| --- | --- | --- |
| 用例 | Excel 台账（先经 `case-ledger-sync` 的 `read_cases.py` 读成 cases JSON）或现成 JSON | 问用户要文件 |
| 后端仓库 | 用户给定路径 | 问用户要；没有仓库就只能用用例里显式写出的 URL |
| 网关前缀 | 环境配置 `baseUrl` | 问用户要，不猜 |
| 认证 | 自动登录（默认）或用户给的 Bearer token | 见 [references/auth.md](references/auth.md) |

一次性问齐，问完就自动跑，不在执行中途反复打断。

## 流程

### 1. 建路由索引（换分支后重扫，其余复用）

```bash
python scripts/api_index.py --repo /path/to/backend --out-index api_index.json
```

扫 `@RestController` / `@*Mapping`（类级与方法级路径拼接）、`@ApiOperation` 与 Javadoc 的中文描述、`@RequestParam`、`@RequestBody` 指向的 DTO 字段。

### 2. 用例 → 执行计划

```bash
python scripts/api_index.py --index api_index.json --xlsx 用例.xlsx \
    --sheets "研发自测用例,系统用例" --base-url https://api.example.internal/api \
    --out plan.json --report mapping.json
```

产物两份：

- `plan.json`：可直接执行，含 method/url/body/断言；
- `mapping.json`：每条用例的 `score`、`detail`（各维度得分与命中词）、`alternatives`、`review`、`unmapped`。

**匹配质量自己判，不回问用户**：`review:true` 读 `alternatives` 与 `detail` 自行裁定，仍定不下来才判该条「阻塞：无接口可映射」。`unmapped:true` 的用例脚本不会发请求，不要硬凑一个接口。权重表与判读口径见 [references/mapping.md](references/mapping.md)。

### 3. 认证：token 运行时注入

```bash
python scripts/auto_login.py --env dev --token-file .auth.json
node scripts/run_plan.mjs plan.json --results results.jsonl --log run.jsonl --auth-from .auth.json
```

`plan.json` 里只留 `Bearer <token>` 占位，真实 token 由 `--auth-from` 读入内存替换，**不落进 plan 文件**。账号与口令的解析顺序、库查询、401 重放见 [references/auth.md](references/auth.md)。

### 4. 执行

```bash
node scripts/run_plan.mjs plan.json --results results.jsonl --log run.jsonl --auth-from .auth.json --concurrency 3
```

- 批量优先用 `run_plan.mjs`：并发、逐条断言、只把 `failed` 带回，几十条用例不至于把上下文塞满。
- **含写操作的批次用 `--concurrency 1`**：并发改同一单据会互相干扰。
- 需要看响应细节或临场调整时退回单发：写 `req.json` → `node scripts/call_api.mjs req.json`（脚本读后即删，token 不残留）。
- 断言字段在后端响应里的，用 `--extract data.status` 抽值：默认输出有 4000 字节上限，**不要拿被截断的输出下判定**；要全量再 `--max-body 0`。
- 删数/停用类请求默认被拦截（exit 4 / `blocked:true`）。只有当该用例已在"高风险写操作清单"里被用户确认，才 `--allow-danger`。
- `--log` 逐请求追加台账（method/path/status/业务 code/耗时，**不含 headers 与 body**），续跑与复盘靠它对齐。

### 5. 交接

执行产物是 `results.jsonl`（`{"sheet","row","id","status","text"}`），交给 `case-ledger-sync` 回写台账。**本 Skill 不写 Excel**，也不改台账样式。

## 判定口径

- **不通过**：请求到达且返回了，但断言不满足（附实际 vs 预期）。500 或业务 `code!=200` 属功能失败时也判不通过。
- **阻塞**：请求没跑成——网关无响应、服务未部署、404、前置数据缺失、纯 UI 步骤无接口可映射。`text` 写明原因。
- **HTTP 200 ≠ 通过**：判定看业务字段（`data.status`、`code`），以用例 Result 列的断言为准。
- **认证失败不逐条标红**：401 或登录失效族先重登一次并重放；仍失败则中止整批、不回写任何结果，输出「认证失效，已中止」。

## 禁止

- 让用户人工指定「这条用例调哪个接口」——这正是本 Skill 要消除的动作。
- 拿被截断的响应体做断言。
- 未经确认就 `--allow-danger`，或对写操作批次用并发。
- 把 `unmapped` 的用例硬塞一个接口，跑出"通过"。
- token、口令写进任何落盘文件（`plan.json`、`results.jsonl`、日志都不能有）。

## 验证

```bash
python tests/selftest.py        # 需与 case-ledger-sync 同仓（读用例用它）
```

自测自带桩服务与 Java 仿真仓库，离线可跑，覆盖：接口索引（类级+方法级拼接、Javadoc 描述、DTO 字段）、中文用例自动匹配、显式 URL 满分、纯 UI 用例拒发、请求体与查询参数自动生成、断言起草、`--auth-from` 占位替换、`--max-body`/`--extract` 截断规避、危险请求拦截、代理护栏、`--log` 台账。

全绿才算可用。任何一条 FAIL 都意味着"自动匹配"或"断言"不可信，不要拿它出结论。
