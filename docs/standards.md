# 规范基线：这套 Skill 为什么可以当基线用

> 本文件回答一个问题：同样是"把研发规矩写成文件"，为什么这套东西能被团队、被 CI、被不同客户端一致地执行，而不是一堆各写各的提示词。
>
> 结论先说：**每个约束都有出处、有机检、有闸门、有可运行示例兜底**。以下四层，缺一层就退化成"文档"。

---

## 一、四层结构

| 层 | 解决什么 | 在本仓库的落点 |
| --- | --- | --- |
| L1 外部标准对齐 | 不发明私有格式，跟通用规范走 | Agent Skills（SKILL.md）、SemVer、Keep a Changelog、Conventional Commits、ISO/IEC/IEEE 12207、ISTQB、NIST SSDF、OWASP Top 10 |
| L2 仓库内硬约束 | 让 21 份文件长得一样、能被同一个脚本读懂 | 目录一层平铺、`name` 与目录同名、frontmatter 六字段白名单、`description` 必含边界、`metadata.stage` 六值枚举、正文 ≤500 行 |
| L3 机检与 CI | 靠工具而不是靠自觉 | `validate-skills.py`、`check-manifests.py`、`build-agents-md.py` 生成物一致性、`examples` 的 `mvn test` |
| L4 流程闸门 | 把单点规则串成不可跳步的链路 | `ai-coding-onboarding` 的 S1–S7 与 G1–G7，产物与追溯链 |

L1 决定"像不像行业做法"，L2 决定"能不能规模复制"，L3 决定"会不会腐化"，L4 决定"有没有真正管住过程"。

## 二、L1：外部标准对齐

不要求认证，只要求**能被对照**。每一条都能在公开文档里查到原文。

| 规范 | 版本 / 出处 | 在本仓库怎么用 |
| --- | --- | --- |
| Agent Skills | `SKILL.md` 约定，frontmatter 六字段（`name` / `description` / `license` / `allowed-tools` / `compatibility` / `metadata`） | 21 个 Skill 全部按此结构，字段白名单由 `validate-skills.py` 强校验，多一个字段就报错 |
| Semantic Versioning | 2.0.0 | 插件包 `0.5.0`，单个 Skill 各自 `metadata.version`；破坏性改动抬主版本 |
| Keep a Changelog | 1.1.0 | `CHANGELOG.md` 固定 `新增 / 变更 / 修复 / 移除` 四类，未发版内容进 `[Unreleased]` |
| Conventional Commits | 1.0.0 | 提交信息 `<type>(<scope>): <动宾>`，`feat` / `fix` / `docs` / `refactor` / `chore`，中文描述不用修辞 |
| ISO/IEC/IEEE 12207 | 2017，软件生命周期过程 | 阶段划分参照其"需求 → 设计 → 实现 → 测试 → 交付 → 运维"主线，对应 S1–S7 |
| ISTQB 测试准出 | 退出准则（exit criteria）实践 | S5 的 G6 闸门要求"P0 全过、遗留仅限客观非代码项且登记接受"，不达标不发布 |
| NIST SP 800-218 SSDF | 安全软件开发实践 | `security-check` 的四类必查项（鉴权、SQL、租户隔离、输入校验）与"安全点必须人审"红线 |
| OWASP Top 10 | 2021 | `security-check/references/owasp-spring.md` 逐条映射到 Spring 落地写法 |
| Google SRE（SLI/SLO 与告警） | SRE Workbook 实践 | `observability/references/slo-alerting.md` 给 SLI 定义、SLO 目标与四级告警分档 |
| 14 列用例台账 | 团队既有台账口径，见 `test-case-excel/references/testcase-excel-standard.md` | 用例生成与执行共用同一份列定义，避免"生成的表和执行的表不是一张表" |

> 说明：这里是**对齐与参照**，不是宣称通过任何认证。对外表述统一用"参照""对齐""按……口径"，避免"符合标准"这类无法举证的措辞。

## 三、L2：仓库内硬约束（全部可机检）

