# devpipeline-skills

<p>
  <a href="https://github.com/smallanorak/devpipeline-skills/actions/workflows/ci.yml"><img src="https://github.com/smallanorak/devpipeline-skills/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="assets/badges/license-mit.svg" alt="License: MIT">
  <img src="assets/badges/skills-21.svg" alt="21 Skills">
  <img src="assets/badges/stages-5.svg" alt="5 Stages">
  <img src="assets/badges/lang-zh.svg" alt="中文">
  <a href="https://www.agensi.io/skills/devpipeline-skills"><img src="assets/badges/market-agensi.svg" alt="Agensi"></a>
  <img src="assets/badges/prs-welcome.svg" alt="PRs Welcome">
</p>

中文 ｜ [English](README.en.md)

中文全栈研发流水线 Skill 包：覆盖**需求分析 → 代码编码 → 功能测试 → 运维部署 → 问题排查**五个阶段的一套 Claude Code / Agent 可直接加载的标准 Skill 集合，另含 1 个把五阶段串成闸门链路的编排技能。

不止是规则文本：21 个 Skill 共用一套可机检的结构约定——CI 校验目录与字段、校验插件清单、校验 `AGENTS.md` 生成物一致性，示例项目用测试兜底。可以直接当团队内部规范底稿改，也可以作为自己 Skill 仓库的模板。

每个 Skill 是一个独立文件夹，内含符合 Agent Skills 规范的标准 `SKILL.md`（frontmatter + 何时触发 + 流程 + 禁止 + 验证）。装上就生效：插件一键装、安装脚本批量装、或直接复制到 `~/.claude/skills/`。

仓库里只有一份 Skill 源：**`.agents/skills/`**。Claude Code、Cursor 各自约定的 `.claude/skills`、`.cursor/skills` 由 `tools/sync-skills.ps1` 用链接指向主源，多客户端共用一份内容，不会出现拷贝漂移。

> 面向中文开发者，尤其适合 Java 后端 / 微服务 / K8s 容器化场景；规则与工程实践通用，不限语言。

![五阶段研发流水线](assets/pipeline.svg)

文档入口：[规范基线](docs/standards.md) ｜ [使用指南](docs/guide.md) ｜ [更新日志](CHANGELOG.md)

## 目录

