# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 与语义化版本，提交信息遵循 Conventional Commits。

## [Unreleased]

### 新增

- `ai-coding-onboarding` 0.1.2、`code-review` 0.4.1、`functional-verify` 0.4.1、`api-contract` 0.4.1、`spec-write` 0.4.1：新增强制规则「列表页必须按规则稳定排序」。所有列表、分页、滚动加载、下拉与导出查询必须显式排序，并在排序链末项追加唯一键（如主键 `id`）兜底，禁止不排序或只按时间/热度/状态/名称等可重复字段排序；分页遍历必须不重复、不遗漏。规则落到 S2 验收标准、S3.1 产品设计、S3.2 接口契约、S4 自测、S5 测试报告、S6 发布冒烟与 G4–G7 闸门清单，并补充 stack-conventions 各栈写法与 pitfalls 坑 18
- `ai-coding-onboarding` 0.1.1：产品设计阶段纳入交互示意图与页面原型产物。复杂需求（多页面/多 Tab、流程分支多、状态流转多、关键功能交互绕）在 S3.1 配套线框、信息架构、主流程与异常流程、状态流转、逐功能交互示意，多页面或关键链路再出可点击走主路径的轻量页面原型（静态示例数据、不接后端、不绑技术框架、标注「示意」）；小改动可纯文字，是否出图由 AI 初判、用户确认。绘图与原型能力复用公共技能 `doubao-visualization`（html_svg 分支），不在本技能内嵌绘图实现；详细设计阶段按需补分层/依赖/时序图。G3 自核清单与 S3.1 提示词同步补齐
- `ai-coding-onboarding`：七阶段闸门编排技能。S1 规划与需求方向 → S2 PRD → S3.1 产品设计 → S3.2 详细设计 → S4 开发与自测 → S5 测试与准出 → S6 部署发布 → S7 维护回流，G1–G7 逐闸放行，未过闸不进下一阶段；含阶段切入规则（可携带已有产物从任意阶段进入，不重走已闭环部分）、小改动轻量链路（不豁免阶段、只精简产物）、追溯链（验收标准 → 设计点 → 用例编号）与红线清单；各阶段动作、模板、自核清单拆在 `references/stage-*.md`，另有 `gate-checklists`/`prompts`/`pitfalls`/`stack-conventions` 四份参考；`metadata.stage: orchestration`，同步在 `build-agents-md.py` 新增「流程编排」分组
- `test-case-excel`：标准测试用例台账生成。14 列标准表头（单 sheet「研发自测用例」，末列执行结果留空），按验收点清单与分类设计用例，可选覆盖矩阵自证验收点全覆盖；生成走临时文件 → 回读校验 → 原子替换，内置两段校验；配 `scripts/smoke_test.py` 离线自测（与黄金样例逐格比对 + 异常场景拦截）
- `case-ledger-sync`：Excel 用例台账读写。14 列标准台账解析、多 sheet 用例页自动判定（封面与统计页进 `infos` 跳过、空编号行不计入）、`--sheets`/`--rows`/`--priority`/`--requirement`/`--todo` 过滤、五态回写与整行着色、原子写 + `.bak` 还原、`id` 行号漂移保护（缺 `id` 整批拒绝）、sharedStrings 按内容去重、`mc:Ignorable`/`x14ac` 前缀保真；配 `tests/selftest.py` 离线自测（含故障注入与富特性断言）
- `api-case-runner`：接口用例批量执行。扫 Spring `@*Mapping`/`@ApiOperation`/Javadoc 建路由索引，按用例文本自动匹配接口（不让用户人工指定 URL），自动带出 `@RequestParam`/`@RequestBody` 骨架、从预期结果列起草断言，批量执行输出 `results.jsonl`；含自动登录取 token、`--auth-from` 运行时占位注入、写操作默认拦截、响应字段抽取、`--log` 台账
- `api-case-runner/assets/`：`plan.schema.json` 与 `results.schema.json`，后者是两个 Skill 的接缝契约
- `tools/sync-skills.ps1`：把 Skill 主源 `.agents/skills` 链接给 `.claude/skills`、`.cursor/skills`，支持 `-Status` 与 `-Remove`；Windows 用目录联接（无需管理员），Linux/macOS 用符号链接
- `action.yml`：composite GitHub Action，把三道静态校验关（`SKILL.md` 结构 / 插件清单 / `AGENTS.md` 一致性）打包，外部仓库可 `uses: smallanorak/devpipeline-skills@main` 直接引用；输入 `path`、`skills-dir`、`manifests`、`agents-md`，输出 `skills`（校验数量）；纯 Python 标准库，不装包。CI 新增 `action-self-test` job 以 `uses: ./` 自测
- `examples/github-action/skills-check.yml`：外部仓库复用校验关的可复制 workflow 模板
- `scripts/build-agensi.py` 与 `scripts/agensi/SKILL.md`：Agensi 上架包构建脚本与根 `SKILL.md` 模板入库，产物（`dist/`）仍不入版本库；构建可复现，自动纳入全部 21 个 Skill、三个工具链与 README

### 变更

