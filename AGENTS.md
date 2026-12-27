# AGENTS.md

> 本文件由 `scripts/build-agents-md.py` 从 `.agents/skills/` 自动生成，**不要手改**；改 Skill 后重新生成。
> 面向不识别 Skill 目录的客户端（Codex、Cursor、Gemini CLI、Copilot 等）。使用 Claude Code 请直接用 `.agents/skills/` 或插件安装。

这是一套中文全栈研发流水线规则：需求分析 → 代码编码 → 功能测试 → 运维部署 → 问题排查。
每个小节是一类任务开始前应当遵守的纪律。**只读与当前任务相关的小节**，不要一次套用全部。

## 目录

1. [interview-clarify](#interview-clarify) — 需求分析
2. [spec-write](#spec-write) — 需求分析
3. [task-breakdown](#task-breakdown) — 需求分析
4. [api-contract](#api-contract) — 代码编码
5. [code-review](#code-review) — 代码编码
6. [doc-first](#doc-first) — 代码编码
7. [incremental-build](#incremental-build) — 代码编码
8. [api-case-runner](#api-case-runner) — 功能测试
9. [case-ledger-sync](#case-ledger-sync) — 功能测试
10. [functional-verify](#functional-verify) — 功能测试
11. [security-check](#security-check) — 功能测试
12. [tdd](#tdd) — 功能测试
13. [test-case-excel](#test-case-excel) — 功能测试
14. [ci-cd](#ci-cd) — 运维部署
15. [container-deploy](#container-deploy) — 运维部署
16. [git-workflow](#git-workflow) — 运维部署
17. [observability](#observability) — 运维部署
18. [devops-troubleshoot](#devops-troubleshoot) — 问题排查
19. [error-recovery](#error-recovery) — 问题排查
20. [systematic-debug](#systematic-debug) — 问题排查

## 需求分析

### interview-clarify

## 何时触发

- 用户只给了一个名词（"做个仪表盘""加个导出"），没说为谁用、解决什么问题、成功长什么样。
- 用户明确说"帮我理清需求""你先问我""压力测试一下我的想法"。
- 你发现自己准备默默替用户填补模糊需求。

## 核心原则

1. **问一个问题，附一个猜测**：每个问题后面都带上你当前的最佳猜测，让用户只需纠正而不是从零组织语言。
2. **置信度显式化**：每轮给出当前把握百分比；低于 70% 时在同一行写明还缺什么。
3. **先挖动机，再谈方案**：用户描述的往往是他以为的解法，不是真实问题。先问"为什么要做、谁在用、现在哪里痛"。
4. **不要在澄清阶段写代码、写大段方案**。

## 访谈顺序（按需，不必全问）

1. **目标与动机**：这个功能解决谁的什么问题？不做会怎样？
2. **使用者与场景**：谁用、在什么场景下用、频率如何？
3. **成功标准**：做成之后，用什么可观察的现象判断"成了"？有没有量化指标？
4. **边界与约束**：必须支持什么、明确不做什么？性能/兼容/安全/时间约束？
5. **现状**：现在是怎么做的？有没有旧系统、旧数据要兼容？

## 输出格式

每轮对话结尾给出：

```
当前把握：约 70%
已确认：1. ... 2. ...
待确认：<还缺的关键点>
下一个问题：<问题>（我的猜测：<猜测>）
```

澄清充分后，交接给 `spec-write` 写规格，不要自己直接开写。

## 禁止

- 一次抛一串问题让用户疲于回答。
- 没问清就开始设计架构或写代码。
- 把用户随口说的方案当成不可更改的需求。

### spec-write

## 何时触发

- `interview-clarify` 已澄清需求，准备动工。
- 新功能、新模块、重要改动开工前。
- 用户要求"先出方案/PRD/技术规格"。

## 必含章节

1. **问题与范围**：解决什么问题、面向谁；明确写出"本次不做什么"（Out of Scope）。
2. **用户故事**：作为 <角色>，我希望 <动作>，以便 <价值>，每条附验收点。
3. **数据模型**：核心实体、字段、类型、约束、租户/多隔离边界（如适用）。
4. **用户流程**：主流程 + 至少一条异常流程，用步骤或时序描述。
5. **接口草案**：关键 API 路径、入参、出参、错误码；非功能型需求（响应时间、并发、数据量）。
6. **验收标准**：每条写成可判断通过/失败的语句，优先可测试。
7. **风险与开放问题**：未决项、依赖、兼容性风险。

## 验收标准写法

- 可观察、可测试，禁止"体验好""性能快"这类空话。
- 反例："列表加载要快" → 正例："1 万条数据下列表首屏 P95 ≤ 800ms"。
- 每条标注优先级（P0 必须 / P1 应当 / P2 可选）。

## 输出位置

- 默认在项目根目录写 `docs/specs/<feature-name>.md`。
- 规格经用户确认后，再交接 `task-breakdown` 拆任务。

## 禁止

- 跳过验收标准直接进编码。
- 把实现细节（用哪个框架、怎么写）塞进需求规格，那是设计文档的事。
- 写"以后可能要"的功能进本期范围。

### task-breakdown

## 何时触发

- `spec-write` 产出的规格已被确认。
- 准备进入编码，需要一份可执行的任务清单。

## 拆解原则

1. **小而可验证**：单个任务应在 10–30 分钟内可完成并能独立验证，超过就继续拆。
2. **先骨架后细节**：先打通端到端最薄切片（能跑通主流程），再补异常、边界、优化。
3. **每个任务写明**：任务描述、涉及文件/模块、完成判定（对应哪条验收标准）、依赖。
4. **顺序合理**：数据模型与接口先行，再业务逻辑，再异常与测试。

## 输出格式（写入 docs/tasks/<feature>.md）

```
## 任务清单
- [ ] T1 建表/实体与迁移脚本（对应验收 AC-1）
  范围：src/entity、db/migration
  完成判定：迁移可执行，字段与规格一致
- [ ] T2 提供 XX 查询接口（对应 AC-2）
  ...
```

## 完成判定要求

- 每个任务的"完成判定"必须能客观检查：测试通过、接口返回正确、页面可见，而不是"代码写完"。
- 拆完交接 `incremental-build` 逐个实现。

## 禁止

- 拆成"整个功能做完"这种大块任务。
- 任务之间隐藏循环依赖。
- 把测试任务甩到最后统一补。

## 代码编码

### api-contract

## 何时触发

- 设计对外或对内的 API、RPC、模块接口。
- 改已有接口的入参/出参。

## 契约要素

1. **路径与方法**：资源命名用名词复数，动作克制；版本号策略（URL 前缀或头）。
2. **入参**：字段名、类型、必填、默认值、校验规则；分页/排序/过滤参数统一。
3. **出参**：统一响应包裹（code / message / data），列表带 total。
4. **错误码**：分段规划（如 4xx 客户端、5xx 服务端、业务码独立段），错误信息面向使用者可读。
5. **兼容性**：新增字段向后兼容；删字段、改类型属于破坏性变更，必须走版本升级。
6. **权限与租户**：接口所需角色、租户隔离边界在契约里写明。

## 约定

- 输入一律校验（Bean Validation / 手动），不信任前端。
- 时间、金额、枚举用明确类型，不裸用魔法值。
- 异步操作返回任务标识，不阻塞等待。

## 输出

- 在 `docs/api/` 下维护接口说明，或用 OpenAPI/Swagger 描述。
- 契约变更同步通知所有调用方。

## 禁止

- 同一资源出现语义重复的接口。
- 直接改已上线字段类型而不升版本。
- 把内部实体原样暴露给前端。

### code-review

## 何时触发

- 一个功能/任务完成，准备提交 PR 或合并。
- 收到他人评审意见需要回应。

## 五维检查

1. **正确性**：逻辑是否符合验收标准？边界、空值、并发、异常路径有没有漏？
2. **可维护性**：命名清晰、抽象恰当、无重复、无死代码。
3. **范围**：有没有夹带规格外改动？
4. **安全**：鉴权/越权、SQL 注入、密钥硬编码、敏感数据外泄、输入校验。
5. **性能**：N+1、全表扫描、不必要的远程调用、大循环里查库。

## 分级

- **P0 阻断**：正确性错误、安全漏洞、破坏验收标准 → 必须改完再合并。
- **P1 建议**：可维护性/性能改进，本轮应改或建后续任务。
- **P2 可选**：风格、小优化，记录即可。

## 回应评审

- 逐条回应，技术上验证建议是否成立，不盲目照改。
- 不同意的意见说明理由，不做防御性争辩。
- 修复后重新跑验证。

## 禁止

- 只看"能不能跑"就放行。
- 评审只夸不挑问题。
- 把 P0 问题记成"以后再说"。

## 详细清单

逐项可勾选的 P0/P1/P2 评审清单与意见写法示例：[references/checklist.md](.agents/skills/code-review/references/checklist.md)。

### doc-first

## 何时触发

- 调用 Spring / Spring Boot / MyBatis / Seata / Nacos / Redis / K8s 等框架或中间件。
- 使用不熟悉的第三方 SDK、新 API、新版本特性。
- 报错信息指向某个框架用法存疑。

## 做法

1. **先定位官方来源**：官方文档、官方 API 参考、当前使用版本的 release note。
2. **核对三点**：方法/注解是否存在、参数与默认值、版本是否兼容（版本差异最容易踩坑）。
3. **记录依据**：在代码注释或规格里注明参考的文档版本，便于后人追溯。
4. **再写代码**：确认后实现，不凭印象写已废弃的 API。

## 典型坑（Java 后端）

- 注解/配置项在新版本改名或废弃。
- 事务、分布式事务（Seata）传播行为与隔离级别配置。
- 连接池、序列化、超时参数默认值。
- K8s manifest 字段随版本变更。

## 禁止

- 不查文档直接套用旧版本写法。
- 把搜索到的博客二手结论当权威，优先官方。
- 为了"能跑"堆一堆试错配置而不弄清原因。

### incremental-build

## 何时触发

- `task-breakdown` 已出任务清单，开始写代码。
- 实现新功能、改 bug、重构时都适用。

## 工作循环（每个任务重复）

1. **取一个任务**：只做清单里的下一条，不同时开多条。
2. **最小实现**：只写让该任务通过所需的最少代码，不做"顺手优化"。
3. **立即验证**：跑对应测试/编译/运行，确认这条任务达标。
4. **提交**：一个任务一次原子提交，提交信息用 conventional commit 动宾结构。
5. **再取下一条**。

## 边界纪律

- **只动被要求的代码**：不删看不懂的注释、不清理无关模块、不顺手重构隔壁系统。
- **不提前抽象**：出现第三次重复再考虑抽象，第一遍写直白代码。
- **不提前优化**：先正确，后测量，再优化。
- **遇到需求矛盾**：停下来指出冲突，给出取舍，不要自行二选一。

## 编码前核对

- 涉及框架/库用法时，先查官方文档确认 API，不靠记忆写（配合 `doc-first`）。
- 多租户/权限/事务边界在本切片内就要考虑，不要留到后面补。

## 完成判定

- 任务清单里的"完成判定"客观通过，才算这条做完。
- 整条切片验证证据（测试输出/运行结果）保留，交接 `tdd` 与 `code-review`。

## 禁止

- 一次改十几个文件、最后一起测。
- 在功能切片里夹带重构新需求。
- 写"看起来对"但没验证的代码。

## 功能测试

### api-case-runner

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
| 认证 | 自动登录（默认）或用户给的 Bearer token | 见 [references/auth.md](.agents/skills/api-case-runner/references/auth.md) |

一次性问齐，问完就自动跑，不在执行中途反复打断。

## 流程

### 1. 建路由索引（换分支后重扫，其余复用）

```bash
python .agents/skills/api-case-runner/scripts/api_index.py --repo /path/to/backend --out-index api_index.json
```

扫 `@RestController` / `@*Mapping`（类级与方法级路径拼接）、`@ApiOperation` 与 Javadoc 的中文描述、`@RequestParam`、`@RequestBody` 指向的 DTO 字段。

### 2. 用例 → 执行计划

```bash
python .agents/skills/api-case-runner/scripts/api_index.py --index api_index.json --xlsx 用例.xlsx \
    --sheets "研发自测用例,系统用例" --base-url https://api.example.internal/api \
    --out plan.json --report mapping.json
```

产物两份：

- `plan.json`：可直接执行，含 method/url/body/断言；
- `mapping.json`：每条用例的 `score`、`detail`（各维度得分与命中词）、`alternatives`、`review`、`unmapped`。

**匹配质量自己判，不回问用户**：`review:true` 读 `alternatives` 与 `detail` 自行裁定，仍定不下来才判该条「阻塞：无接口可映射」。`unmapped:true` 的用例脚本不会发请求，不要硬凑一个接口。权重表与判读口径见 [references/mapping.md](.agents/skills/api-case-runner/references/mapping.md)。

### 3. 认证：token 运行时注入

```bash
python .agents/skills/api-case-runner/scripts/auto_login.py --env dev --token-file .auth.json
node .agents/skills/api-case-runner/scripts/run_plan.mjs plan.json --results results.jsonl --log run.jsonl --auth-from .auth.json
```

`plan.json` 里只留 `Bearer <token>` 占位，真实 token 由 `--auth-from` 读入内存替换，**不落进 plan 文件**。账号与口令的解析顺序、库查询、401 重放见 [references/auth.md](.agents/skills/api-case-runner/references/auth.md)。

### 4. 执行

```bash
node .agents/skills/api-case-runner/scripts/run_plan.mjs plan.json --results results.jsonl --log run.jsonl --auth-from .auth.json --concurrency 3
```

- 批量优先用 `run_plan.mjs`：并发、逐条断言、只把 `failed` 带回，几十条用例不至于把上下文塞满。
- **含写操作的批次用 `--concurrency 1`**：并发改同一单据会互相干扰。
- 需要看响应细节或临场调整时退回单发：写 `req.json` → `node .agents/skills/api-case-runner/scripts/call_api.mjs req.json`（脚本读后即删，token 不残留）。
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
python .agents/skills/api-case-runner/tests/selftest.py        # 需与 case-ledger-sync 同仓（读用例用它）
```

自测自带桩服务与 Java 仿真仓库，离线可跑，覆盖：接口索引（类级+方法级拼接、Javadoc 描述、DTO 字段）、中文用例自动匹配、显式 URL 满分、纯 UI 用例拒发、请求体与查询参数自动生成、断言起草、`--auth-from` 占位替换、`--max-body`/`--extract` 截断规避、危险请求拦截、代理护栏、`--log` 台账。

全绿才算可用。任何一条 FAIL 都意味着"自动匹配"或"断言"不可信，不要拿它出结论。

### case-ledger-sync

## 何时触发

- 用户给了 Excel 用例台账，要"把这些用例读出来"、"跑之前先看看有哪些"。
- 已经有一批执行结果（`results.json`），要回填到台账并着色。
- 需要续跑：只取还没填执行结果的行。

只管**台账这一侧**：读用例、写结果。用例怎么执行不在这里——接口级执行走 `api-case-runner`，手工执行的人也可以直接把结果交给本 Skill 回写。

## 台账格式（14 列）

首列 `TestCaseIdentifier`、末列 `执行结果`，中间 12 列为
`TestCaseName / Module / Priority / Description / Data / Action / Result / Type / Remark / Requirement / Owner / Assignee`。

首列与末列是硬校验：不符即不是本模板的台账。中间列按列名对齐，不按位置猜。

## 流程

### 1. 读用例

```bash
python .agents/skills/case-ledger-sync/scripts/read_cases.py <用例.xlsx | 用例目录> --strict
python .agents/skills/case-ledger-sync/scripts/read_cases.py <用例.xlsx> --sheets "研发自测用例,系统用例"
python .agents/skills/case-ledger-sync/scripts/read_cases.py <用例.xlsx> --rows 2,4-6 --priority P0 --requirement PROJ-1234 --todo
```

输出 `{"files","count","warnings","infos","cases":[{"file","sheet","row","id","cells":[14列]}]}`。

**读完先看 `count` 和 `infos`，再决定要不要执行**：`infos` 里 `action:"skipped"` 是被判定为非用例页的 sheet（封面/说明/统计），`action:"skipped_rows"` 是被跳过的空编号行（合计/小计）。如果被跳过的是真用例页，说明表头被改过，回到 `--strict` 排查，不要用 `--allow-nonstandard` 硬跑。

`--sheet` 是子串匹配（`系统` 会同时命中「系统用例」「系统集成」），要精确指定用 `--sheets` 逗号分隔。

细节：见 [references/sheet-detection.md](.agents/skills/case-ledger-sync/references/sheet-detection.md)。

### 2. 判定口径（五态）

| 状态 | 含义 | 着色 |
| --- | --- | --- |
| 通过 | 全部断言满足 | 绿 `FFC6EFCE` |
| 部分通过 | 多条断言部分满足，须注明未满足项 | 黄 `FFFFEB9C` |
| 不通过 | 执行了但断言不满足，须写实际 vs 预期差异 | 红 `FFFFC7CE` |
| 阻塞 | 无法执行：环境不可达、接口不存在、前置数据缺失、纯 UI 步骤无接口 | 红 `FFFFC7CE` |
| 跳过 | 用户在质量确认环节裁定跳过，或按版本确认不适用 | 灰 `FFD9D9D9` |

`跳过` 不参与通过率。`阻塞` 与 `不通过` 必须分清：能跑但结果错是缺陷（不通过），跑不起来才是阻塞。

### 3. 回写

`results.json` 每条：`{"sheet","row","id","status","text"}`。

```bash
python .agents/skills/case-ledger-sync/scripts/write_results.py <用例.xlsx> results.json          # 已填的行自动跳过（续跑安全）
python .agents/skills/case-ledger-sync/scripts/write_results.py <用例.xlsx> results.json --force  # 覆盖重写
```

- **`id` 必填**：与 A 列编号不一致整批中止（exit 2），缺 `id` 同样整批拒绝——没有它就退化成"按行号盲写"，插一行全错位。
- 先落临时文件校验，全部通过才覆盖原文件；覆盖前自动备份 `.bak`，校验失败从备份还原，**原文件不会因回写失败丢失**。
- 文件被 Excel 占用时自动另存 `<原名>-修正版.xlsx`，必须把实际路径告诉用户。
- 回写后核对输出的 `coverage`：每个用例页 `rows/filled/empty` 应与本次判定数一致，`empty>0` 说明有漏写，查清再交付。

细节：见 [references/writeback.md](.agents/skills/case-ledger-sync/references/writeback.md)。

## 禁止

- 不带 `id` 就回写（会让行号漂移校验失效）。
- 看到 `count` 偏小就直接认定"用例就这么多"，不核对 `infos` 里跳过的是什么。
- 回写失败后手工改 Excel 补结论——应从备份还原后重跑脚本。
- 把 `跳过` 计入通过率。
- 用 `--allow-nonstandard` 跑正常业务（它只用于排障）。

## 验证

```bash
python .agents/skills/case-ledger-sync/tests/selftest.py                      # 本 Skill 自带夹具，离线可跑
python .agents/skills/case-ledger-sync/tests/selftest.py --keep               # 保留夹具目录，便于手工查看
```

自测覆盖：14 列解析、四种过滤、多 sheet 用例页判定与空编号行跳过、`--strict` 拦截、五态着色、`--force` 不膨胀、编号漂移中止、写入失败原文件存活（故障注入）、sharedStrings 去重、富特性保真（`mc:Ignorable`/`x14ac`/合并单元格/数据验证/条件格式/冻结窗格/列宽/页面设置/共享公式/外部 part/`dxfs`）。

全绿才算可用；任一项 FAIL 都说明回写会破坏用户的台账文件，不要交付。

### functional-verify

## 何时触发

- 功能开发完成，准备提测/交付/上线。
- 收到"测一下这个功能"的要求。

## 验证步骤

1. **取验收清单**：从 `docs/specs/<feature>.md` 拿 P0/P1 验收标准。
2. **逐条验证**：
   - 主流程：正常输入走通。
   - 异常流程：非法输入、缺数据、权限不足、重复提交。
   - 边界：空值、最大值、分页边界、并发/重复操作。
3. **留证据**：测试输出、接口请求响应、关键页面截图。
4. **对照勾选**：每条标注 通过 / 失败 / 不适用，失败项回到 `systematic-debug`。

## 接口/前端验证

- 后端：用接口测试工具或自动化用例覆盖正常与异常返回码。
- 前端：真实浏览器走一遍用户路径，检查交互与状态，不只看编译通过。
- 数据：验证落库结果、多租户隔离、事务回滚是否正确。

## 完成门槛

- 所有 P0 验收标准必须通过；P1 有缺口要明确说明并建后续任务。
- 拿不出运行证据的验收项，视为未通过。

## 禁止

- 只测 happy path。
- 把"代码 review 过了"当功能验证。
- 跳过异常和边界用例。

### security-check

## 何时触发

- 功能合并前、上线前的最后一道检查。
- 涉及登录、权限、支付、数据导出、对外接口时必做。

## 检查清单

1. **鉴权与越权**：每个接口是否校验登录与角色？能否横向越权访问他人/其他租户数据？
2. **输入校验**：所有外部输入都校验类型、长度、格式；不信任前端传的身份标识。
3. **注入风险**：SQL 是否用参数绑定（防 SQL 注入）；模板/命令拼接是否安全；XSS 输出转义。
4. **密钥与配置**：密钥、密码、Token 不硬编码、不进 Git；走 secret manager / 环境变量。
5. **敏感数据**：日志不打印身份证、手机号、密码；响应不回传敏感字段；传输加密。
6. **依赖漏洞**：跑依赖扫描（如 dependency-check / npm audit / pip-audit），高危依赖升级。
7. **错误处理**：异常不泄露堆栈、SQL、内网信息给前端。

## 处理

- 高危（越权、注入、密钥泄露）= P0，必须修复再放行。
- 中低危记录并排期，不阻塞本次但要建任务。

## 禁止

- 把安全检查留到"上线后再说"。
- 用前端隐藏按钮代替后端鉴权。
- 为了调试把密钥写进配置文件提交。

## 详细清单

OWASP Top 10 对应到 Spring / K8s 的逐项检查动作与验证方法：[references/owasp-spring.md](.agents/skills/security-check/references/owasp-spring.md)。

### tdd

## 何时触发

- 实现新功能、修复 bug、给遗留代码补保护。
- 配合 `incremental-build`，每个切片都走 TDD 循环。

## RED-GREEN-REFACTOR

1. **RED（红）**：先写一个描述期望行为的测试，运行确认它失败，且失败原因正确（不是编译错误）。
2. **GREEN（绿）**：写最少的实现代码让测试通过，不做多余设计。
3. **REFACTOR（重构）**：测试保持通过的前提下，清理重复、改善结构。

## 测试分层建议

- **单元测试**：业务逻辑、工具类、边界条件， mock 外部依赖。
- **集成测试**：数据库、事务、与中间件交互，用测试容器或 H2。
- **端到端/接口测试**：关键主流程的 HTTP 接口用例。

## 要求

- 每个 bug 先写一个复现它的失败测试，再修。
- 测试覆盖正常路径 + 至少一条异常/边界路径。
- 测试本身也要可读、独立，不互相依赖执行顺序。

## 禁止

- 先写实现再补测试。
- 为了让测试通过去改断言或删测试。
- 写只测"方法被调用"而不测行为的空测试。

### test-case-excel

**格式与方法的唯一权威是 `references/testcase-excel-standard.md`**，本文件只规定触发前提与工作流；写法看 `examples/cases.json`；生成与校验交给 `.agents/skills/test-case-excel/scripts/`。

## 触发前提

1. 需求已确认无误（用户说「生成对应的自测用例」即视为启动指令）
2. 产品 PRD 已梳理完成（有文档用文档；无文档时以对话上下文中的确认口径为准）
3. 技术方案如有（无技术方案时以 PRD + 用户裁定为准，实现级细节留占位「按实际提供」）

## 工作流（六步，逐步执行，不得跳步）

### 第一步 收集输入

需要：需求号（任务/需求编号）、需求名、Fix_version、所属模块（Component）、Assignee（未指定留空）、PRD/技术方案文档路径、**本次需求涉及的上下游模块**（用于界定跨模块链路范围）。
**缺失项先追问一次；需求号/版本用户明确不提供时留空生成，不得编造**；其余信息以用户告知为准，禁止沿用示例模板中的值。
输出形态：**默认单 sheet**。仅当用户明确要求与历史交付文件同构（冒烟/SIT 多 sheet）时，才手动指定 `meta.sheets`（每项含 `sheet_name` / `label` / `cases`，可选 `repo_path` / `assignee`），不要改脚本、不要默认出多 sheet。

### 第二步 口径与验收点确认

1. 通读确认的产物（确认的 PRD / 对话上下文口径 / 技术设计方案，取其一或组合），提炼关键业务口径：取值域与边界、国家/公司差异、显隐条件、导出范围、历史数据处理、金额与精度算法。
2. **把验收点拆成清单**（一句话可验收描述 + 分类 + 编号，编号 `AC-01` 起递增；`AC` 只是这个编号的前缀，正式叫法是**验收点**，即 Acceptance Criteria、需求验收标准），这是后续自证覆盖的基准；列给用户确认后再动笔。
3. 注意后续纠偏覆盖早期口径，以**需求最终确认版本**为准，禁止照抄过期自测稿。
4. 列本次申明**不测**的维度及判定依据（按 `references` 第四节的触发条件逐条对照），防过度测试与漏测同时摆到台面上。

### 第三步 覆盖设计（先设计，再写用例）

1. 按 `references` 第四节的分类逐类判断是否触发，触发则按对应设计方法取数：
   - 主流程用场景法（1 条端到端主干）
   - 业务规则用**化简后的判定表**（禁止笛卡尔积全组合，每条化简规则 1 条用例，Summary 标 R1/R2）
   - 输入校验用等价类（只补无效类，不逐字段堆条数）
   - 边界值按字段类型系统取点（min-1/min/max/max+1、长度、日期、分页、精度舍入）
   - 状态迁移覆盖每条合法边 + 关键非法迁移；权限覆盖角色差异 + 水平/垂直越权
   - 能自证全靠覆盖矩阵：每个验收点至少 1 条用例
2. **条数不设比例**（不要用 4:3:3 之类的凑数规则）；由等价类数量 + 化简规则数 + 迁移边数 + 明确风险点相加决定。
3. 主流程/规则类必须完整，其余维度不得稀释主流程编排。
4. 回归只覆盖本次改动实际触碰的存量链路；影响面不确定时先取证或问用户，不默认扩大范围。
5. 跨模块链路（政策→合同→兑现→开票→抛账→报表）**只测本次需求涉及的那条上下游链**：按第一步确认的模块范围，向上下游各扩一层即止；不涉及的模块不测，不做全系统链路回归。

### 第四步 写用例内容

1. 单 sheet 内按"主流程 → 规则 → 校验/边界 → 状态 → 权限 → 集成/异常 → 一致性 → 非功能 → 隔离/回归"排序，TestCaseIdentifier 从 1 连续。
2. **原子性硬规则**：一条只验证一个点；多字段无效值、多非法状态、多故障注入、多角色差异必须拆条（主流程端到端用例除外）。
3. Description/Action/Result 逐行 `1. ` 编号（点后带空格）。
4. **Data 写数据条件，不写造数**：对象类型 + 状态 + 关键取值/数量级 + 关系（「一张 CN 待开票兑现单，2 行明细，第 2 行金额 0」）；不写具体单号/cash_id/账号名/文件名/环境路径/造数步骤，账号写角色不写实体，故障构造方式留给执行阶段（详见规范 4.7「用例边界」）。
5. **用例只包含四样东西**：业务前置状态、数据条件、可复现操作、可观测预期。环境准备（开日志、部署桩、造数）一律不进用例。
6. Result 每条可观测可断言，禁止"正常/符合预期/无异常"；Action 不写"验证 XX 正确"。
7. Priority 按 `references` 第五节判定表取值，涉及金额/账务/权限/隔离国家至少 `高`。
8. 跨用例引用只写「同第N条」，不得自指；中间插入后同步修正编号。
9. 格式有疑问对照 `examples/cases.json`。
### 第五步 生成与校验

1. 用例写入 `cases.json`（结构见 `examples/cases.json`；多 sheet 见 `examples/cases-multi-sheet.json`）：
   - 单 sheet（默认）：`meta` 填 requirement / requirement_name / fix_version / component / sheet_name / label / repo_path / assignee / ac_list / include_matrix，`cases[]` 每项含 summary/priority/description/action/data/result/ac。
   - 多 sheet（手动指定）：`meta.sheets = [{sheet_name, label, repo_path?, assignee?, cases:[...]}]`，顶层 `cases` 不参与，各 sheet 独立从 1 编号，不生成覆盖矩阵。
   - `meta.output` 留空即落本机桌面 `<需求号><需求名>-标准测试用例.xlsx`（文件名非法字符自动换 `-`、限长 70 字，改名会打印 NOTE），勿写死他人桌面路径。
2. 执行（**在技能根目录下**，或任意目录用绝对路径）：
   `python .agents/skills/test-case-excel/scripts/gen_testcase_xlsx.py cases.json`
   跨目录：`python "<技能目录>/.agents/skills/test-case-excel/scripts/gen_testcase_xlsx.py" "<cases.json 绝对路径>"`
3. 脚本内置两段校验：写盘前（spec 结构/ meta /字段/取值/编号/自指/单元格长度/非法字符/验收点覆盖）不过则不落盘；写盘后（zip/XML/sheet/表头/行数/取值域/执行结果留空/矩阵完整）不过则丢弃临时文件、不覆盖目标。
   - 只 WARN 不阻断的两项：**环境泄漏**（Data/Description 出现 DEV、UAT、测试环境、桩、stub、mock、日志开关、部署、服务器 等词，提醒改写为数据条件，确认需要可保留）、**开启矩阵但 `ac_list` 为空**（跳过矩阵）。
4. **校验全部通过才算交付**；失败按报错改 `cases.json` 重跑，不得跳过、不得手改 xlsx。
5. 需要复查既有文件：`python .agents/skills/test-case-excel/scripts/verify_testcase_xlsx.py <xlsx> [cases.json]`；改动脚本后跑 `python .agents/skills/test-case-excel/scripts/smoke_test.py` 回归。

### 第六步 交付汇报

固定格式：文件路径、用例条数 + 分类分布、验收点覆盖（验收点总数 / 已覆盖数）、Fix_version 与 TestRepoPath（及 sheet/label 取值）、Assignee 与执行结果留空说明、**未覆盖的验收点与"不涉及"维度及原因**、可调整项提示。

## 硬性约束

- 需求号/版本以用户告知为准，不提供则留空；禁止沿用示例值或编造
- Priority 仅 `高`/`中`/`低`，按判定表取值
- 一条用例一个验证点；多断言只允许在端到端主流程用例
- 业务规则用化简后的判定表，禁止笛卡尔积全组合；条数不设比例
- 「执行结果」列必须留空；Assignee 未指定留空，不得预填
- 覆盖矩阵开启时，每个验收点必须被覆盖，否则生成失败
- 用例口径以需求最终确认版本为准，禁止照抄过期自测稿
- **用例只写用例本身**：只含业务前置状态 + 数据条件 + 操作 + 预期；不写环境准备、造数步骤、具体单号/账号/文件名/环境路径（规范 4.7）
- 默认单 sheet；多 sheet 只能手动指定（`meta.sheets`），不得默认产出多 sheet
- 跨模块链路只测本次需求涉及的上下游链，向上下游各扩一层即止，不做全系统链路回归
- 生成必须走 `.agents/skills/test-case-excel/scripts/gen_testcase_xlsx.py`，禁止手写 OOXML
- 输出路径以 `meta.output` 或命令行第二参数为准，缺省本机桌面
- 生成后回读校验全过才交付（修正版/覆盖提示见脚本输出）

## 技能包文件

| 文件 | 用途 |
|---|---|
| `SKILL.md` | 本文件：触发前提与六步工作流 |
| `references/testcase-excel-standard.md` | **唯一权威**：14 列口径、用例分类与设计方法、优先级标准、覆盖矩阵、主业务检查表、技术约束 |
| `.agents/skills/test-case-excel/scripts/gen_testcase_xlsx.py` | 生成器：cases.json → xlsx（先临时文件 → 回读校验 → 原子替换），内置两段校验 |
| `.agents/skills/test-case-excel/scripts/verify_testcase_xlsx.py` | 独立校验器：复查既有 xlsx（可带 cases.json 做全量校验） |
| `.agents/skills/test-case-excel/scripts/smoke_test.py` | 自检：正向生成 + 与黄金样例逐格比对 + 5 个异常场景拦截 |
| `examples/cases.json` | 格式基准（单 sheet）：20 条原子化示例用例 + 14 个验收点映射 |
| `examples/cases-multi-sheet.json` | 多 sheet 格式基准（冒烟测试用例 / SIT测试用例 两个 sheet，独立 Label 与仓库路径） |
| `examples/expected.xlsx` | 黄金样例（由 examples/cases.json 生成），供 smoke_test 逐格比对 |

## 运维部署

### ci-cd

## 何时触发

- 项目需要自动化构建、测试、部署。
- 排查流水线失败、补质量门禁。

## 流水线阶段

1. **检出与环境准备**：固定依赖版本，缓存依赖。
2. **静态检查**：Lint、格式、类型检查、漏洞扫描，失败即停。
3. **单元/集成测试**：测试覆盖率门槛，失败阻断合并。
4. **构建打包**：产出制品，记录版本号（Git 短哈希 + 语义版本）。
5. **镜像构建**：多阶段构建，基础镜像固定，禁止 `latest` 标签。
6. **部署**：按环境（dev/staging/prod）分离，生产需人工审批。

## 质量门禁

- 测试不通过、覆盖率低于门槛、高危漏洞存在 → 阻断合并/部署。
- 流水线自描述：失败日志能直接定位是哪一步、什么原因。

## 约定

- 配置即代码（YAML 入库），不依赖人工点击。
- 镜像标签唯一可追溯，回滚能指到具体版本。
- 密钥走仓库 secret 管理，不写进流水线脚本。

## 禁止

- 用 `latest` 标签部署生产。
- 跳过测试直接发布。
- 把生产部署设成自动无审批触发。

### container-deploy

## 何时触发

- 写 Dockerfile、docker-compose、K8s Deployment/Service/Ingress。
- 把服务搬到容器或 K8s 集群。

## Dockerfile 要点

- 多阶段构建，运行镜像只含运行时，不带构建工具与源码。
- 固定基础镜像版本，不裸用 `latest`。
- 非 root 用户运行；暴露端口与健康检查。
- 层缓存友好，依赖拷贝放前面。

## K8s manifest 要点

- 资源请求/限制（requests/limits）都配，避免抢占与 OOM。
- 就绪/存活探针（readiness/liveness）配置合理，避免过早流量或死循环重启。
- 环境变量与密钥分开：敏感值用 Secret，普通配置用 ConfigMap。
- 副本、滚动更新策略、优雅终止（terminationGracePeriodSeconds）。

## 基础设施即代码

- 所有部署配置入库版本管理，可复现、可评审。
- 密钥走 Secret / 外部 secret manager，不写进镜像或 manifest 明文。

## 禁止

- 镜像里硬编码密码或环境地址。
- 不配探针导致流量打到未就绪实例。
- 生产用 `latest` 或无版本标签。

### git-workflow

## 何时触发

- 每次提交、分支管理、合并、打标签。

## 提交规范

- **原子提交**：一次提交只做一件事，可单独回滚。
- **conventional commit**：`<type>(<scope>): <动宾短语>`，如 `feat(auth): 增加登录验证码校验`、`fix(order): 修复重复扣减库存`。
- type：feat / fix / refactor / test / docs / chore / perf / ci。
- 用平实工程化中文，动宾结构，不写口号、不加引号噱头。

## 分支策略

- 主干保持可发布；功能从主干切分支，完成后合并。
- 合并前跑测试与评审；用 squash 或保持原子历史，视团队约定。

## 安全与历史

- 提交前确认无密钥、无大文件。
- 打版本标签对应发布制品，便于回滚。
- 不 force push 共享分支。

## 禁止

- 一次提交混多个无关改动。
- commit message 写"修改""更新代码"这类无信息量内容。
- 把密钥、大二进制文件提交进历史。

### observability

## 何时触发

- 新服务上线前、给现有服务补监控。
- 排障时需要从日志/指标定位问题。

## 三大支柱

1. **结构化日志**：JSON 格式，带 traceId、租户、用户、时间；不打印敏感数据；级别合理。
2. **指标（RED）**：请求 Rate、错误 Errors、延迟 Duration（P50/P95/P99）；资源（CPU/内存/连接池）。
3. **链路追踪**：跨服务传递 traceId，关键调用埋点，能串起一次请求经过哪些服务。

## 告警与预案

- 关键指标设阈值告警（错误率突增、P99 飙升、Pod 反复重启、OOM）。
- 上线前准备：监控看板、告警接收人、回滚命令、降级开关。
- 告警要可行动，避免噪音轰炸。

## 上线检查

- 确认日志能采集、指标有看板、告警已接通。
- 灰度/分批发布，先小流量观察指标再全量。

## 禁止

- 上线只看"启动成功"，不看错误率。
- 日志里打印敏感信息。
- 告警无人接收或只告警不处置。

## 详细清单

四个黄金信号、SLI/SLO 写法、告警四级分档与上线前三样：[references/slo-alerting.md](.agents/skills/observability/references/slo-alerting.md)。

## 问题排查

### devops-troubleshoot

## 何时触发

- Pod 起不来、反复重启、服务不通、CI 挂了、数据库异常。
- 线上环境类故障，区别于业务逻辑 bug。

## 先止血

- 优先恢复服务：回滚版本、扩容、切流量、降级；根因排查另开任务。
- 保留现场：先抓日志、describe、事件、指标，再动环境。

## 分类速查

| 现象 | 先查 |
| --- | --- |
| Pod OOMKilled / 内存暴涨 | 内存 limit、内存泄漏、缓存无界、大查询 |
| CrashLoopBackOff | 启动命令、配置、依赖服务未就绪、探针过严 |
| Pod Pending | 资源不足、节点污点、PV 未绑定、调度限制 |
| 网络不通 / 504 | Service/Endpoint、CNI、NetworkPolicy、Istio 规则、DNS |
| PV 挂载失败 | 存储类、权限、容量、挂载路径冲突 |
| CI 失败 | 哪一步失败、依赖版本、缓存、权限、超时 |
| DB 死锁/慢查询 | 锁等待、事务范围、缺索引、长事务 |

## 排查动作

- `kubectl describe pod` 看事件；`kubectl logs` 看前后段日志；`kubectl get events`。
- 对照 `observability` 的指标看是突发还是渐变。
- 每次只验证一个假设，记录结论。

## 禁止

- 一上来删 Pod / 重启集群碰运气。
- 不保留现场就重建。
- 止血后不追根因、不留监控。

### error-recovery

## 何时触发

- 部署后异常、改动导致功能损坏、误删数据、线上事故。

## 恢复步骤

1. **止损**：先评估影响范围（哪些用户/数据/功能），立即回滚到上一稳定版本或关闭新功能开关。
2. **保护数据**：涉及数据误操作先停写、备份现场，禁止直接覆盖；按备份/日志恢复。
3. **选择路径**：
   - 代码/部署问题 → 回滚镜像版本。
   - 配置问题 → 回退配置。
   - 数据问题 → 从备份/日志重放，谨慎操作。
4. **验证恢复**：对照 `functional-verify` 确认指标与功能恢复正常。
5. **复盘**：记录时间线、根因、处置、改进项，补监控与防护。

## 原则

- 恢复优先于解释，先让服务可用。
- 不在线上同时做修复和重构。
- 每一步操作可回退，保留操作记录。

## 禁止

- 故障中边猜边改生产。
- 没备份就直接改库。
- 恢复后不复盘、不留改进项。

### systematic-debug

## 何时触发

- 功能报错、结果不对、线上异常。
- 反复改不好的疑难问题。

## 四阶段

1. **复现**：找到稳定复现条件（输入、环境、时序），记录现象与预期差异。复现不了先收集更多证据，不要盲改。
2. **定位**：从现象沿调用链/日志/指标缩小范围，形成明确假设，用最小实验逐个验证，一次只改一个变量。
3. **修复**：针对根因改，不是压住症状；改完确认复现用例通过。
4. **防护**：补回归测试，加日志/监控，防止同类问题再发。

## 纪律

- **一次只改一个变量**，否则无法判断是哪处生效。
- **失败三次触发复盘**：同一问题改了 3 次仍未解决，停下来重新审视假设与架构，而不是继续试。
- **先恢复服务再根治**：线上故障先止血（回滚/降级），根因另开任务排查。

## 禁止

- 不看日志/报错直接猜着改。
- 同时改多处然后"看看好没好"。
- 把报错信息吞掉、重试掩盖根因。
- 修好不留测试和监控。