| 约束 | 判定 | 违反后果 |
| --- | --- | --- |
| Skill 目录只能一层 | `.agents/skills/<name>/SKILL.md`，禁止嵌套 | 客户端发现不了，等于没装 |
| 目录名 = `name` 字段 | 小写字母 / 数字 / 连字符，≤64 字符，不含 `claude`、`anthropic` 等保留字 | 校验失败，CI 红 |
| frontmatter 只允许六字段 | 白名单比对 | `validate-skills.py` 直接报"规范外字段" |
| `description` 必含边界 | 必须出现"不适用于"，≤1024 字符，不含 XML 标签 | Agent 会在错误场景误触发 |
| `metadata.stage` 必填 | `orchestration` / `requirement` / `coding` / `testing` / `deploy` / `troubleshooting` | `build-agents-md.py` 报"未知 stage"，生成中断 |
| 正文 ≤500 行 | 超限只为警告，但要求拆 `references/` | 主文件膨胀，触发精度下降 |
| 正文四段固定 | 何时触发 → 流程/原则 → 禁止 → 验证 | 没有"禁止"和"验证"的规则不可执行 |
| 脚本零依赖 | Python 纯标准库、Node 无 npm 依赖 | 装了还要装环境，等于没人用 |
| 脚本必须自带离线自测 | `tests/selftest.py` 自己造夹具、自己起桩服务 | 无法回归，改一次不知道坏没坏 |
| 凭据不进仓库 | 只留 `*.example.json`，真实值走使用方 `config/env.local.json` | 校验清单项 + 安全红线 |
| 跨 Skill 数据结构要有 schema | `assets/*.schema.json` | 两个 Skill 之间的接缝靠口头约定必然漂移 |

四段正文的写法要求（来自 `CONTRIBUTING.md`，此处是判定口径）：

```markdown
## 何时触发
- 具体到"用户在做什么"，不写"当需要时"

## 流程 / 原则
- 可执行步骤或判断标准，能给数字就给数字

## 禁止
- 明确不做什么（最有价值的一段）

## 验证
- 怎么证明这条规矩被执行了：跑什么命令、看什么产物
```

## 四、L3：机检与 CI（三道静态关 + 一道动态关）

```bash
python scripts/validate-skills.py    # 目录名、字段白名单、description 边界与长度、stage 枚举
python scripts/check-manifests.py    # plugin.json / marketplace.json 必填字段与版本一致
python scripts/build-agents-md.py    # 由 21 个 Skill 生成 AGENTS.md；CI 比对生成物，忘跑就红
cd examples/spring-boot-k8s && mvn test   # 12 个用例全绿，规则落到代码的证据
```

四关的分工：

1. **结构关**：能不能被客户端加载（目录、命名、字段）。
2. **清单关**：插件市场装出来的是不是同一份内容（版本、必填字段）。
3. **单文件关**：不认 Skill 目录的客户端（Codex / Cursor / Gemini CLI / Copilot）拿到的 `AGENTS.md` 是否与源一致。
4. **行为关**：规则写进真实代码后还成立吗——示例项目的 12 个测试是唯一动态证据。

这四关是"标杆"和"文档集合"的分界：**任何一条规则，都能在 CI 里被否定**。

## 五、L4：流程闸门（S1–S7 / G1–G7）

`ai-coding-onboarding` 是唯一一个编排型 Skill，它不实现单点动作，只负责顺序、产物与放行条件：

| 阶段 | 闸门 | 闸门类型 | 产物 |
| --- | --- | --- | --- |
| S1 规划与需求方向 | G1 | 人工确认 | 需求方向确认结论 |
| S2 PRD | G2 | 人工确认 + 自核 | PRD（含可测试验收标准） |
| S3.1 产品设计 | G3 | 人工确认 + 自核 | 功能 / 交互 / 流程 / 规则 / 字段 / 状态 |
| S3.2 详细设计 | G4 | 自核 + 人工确认 | 总体设计 + 数据模型 + 接口契约 + 逐功能实现 |
| S4 开发与自测 | G5 | 自核（流程内） | 代码 + 自测用例台账 + 自测结果 |
| S5 测试与准出 | G6 | 自核 + 人工确认 | 测试报告（含遗留登记） |
| S6 部署发布 | G7 | 自核 + 人工确认 | 发布记录 + 发布后冒烟 |
| S7 维护回流 | 无强制闸门 | 登记即闭环 | 缺陷 / 反馈台账、回流条目 |