- Skill 主源迁到 `.agents/skills/`，仓库内只保留一份 Skill；`.claude/skills`、`.cursor/skills` 为脚本生成的链接目录，已加入 `.gitignore`
- `scripts/install.sh`、`scripts/install.ps1`、`scripts/validate-skills.py`、`scripts/build-agents-md.py` 改用新路径；`AGENTS.md` 重新生成
- 手动复制过旧 `skills/` 的，请重新执行安装脚本或 `tools/sync-skills.ps1`
- `stack-conventions.md` 工程命名示例改为 `<product>-*` 占位符，去掉写死的具体项目名，避免技能对外带上私有项目信息
- 版本号升至 0.5.0（插件清单、marketplace 与两个新 Skill 的 frontmatter 同步）
- CI 增加 Node 运行时与两个脚本型 Skill 的自测步骤
- 明确"带脚本的 Skill"约定：脚本零依赖、必须自带离线自测、凭据只走 `config/env.local.json`
- `check-manifests.py` 支持 `--root <仓库根>`；`build-agents-md.py` 支持 `--root` 与 `--check`（只比对不写，不一致返回 1）。默认行为不变，现有 CI 命令无需改动
- `AGENTS.md` 生成导语改为六段口径（流程编排为入口 + 五类阶段），重新生成

### 文档

- 新增 `docs/standards.md`：规范基线说明。四层结构（外部标准对齐 / 仓库内硬约束 / 机检与 CI / 流程闸门）、外部标准对照表（Agent Skills、SemVer、Keep a Changelog、Conventional Commits、ISO/IEC/IEEE 12207、ISTQB、NIST SSDF、OWASP Top 10、SRE SLI/SLO）、可验证特征与后续路线
- README 增补「规范与质量基线」小节（四层结构 + 四道 CI 关），中英文同步；导语明确可当团队规范底稿与 Skill 仓库模板
- `CONTRIBUTING.md` 补充合并门槛（可机检或可复现优先）与结构变更的四处同步要求；阶段枚举补 `orchestration`
- README 增补「安装 · 方式六：从 Agensi 市场获取」，说明上架包由 `scripts/build-agensi.py` 从 `.agents/skills/` 生成、与仓库同源；两个 README 顶部加 Agensi 徽标（本地 SVG，GitHub / Gitee 均可显示）
- 推广话术同步更新定位句、事实清单与标杆路线（私有目录，不入仓库）

## [0.4.0] - 2026-12-13

### 新增

- `code-review/references/checklist.md`：P0/P1/P2 分级评审清单与意见写法示例
- `security-check/references/owasp-spring.md`：OWASP Top 10 对应到 Spring / K8s 的逐项检查动作
- `observability/references/slo-alerting.md`：四个黄金信号、SLI/SLO 写法、告警四级分档
- `scripts/build-agents-md.py` 与生成物 `AGENTS.md`：给 Codex / Cursor / Gemini CLI / Copilot 等不认 skills 目录的客户端；CI 校验生成物与 `.agents/skills/` 保持同步
- `README.en.md`：英文版说明，两个 README 顶部互相切换

### 变更

- 版本号升至 0.4.0（插件清单与各 Skill frontmatter 同步）

## [0.3.0] - 2026-12-13

### 变更（破坏性）

- `skills/` 目录摊平为 `skills/<name>/SKILL.md` 一层，原来 `skills/<阶段>/<name>/` 的嵌套结构不再被 Claude Code 发现；阶段信息移入 frontmatter 的 `metadata.stage`。若你之前手动复制过，请重新执行安装脚本。
- README 阶段总览表改按 `metadata.stage` 索引。

### 新增

- `.claude-plugin/marketplace.json` 与 `plugin.json`：支持 `/plugin marketplace add smallanorak/devpipeline-skills` 一条命令安装。
- `scripts/validate-skills.py`：校验目录命名、字段白名单、description 长度与边界说明、正文行数。
- `scripts/check-manifests.py`：校验插件清单必填字段与版本一致性。
- `.github/workflows/ci.yml`：每次 push/PR 跑规范校验，并执行示例项目的 `mvn test`。
- `scripts/install.ps1`：Windows 安装脚本；`install.sh` 支持按阶段安装、修复计数失效。
- `CONTRIBUTING.md`、`.github/PULL_REQUEST_TEMPLATE.md`、`CODE_OF_CONDUCT.md`、`SECURITY.md`、`.editorconfig`。

### 修正

- 17 个 Skill 的 frontmatter 补齐 `license`、`compatibility`、`metadata.stage`、`metadata.version`，description 统一补「不适用于」边界，符合仓库自己声明的写法约定。

## [0.2.0] - 2026-12-12

### 新增

- `examples/spring-boot-k8s` 可运行示例：订单导出，规格 8 条验收标准、任务 11 条、12 个测试用例、Dockerfile、K8s 清单、CI 配置。
- 修复示例中的真实缺陷：`OrderStatus.of` 大小写不敏感，并补回归测试。
- GitHub Release v0.2.0 说明。

## [0.1.0] - 2026-12-11

### 新增

- 17 个 Skill，覆盖需求分析、代码编码、功能测试、运维部署、问题排查五个阶段。
- `README.md`（含徽章、五阶段示意图、装/不装对比表）、`LICENSE`（MIT）、安装脚本。
- `docs/guide.md` 使用指南。
- `assets/pipeline.svg` 与 `pipeline.png`、`assets/badges/` 本地徽章（不依赖第三方图片服务，GitHub 与 Gitee 均可显示）。
- `.github/ISSUE_TEMPLATE/`：新增 Skill 与规则反馈模板。
- `scripts/push-all.sh` / `push-all.ps1`：同时推送 GitHub 与 Gitee。