- [这套包解决什么问题](#这套包解决什么问题)
- [阶段总览](#阶段总览)
- [规范与质量基线](#规范与质量基线)
- [当作 GitHub Action 用](#当作-github-action-用)
- [可运行示例](#可运行示例)
- [安装](#安装)
- [快速上手](#快速上手)
- [与其他 Skill 集合的关系](#与其他-skill-集合的关系)
- [Skill 写法约定](#skill-写法约定)
- [目录结构](#目录结构)
- [贡献](#贡献)

---

## 这套包解决什么问题

多数 Agent 在"能写代码"和"按工程纪律完整交付"之间有落差：需求没问清就写、一次大改难回滚、写完不测就交、上线不管监控、排障靠猜。本包把一条成熟研发流水线拆成 21 个可被 Agent 按需触发的 Skill，让模型在每个阶段按固定纪律工作，而不是临场发挥。

同一个需求（"给订单加个导出"），装与不装 Skill 的差别：

| 环节 | 没装 Skill | 装了这套 Skill |
| --- | --- | --- |
| 需求 | 直接开工，不问为谁导出、导哪些字段、多大并发 | `interview-clarify` 先问清动机与成功标准，`spec-write` 出可验收标准（如"5 万行以内 P95 ≤ 3s"） |
| 动手 | 一次改 8–12 个文件，改完一起试，出错难定位 | `task-breakdown` 拆成 10–30 分钟切片，`incremental-build` 一次只动一片 |
| 实现 | 凭记忆套旧版 API，跑不通再翻文档 | `doc-first` 先核对官方文档与版本差异，再写代码 |
| 测试 | 手点两下"看着没问题"，没有断言 | `tdd` 先写失败测试再实现，`functional-verify` 逐条对验收标准，异常与边界都要过 |
| 交付声明 | "已完成"，其实没跑过、没测过 | 拿不出运行证据的不算完成，`code-review` 五维评审 + P0 阻断 |
| 上线 | 直接改生产，出问题再翻日志 | `ci-cd` 质量门禁、`container-deploy` 探针与资源限制、`observability` 先接通告警 |
| 排障 | 猜着改，改三五次也不知道哪次生效 | `systematic-debug` 一次只改一个变量，失败三次强制回到假设层复盘 |

差别不在代码写得多漂亮，而在于**每一步都留下可验证的痕迹**。

## 阶段总览

| 阶段 | 阶段标记 | Skill |
| --- | --- | --- |
| 流程编排 | `metadata.stage: orchestration` | `ai-coding-onboarding` 七阶段闸门编排（S1 规划 → S2 PRD → S3.1 产品设计 → S3.2 详细设计 → S4 开发自测 → S5 测试准出 → S6 部署发布 → S7 维护回流，G1–G7 逐闸放行） |
| 需求分析 | `metadata.stage: requirement` | `interview-clarify` 需求澄清访谈、`spec-write` 规格说明书、`task-breakdown` 任务拆解 |
| 代码编码 | `metadata.stage: coding` | `incremental-build` 增量切片实现、`doc-first` 文档先行核对、`api-contract` 接口契约设计、`code-review` 代码评审 |
| 功能测试 | `metadata.stage: testing` | `tdd` 测试驱动开发、`functional-verify` 功能验收验证、`security-check` 发布前安全检查、`test-case-excel` 标准用例台账生成、`case-ledger-sync` 用例台账读写、`api-case-runner` 接口用例批量执行 |
| 运维部署 | `metadata.stage: deploy` | `ci-cd` 持续集成交付、`container-deploy` 容器化与部署、`observability` 可观测性监控、`git-workflow` 版本控制规范 |
| 问题排查 | `metadata.stage: troubleshooting` | `systematic-debug` 系统化根因排查、`devops-troubleshoot` 基础设施故障排查、`error-recovery` 错误恢复兜底 |

## 规范与质量基线

这套包的价值不在"有 21 个文件"，在于**每一条规矩都能被机器判定**。四层结构，缺一层就退化成文档：

| 层 | 作用 | 落点 |
| --- | --- | --- |
| L1 外部标准对齐 | 不发明私有格式，跟通用规范走 | Agent Skills 的 `SKILL.md` 六字段、SemVer 2.0.0、Keep a Changelog 1.1.0、Conventional Commits 1.0.0、ISO/IEC/IEEE 12207 阶段主线、ISTQB 测试准出、NIST SSDF、OWASP Top 10 |
| L2 仓库内硬约束 | 让 21 份文件长得一样、被同一个脚本读懂 | 目录一层平铺、
ame` 与目录同名、frontmatter 六字段白名单、`description` 必含"不适用于"、`metadata.stage` 六值枚举、正文 ≤500 行、正文四段固定 |
| L3 机检与 CI | 靠工具而不是靠自觉 | 三道静态关 + 一道动态关，见下 |
| L4 流程闸门 | 把单点规则串成不可跳步的链路 | `ai-coding-onboarding` 的 S1–S7 / G1–G7，产物与追溯链 |

CI 每次提交跑四道关，任何一条规则都能在 CI 里被否定：

1. **结构关**——`validate-skills.py`：目录命名、字段白名单、`description` 边界与长度、`stage` 枚举。
2. **清单关**——`check-manifests.py`：`plugin.json` / `marketplace.json` 必填字段与版本一致，插件装出来的是同一份内容。
3. **单文件关**——`build-agents-md.py` 由 21 个 Skill 生成 `AGENTS.md`，CI 比对生成物，忘跑直接红。
4. **行为关**——`examples/spring-boot-k8s` 的 `mvn test`，12 个用例全绿，规则落到代码后的唯一动态证据。

> 对齐不等于认证。对外表述统一用"参照""对齐""按……口径"，能举证的写成可复现命令，不写"符合标准"。

完整判定条件、外部标准对照表、可验证特征与"做到行业基线还缺什么"的路线，见 [docs/standards.md](docs/standards.md)。

## 当作 GitHub Action 用

仓库根的 [`action.yml`](action.yml) 把上面三道静态关打包成 composite Action：任何按 `.agents/skills/<name>/SKILL.md` 组织技能的仓库都能直接引用，纯 Python 标准库，不用装任何包。

```yaml
- uses: actions/checkout@v4
- uses: smallanorak/devpipeline-skills@main
  id: skills
  with:
    path: .                       # 默认 .，仓库根
    skills-dir: .agents/skills    # 默认同左
- run: echo "校验了 ${{ steps.skills.outputs.skills }} 个 Skill"
```

四个输入都能单独关：`manifests: "false"` 跳过插件清单，`agents-md: "false"` 跳过 `AGENTS.md` 一致性。可复制模板见 [`examples/github-action/skills-check.yml`](examples/github-action/skills-check.yml)。

本仓库 CI 里有一个 `action-self-test` job 用 `uses: ./` 跑这份 Action —— 规范要先约束住自己。

## 可运行示例

[`examples/spring-boot-k8s/`](examples/spring-boot-k8s/) 是一个能跑起来的最小项目（Java 17 + Spring Boot 3.2.5 + K8s），用「订单导出 CSV」这个具体需求把五个阶段各走了一遍：

```bash
cd examples/spring-boot-k8s
mvn test          # 12 个用例，全部通过
mvn spring-boot:run
curl -OJ "http://localhost:8080/api/orders/export.csv?status=PAID"
```

里面有规格文档（8 条验收标准）、任务清单（11 条）、可追溯的测试、Dockerfile、四份 K8s 清单和一份 CI 配置——想看这套 Skill 落到真实代码长什么样，看这个目录最直接。

## 三个带脚本的 Skill（可选增强）

其余 18 个 Skill 是纯规则（只读 `SKILL.md` 就能照做），这三个额外带了可执行脚本，把"要求留下运行证据"变成能真的产出证据：

| Skill | 做什么 | 需要 |
| --- | --- | --- |
| `test-case-excel` | 把已确认需求生成 14 列标准用例台账（单 sheet「研发自测用例」，末列执行结果留空，可选覆盖矩阵），生成后回读校验全过才交付 | Python ≥ 3.9，纯标准库，不需要装 Excel |
| `case-ledger-sync` | 读 Excel 用例台账（自动识别多 sheet、跳过封面与统计页）→ 按五态回写并整行着色，原子写 + 备份还原 + 行号漂移保护 | Python ≥ 3.9，纯标准库，不需要装 Excel |
| `api-case-runner` | 扫 Spring 注解建路由索引 → 按用例文本自动匹配接口（不用人指定 URL）→ 批量执行与断言 → 输出 `results.json` | Python ≥ 3.9 + Node ≥ 18 |

```bash
# 读用例 → 自动匹配接口 → 执行 → 回写
python .agents/skills/case-ledger-sync/scripts/read_cases.py 用例.xlsx --strict
python .agents/skills/api-case-runner/scripts/api_index.py --repo /path/to/backend --out-index api_index.json
python .agents/skills/api-case-runner/scripts/api_index.py --index api_index.json --xlsx 用例.xlsx \
       --base-url https://api.example.internal/api --out plan.json --report mapping.json
node .agents/skills/api-case-runner/scripts/run_plan.mjs plan.json --results results.jsonl --log run.jsonl
python .agents/skills/case-ledger-sync/scripts/write_results.py 用例.xlsx results.json
```

两个 Skill 之间只有一个契约：`results.json` 的 `{sheet,row,id,status,text}`（见 `api-case-runner/assets/results.schema.json`）。不装脚本也能按 `SKILL.md` 的规则手工做，脚本只是让同一件事可重复、可回归。

## 安装

### 方式一：作为插件安装（Claude Code，推荐）

```
/plugin marketplace add smallanorak/devpipeline-skills
/plugin install devpipeline-skills@devpipeline-skills
```

装完即可用，升级走 `/plugin update`，不用管文件放在哪。插件清单已用 `"skills": ["./.agents/skills/"]` 声明 Skill 目录，装出来的仍是同样的 21 个 Skill。

### 方式二：克隆仓库，链接到各客户端（多 Agent 共用一份）

```bash
git clone https://github.com/smallanorak/devpipeline-skills.git
cd devpipeline-skills
pwsh tools/sync-skills.ps1          # 生成 .claude/skills、.cursor/skills 指向 .agents/skills
pwsh tools/sync-skills.ps1 -Status  # 只查看现状
pwsh tools/sync-skills.ps1 -Remove  # 带走链接（不删主源）
```

链接目录已写进 `.gitignore`，换机器重新执行一次即可；改 Skill 后各客户端立刻生效，不用再同步。Linux/macOS 用同一个 pwsh 脚本，语义一致（那边建的是符号链接）。

### 方式三：运行安装脚本（复制到目标目录）

```bash
bash scripts/install.sh                     # 全部 → ~/.claude/skills
bash scripts/install.sh ~/my-skills         # 自定义目录
bash scripts/install.sh ~/my-skills testing # 只装某个阶段
```

Windows（PowerShell）：

```powershell
pwsh scripts/install.ps1
pwsh scripts/install.ps1 -Target D:\my-skills -Stage deploy
```

### 方式四：手动复制

```bash
mkdir -p ~/.claude/skills
cp -r .agents/skills/*/ ~/.claude/skills/
```

### 方式五：单独挑选

只要某个 Skill，把它整个文件夹（如 `.agents/skills/tdd/`）复制到 `~/.claude/skills/` 即可，21 个相互独立。

### 方式六：从 Agensi 市场获取

[Agensi](https://www.agensi.io/skills/devpipeline-skills) 是面向 SKILL.md 标准的技能市场，本包以免费档上架，页面上的 `Use this skill` 会给出接入你所用 Agent 的步骤。上架包不是另写的一份内容，而是由 `scripts/build-agensi.py` 从本仓库的 `.agents/skills/` 生成（21 个 Skill + 1 个根路由，扁平化成单层目录），内容与仓库同源，改了 Skill 重新构建即可发版。

### 其他客户端（Codex / Cursor / Gemini CLI / Copilot）

这类工具读仓库根的 `AGENTS.md`，不读 skills 目录。把 [`AGENTS.md`](AGENTS.md) 复制到你的项目根即可；它是用脚本从 `.agents/skills/` 生成的，改完 Skill 重新生成一次：

```bash
python scripts/build-agents-md.py
```

安装后重启会话，Agent 会根据当前任务自动匹配对应 Skill。目录名必须与 frontmatter 的 
ame` 一致，且 `SKILL.md` 只能位于 `.agents/skills/<name>/` 这一层——嵌套目录不会被发现。

## 快速上手

一次完整功能，按阶段顺序走：

1. **需求**：`interview-clarify` 先问清动机与成功标准 → `spec-write` 写可验收规格 → `task-breakdown` 拆小任务。
2. **编码**：`doc-first` 查官方文档 → `incremental-build` 一次一个薄切片 → `api-contract` 定接口 → `code-review` 合并前评审。
3. **测试**：`tdd` 先写失败测试 → `functional-verify` 逐条验收 → `security-check` 过安全检查。
4. **部署**：`ci-cd` 流水线门禁 → `container-deploy` 容器与 K8s 配置 → `observability` 加监控告警 → `git-workflow` 规范提交。
5. **排障**：`systematic-debug` 定位根因；基础设施问题走 `devops-troubleshoot`；故障兜底走 `error-recovery`。

## 与其他 Skill 集合的关系

| 类型 | 它们解决什么 | 和本仓库的关系 |
| --- | --- | --- |
| 官方文档处理类 Skill（PDF / 表格 / 幻灯片） | 让 Agent 会操作某种文件格式 | 互补。本包管"怎么推进一个研发任务"，不管"怎么解析 PDF" |
| 社区 awesome 列表 | 索引别人的 Skill，帮你找 | 互补。本包是可安装的内容，不是索引 |
| 通用提示词模板仓库 | 给一段话让模型表现更好 | 不同。提示词是一次性输入，本包是可被自动触发、可版本化、可被 CI 校验的文件 |
| 单一角色的 Skill（只做 TDD、只做 review） | 某一个动作做得更好 | 本包是这类的组合，并且强调阶段之间的衔接（规格 → 任务 → 切片 → 验收） |
| 纯规则 Skill | 告诉模型"该怎么做" | 本包的主体，只读 `SKILL.md` 即可生效，零依赖 |
| 单点提示词 / 规则集 | 覆盖一两个动作 | 本包额外提供机检（三个校验脚本 + CI）、闸门编排（S1–S7）、可运行示例与双平台发布，规则能随版本演进而不腐化 |
| 纯工具/脚本集合 | 给一段能跑的代码，不管流程埋在哪 | 不同。本包的两个脚本型 Skill 也是"规则先行"：`SKILL.md` 讲纪律与判定口径，脚本只负责把纪律执行到底，且带离线自测 |

一句话：**别人给你工具，这套给你流程**。工具解决单点动作，需求确认、结果验证与测试环节仍需要流程串联，本包在各阶段把这些环节显式落地。

## Skill 写法约定

遵循 [Agent Skills 规范](https://code.claude.com/docs/en/skills)：frontmatter 只允许 
ame`、`description`、`license`、`allowed-tools`、`compatibility`、`metadata` 六个字段。

```yaml
---
name: tdd                       # 与目录名一致，小写字母/数字/连字符
description: 做什么。当……时使用。不适用于……。   # ≤1024 字符，必须写清触发时机与边界
license: MIT
compatibility: Claude Code / Claude.ai / 通用 Agent Skills（SKILL.md）规范
metadata:
  stage: testing                # orchestration | requirement | coding | testing | deploy | troubleshooting
  version: 0.4.0
---
```

正文四段：何时触发 → 流程/原则 → 禁止 → 验证。保持简短（≤500 行），细节放 `references/`。

**带脚本的 Skill 额外约定**（目前有 `test-case-excel`、`case-ledger-sync`、`api-case-runner`）：

- 脚本放 `scripts/`，只用标准库或零依赖（Python 纯标准库、Node 无 npm 依赖），不许引入 `openpyxl` 这类要装的包；
- 必须自带 `tests/selftest.py`，离线可跑（自己造夹具、自己起桩服务），不依赖真实环境与 Excel；
- 凭据、域名、库连接一律走使用者的 `config/env.local.json`，仓库里只留 `*.example.json` 模板；
- `assets/` 放 JSON Schema 等契约文件，跨 Skill 的数据结构以 schema 为准，不靠口头约定。

两处改动都要跑校验：

```bash
python scripts/validate-skills.py   # 目录名、字段白名单、description 长度与边界说明
python scripts/check-manifests.py   # 插件清单字段与版本一致性
```

CI 会执行同样两项，外加 `examples/spring-boot-k8s` 的 `mvn test`。

## 目录结构

```
devpipeline-skills/
├── .claude-plugin/
│   ├── marketplace.json  # /plugin marketplace add 入口
│   └── plugin.json       # 插件清单
├── .github/
│   ├── workflows/ci.yml  # 校验 Skill + 跑示例测试
│   └── ISSUE_TEMPLATE/   # 新 Skill / 规则反馈模板
├── .agents/
│   └── skills/           # Skill 唯一主源，21 个 Skill 一层平铺（不能嵌套）
│       ├── interview-clarify/
│       ├── spec-write/
│       ├── code-review/
│       │   └── references/checklist.md        # P0/P1/P2 评审清单
│       ├── security-check/
│       │   └── references/owasp-spring.md     # OWASP Top 10 × Spring
│       ├── observability/
│       │   └── references/slo-alerting.md     # SLI/SLO 与告警分级
│       ├── test-case-excel/                  # 带脚本：标准用例台账生成
│       │   ├── scripts/gen_testcase_xlsx.py · verify_testcase_xlsx.py · smoke_test.py
│       │   ├── references/testcase-excel-standard.md
│       │   └── examples/cases.json · cases-multi-sheet.json · expected.xlsx
│       ├── case-ledger-sync/                  # 带脚本：台账读写
│       │   ├── scripts/read_cases.py · write_results.py
│       │   ├── references/sheet-detection.md · writeback.md
│       │   └── tests/selftest.py              # 自带夹具的离线自测
│       ├── api-case-runner/                   # 带脚本：接口自动映射与批量执行
│       │   ├── scripts/api_index.py · run_plan.mjs · call_api.mjs · auto_login.py
│       │   ├── references/mapping.md · auth.md
│       │   ├── assets/plan.schema.json · results.schema.json   # 两 Skill 的接缝契约
│       │   └── tests/selftest.py
│       └── ...
├── tools/
│   └── sync-skills.ps1   # 把 .agents/skills 链接给 .claude/skills、.cursor/skills
├── scripts/
│   ├── install.sh / install.ps1   # 批量安装，支持按阶段
│   ├── validate-skills.py         # 规范校验（CI 与 Action 共用）
│   ├── check-manifests.py         # 插件清单校验（支持 --root）
│   ├── build-agents-md.py         # 生成 AGENTS.md（支持 --root / --check）
│   ├── build-agensi.py            # 构建 Agensi 上架包 dist/agensi + zip
│   ├── agensi/SKILL.md            # 上架包根 SKILL.md 模板（英文合并版）
│   └── push-all.sh / .ps1         # 双平台推送
├── docs/
│   ├── standards.md      # 规范基线：外部标准对照、硬约束、四道 CI 关、闸门与路线
│   └── guide.md          # 使用指南：安装、各阶段用法、改造与 FAQ
├── assets/
│   ├── pipeline.svg      # 五阶段流水线示意图（README 使用）
│   ├── pipeline.png      # 同图 PNG 版，供不支持 SVG 的平台使用
│   └── badges/           # 本地徽章 SVG（GitHub / Gitee 均可显示）
├── examples/
│   ├── github-action/    # 外部仓库复用校验关的 workflow 模板
│   └── spring-boot-k8s/  # 可运行示例：订单导出，五阶段产物齐全
├── action.yml            # composite Action：结构 / 清单 / AGENTS.md 三关
├── AGENTS.md             # 生成物：给不认 skills 目录的客户端
├── README.md
├── README.en.md
├── CONTRIBUTING.md
├── CHANGELOG.md
├── SECURITY.md
└── LICENSE
```

## 贡献

欢迎补充新场景 Skill、修正规则、补 `references/` 清单。规范与流程见 [CONTRIBUTING.md](CONTRIBUTING.md)：先提 issue 说明真实场景，再提 PR；提交前跑两个校验脚本。

## 开源协议

[MIT](LICENSE)

---

## 联系与咨询

- 联系邮箱：[cxb_work@aliyun.com](mailto:cxb_work@aliyun.com)
- 可承接：软件定制、运维托管、生产问题排查
- 了解更多：[smallanorak.github.io](https://smallanorak.github.io/)
