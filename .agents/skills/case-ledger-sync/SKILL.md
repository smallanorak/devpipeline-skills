---
name: case-ledger-sync
description: 测试用例台账读写。当需要把 Excel 用例台账批量读成结构化用例、或把执行结果按「通过/部分通过/不通过/阻塞/跳过」回填并整行着色时使用：自动识别一个文件里的多个用例页、跳过封面与统计页、支持按 sheet/行号/优先级/任务号/未执行过滤，回写走临时文件校验与备份还原，带行号漂移保护与去重。不适用于用例设计与新用例编写（走 spec-write）、接口调用与断言执行（走 api-case-runner）、缺陷单流转（走项目缺陷流程）。
license: MIT
compatibility: Claude Code / Claude.ai / 通用 Agent Skills（SKILL.md）规范；脚本需 Python ≥ 3.9，纯标准库无第三方依赖，不需要装 Excel
metadata:
  stage: testing
  version: 0.5.0
---

# 测试用例台账读写（case-ledger-sync）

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
python scripts/read_cases.py <用例.xlsx | 用例目录> --strict
python scripts/read_cases.py <用例.xlsx> --sheets "研发自测用例,系统用例"
python scripts/read_cases.py <用例.xlsx> --rows 2,4-6 --priority P0 --requirement PROJ-1234 --todo
```

输出 `{"files","count","warnings","infos","cases":[{"file","sheet","row","id","cells":[14列]}]}`。

**读完先看 `count` 和 `infos`，再决定要不要执行**：`infos` 里 `action:"skipped"` 是被判定为非用例页的 sheet（封面/说明/统计），`action:"skipped_rows"` 是被跳过的空编号行（合计/小计）。如果被跳过的是真用例页，说明表头被改过，回到 `--strict` 排查，不要用 `--allow-nonstandard` 硬跑。

`--sheet` 是子串匹配（`系统` 会同时命中「系统用例」「系统集成」），要精确指定用 `--sheets` 逗号分隔。

细节：见 [references/sheet-detection.md](references/sheet-detection.md)。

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
python scripts/write_results.py <用例.xlsx> results.json          # 已填的行自动跳过（续跑安全）
python scripts/write_results.py <用例.xlsx> results.json --force  # 覆盖重写
```

- **`id` 必填**：与 A 列编号不一致整批中止（exit 2），缺 `id` 同样整批拒绝——没有它就退化成"按行号盲写"，插一行全错位。
- 先落临时文件校验，全部通过才覆盖原文件；覆盖前自动备份 `.bak`，校验失败从备份还原，**原文件不会因回写失败丢失**。
- 文件被 Excel 占用时自动另存 `<原名>-修正版.xlsx`，必须把实际路径告诉用户。
- 回写后核对输出的 `coverage`：每个用例页 `rows/filled/empty` 应与本次判定数一致，`empty>0` 说明有漏写，查清再交付。

细节：见 [references/writeback.md](references/writeback.md)。

## 禁止

- 不带 `id` 就回写（会让行号漂移校验失效）。
- 看到 `count` 偏小就直接认定"用例就这么多"，不核对 `infos` 里跳过的是什么。
- 回写失败后手工改 Excel 补结论——应从备份还原后重跑脚本。
- 把 `跳过` 计入通过率。
- 用 `--allow-nonstandard` 跑正常业务（它只用于排障）。

## 验证

```bash
python tests/selftest.py                      # 本 Skill 自带夹具，离线可跑
python tests/selftest.py --keep               # 保留夹具目录，便于手工查看
```

自测覆盖：14 列解析、四种过滤、多 sheet 用例页判定与空编号行跳过、`--strict` 拦截、五态着色、`--force` 不膨胀、编号漂移中止、写入失败原文件存活（故障注入）、sharedStrings 去重、富特性保真（`mc:Ignorable`/`x14ac`/合并单元格/数据验证/条件格式/冻结窗格/列宽/页面设置/共享公式/外部 part/`dxfs`）。

全绿才算可用；任一项 FAIL 都说明回写会破坏用户的台账文件，不要交付。