三条硬规则，任何团队都能立刻用上：

1. **正向不跳阶段**：上一阶段未闭环不进下一阶段；已有成熟产物可按"阶段切入规则"做准入核对，不重走。
2. **追溯不断链**：每条验收标准 → 对应设计点 → 对应用例编号，任一环缺失视为未完成。
3. **准出看报告，不看嘴**：G6 以独立测试报告为准，自测通过不等于测试通过。

## 六、这份基线的可验证特征

对标"能不能被别人拿去当标杆"，只列能验证的：

| 特征 | 怎么验 |
| --- | --- |
| 可复现 | `git clone` 后 `bash scripts/install.sh`，重启会话即生效；示例项目 `mvn test` 12/12 |
| 可机检 | 三个 Python 脚本零依赖运行，CI 每次提交都跑 |
| 可裁剪 | 任一目录单独拷走可用；`install.ps1 -Stage deploy` 按阶段装 |
| 可扩展 | 新增 Skill 只需建目录 + 六字段 frontmatter + 四段正文，校验脚本自动纳入 |
| 跨客户端 | `.agents/skills` 单一主源，`.claude/skills` / `.cursor/skills` 链接复用；`AGENTS.md` 覆盖其余 |
| 双语 | `README.md` / `README.en.md` 同步维护，Skill 正文中文、字段英文 |
| 双平台 | GitHub 与 Gitee 同源双推，`scripts/push-all.*` 一条命令 |
| 可复用 | 仓库根 `action.yml` 可被外部仓库 `uses: smallanorak/devpipeline-skills@main`，四个输入可开关；模板见 `examples/github-action/skills-check.yml` |
| 可回归 | 三个带脚本 Skill 各有 `tests/selftest.py`，CI 与本地同一套 |

## 七、差距与路线（做到"行业标杆"还缺什么）

诚实列出，按投入产出排序：

| 优先 | 事项 | 判定标准 |
| --- | --- | --- |
| P0 ✅ | 三个校验关已封装为 composite Action：`action.yml` 提供 `path` / `skills-dir` / `manifests` / `agents-md` 四个输入与 `skills` 输出，本仓 CI 以 `uses: ./` 自测 | 本仓自测通过；外部仓库接入后 CI 能拦住结构错误——**待首个外部仓库接入验证** |
| P0 | 补 2–3 个跨栈示例（Node / Python / 前端），不让"Java + K8s"成为唯一证据 | 每个示例都能 `npm test` / `pytest` 全绿 |
| P1 | 英文 Skill 正文（至少 `SKILL.md` 的 description 与四段标题），打开国际贡献入口 | 英文 README 与实际内容一致，无"中文-only"断点 |
| P1 | 版本节奏固定（月度小版本、季度大版本），Release 附变更摘要与迁移说明 | 连续 3 个版本不跳票 |
| P1 | 贡献者路径：issue 模板 → 讨论 → PR → 校验 → 合并，响应 48 小时内 | 外部 PR 有合并记录 |
| P2 | 规范自证：`docs/standards.md` 随版本更新，附"本版对照了哪些标准" | 每次发版有对照条目 |
| P2 | 指标面板：clone / star / issue 响应 / 外部引用，按季度复盘 | 有连续 4 个季度的数据 |

不追 star 数，追"被别人的 CI 引用"和"被团队当内部规范底稿改"——这两件事才说明它成了基线，而不是一篇收藏夹里的文章。

---

*本文件与 `README.md`、`CONTRIBUTING.md`、`CHANGELOG.md` 共同构成规范面；改动任一处的口径，需同步其余三处。*
