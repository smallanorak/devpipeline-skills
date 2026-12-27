---
name: test-case-excel
description: 标准测试用例 Excel 生成。当需要把已确认的需求整理成自测/标准测试用例台账（单 sheet「研发自测用例」、14 列标准表头、末列「执行结果」留空，可选「覆盖矩阵」sheet 自证验收点全覆盖）时使用：按验收点清单与分类设计用例，生成后回读校验全过才交付。不适用于用例接口级执行与结果回填（走 api-case-runner、case-ledger-sync）、PRD 与验收点尚未确认时的用例编写、缺陷单流转。
license: MIT
compatibility: Claude Code / Claude.ai / 通用 Agent Skills（SKILL.md）规范；脚本需 Python ≥ 3.9，纯标准库无第三方依赖，不需要装 Excel
metadata:
  stage: testing
  version: 2.1.0
---

# 标准测试用例 Excel 生成技能

**格式与方法的唯一权威是 `references/testcase-excel-standard.md`**，本文件只规定触发前提与工作流；写法看 `examples/cases.json`；生成与校验交给 `scripts/`。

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
   `python scripts/gen_testcase_xlsx.py cases.json`
   跨目录：`python "<技能目录>/scripts/gen_testcase_xlsx.py" "<cases.json 绝对路径>"`
3. 脚本内置两段校验：写盘前（spec 结构/ meta /字段/取值/编号/自指/单元格长度/非法字符/验收点覆盖）不过则不落盘；写盘后（zip/XML/sheet/表头/行数/取值域/执行结果留空/矩阵完整）不过则丢弃临时文件、不覆盖目标。
   - 只 WARN 不阻断的两项：**环境泄漏**（Data/Description 出现 DEV、UAT、测试环境、桩、stub、mock、日志开关、部署、服务器 等词，提醒改写为数据条件，确认需要可保留）、**开启矩阵但 `ac_list` 为空**（跳过矩阵）。
4. **校验全部通过才算交付**；失败按报错改 `cases.json` 重跑，不得跳过、不得手改 xlsx。
5. 需要复查既有文件：`python scripts/verify_testcase_xlsx.py <xlsx> [cases.json]`；改动脚本后跑 `python scripts/smoke_test.py` 回归。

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
- 生成必须走 `scripts/gen_testcase_xlsx.py`，禁止手写 OOXML
- 输出路径以 `meta.output` 或命令行第二参数为准，缺省本机桌面
- 生成后回读校验全过才交付（修正版/覆盖提示见脚本输出）

## 技能包文件

| 文件 | 用途 |
|---|---|
| `SKILL.md` | 本文件：触发前提与六步工作流 |
| `references/testcase-excel-standard.md` | **唯一权威**：14 列口径、用例分类与设计方法、优先级标准、覆盖矩阵、主业务检查表、技术约束 |
| `scripts/gen_testcase_xlsx.py` | 生成器：cases.json → xlsx（先临时文件 → 回读校验 → 原子替换），内置两段校验 |
| `scripts/verify_testcase_xlsx.py` | 独立校验器：复查既有 xlsx（可带 cases.json 做全量校验） |
| `scripts/smoke_test.py` | 自检：正向生成 + 与黄金样例逐格比对 + 5 个异常场景拦截 |
| `examples/cases.json` | 格式基准（单 sheet）：20 条原子化示例用例 + 14 个验收点映射 |
| `examples/cases-multi-sheet.json` | 多 sheet 格式基准（冒烟测试用例 / SIT测试用例 两个 sheet，独立 Label 与仓库路径） |
| `examples/expected.xlsx` | 黄金样例（由 examples/cases.json 生成），供 smoke_test 逐格比对 |
