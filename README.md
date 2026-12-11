# devpipeline-skills

<p>
  <img src="assets/badges/license-mit.svg" alt="License: MIT">
  <img src="assets/badges/skills-17.svg" alt="17 Skills">
  <img src="assets/badges/stages-5.svg" alt="5 Stages">
  <img src="assets/badges/lang-zh.svg" alt="中文">
  <img src="assets/badges/prs-welcome.svg" alt="PRs Welcome">
</p>

中文全栈研发流水线 Skill 包：覆盖**需求分析 → 代码编码 → 功能测试 → 运维部署 → 问题排查**五个阶段的一套 Claude Code / Agent 可直接加载的标准 Skill 集合。

每个 Skill 是一个独立文件夹，内含标准 `SKILL.md`（frontmatter + 触发时机 + 流程 + 禁止事项），可直接复制到 `~/.claude/skills/`，也可通过安装脚本批量安装。

> 面向中文开发者，尤其适合 Java 后端 / 微服务 / K8s 容器化场景；规则与工程实践通用，不限语言。

![五阶段研发流水线](assets/pipeline.svg)

文档入口：[使用指南](docs/guide.md) ｜ [发布长文](docs/article.md) ｜ [运营与推广话术](docs/promotion.md) ｜ [更新日志](CHANGELOG.md)

---

## 这套包解决什么问题

多数 Agent 在"能写代码"和"按工程纪律完整交付"之间有落差：需求没问清就写、一次大改难回滚、写完不测就交、上线不管监控、排障靠猜。本包把一条成熟研发流水线拆成 17 个可被 Agent 按需触发的 Skill，让模型在每个阶段按固定纪律工作，而不是临场发挥。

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

| 阶段 | 目录 | Skill |
| --- | --- | --- |
| 需求分析 | `skills/01-requirement` | `interview-clarify` 需求澄清访谈、`spec-write` 规格说明书、`task-breakdown` 任务拆解 |
| 代码编码 | `skills/02-coding` | `incremental-build` 增量切片实现、`doc-first` 文档先行核对、`api-contract` 接口契约设计、`code-review` 代码评审 |
| 功能测试 | `skills/03-testing` | `tdd` 测试驱动开发、`functional-verify` 功能验收验证、`security-check` 发布前安全检查 |
| 运维部署 | `skills/04-deploy` | `ci-cd` 持续集成交付、`container-deploy` 容器化与部署、`observability` 可观测性监控、`git-workflow` 版本控制规范 |
| 问题排查 | `skills/05-troubleshooting` | `systematic-debug` 系统化根因排查、`devops-troubleshoot` 基础设施故障排查、`error-recovery` 错误恢复兜底 |

## 可运行示例

[`examples/spring-boot-k8s/`](examples/spring-boot-k8s/) 是一个能跑起来的最小项目（Java 17 + Spring Boot 3.2.5 + K8s），用「订单导出 CSV」这个具体需求把五个阶段各走了一遍：

```bash
cd examples/spring-boot-k8s
mvn test          # 12 个用例，全部通过
mvn spring-boot:run
curl -OJ "http://localhost:8080/api/orders/export.csv?status=PAID"
```

里面有规格文档（8 条验收标准）、任务清单（11 条）、可追溯的测试、Dockerfile、四份 K8s 清单和一份 CI 配置——想看这套 Skill 落到真实代码长什么样，看这个目录最直接。

## 安装

### 方式一：复制到本地 Skills 目录

```bash
# 克隆仓库
git clone https://github.com/<你的用户名>/devpipeline-skills.git
cd devpipeline-skills

# 把全部 Skill 复制到 Claude Code 的 skills 目录
mkdir -p ~/.claude/skills
cp -r skills/*/*/ ~/.claude/skills/
```

### 方式二：运行安装脚本

```bash
bash scripts/install.sh            # 安装到 ~/.claude/skills
bash scripts/install.sh ~/my-skills # 安装到自定义目录
```

### 方式三：单独挑选

只需要某个阶段时，把对应 `<skill-name>/` 整个文件夹复制到 `~/.claude/skills/` 即可，每个 Skill 相互独立。

安装后在 Claude Code 中重启会话，Agent 会根据当前任务自动匹配对应 Skill 的规则。

## 快速上手

一次完整功能，按阶段顺序走：

1. **需求**：`interview-clarify` 先问清动机与成功标准 → `spec-write` 写可验收规格 → `task-breakdown` 拆小任务。
2. **编码**：`doc-first` 查官方文档 → `incremental-build` 一次一个薄切片 → `api-contract` 定接口 → `code-review` 合并前评审。
3. **测试**：`tdd` 先写失败测试 → `functional-verify` 逐条验收 → `security-check` 过安全检查。
4. **部署**：`ci-cd` 流水线门禁 → `container-deploy` 容器与 K8s 配置 → `observability` 加监控告警 → `git-workflow` 规范提交。
5. **排障**：`systematic-debug` 定位根因；基础设施问题走 `devops-troubleshoot`；故障兜底走 `error-recovery`。

## Skill 写法约定

- 每个 Skill 目录含一个 `SKILL.md`，顶部 YAML frontmatter 必填 `name`（小写连字符）和 `description`（含"何时触发"与"不要用于"）。
- 正文分：何时触发、流程/原则、禁止事项，保持简短，详细清单可放 `references/`。
- 遵循渐进式披露：主文件给规则，细节按需引用。

## 目录结构

```
devpipeline-skills/
├── skills/
│   ├── 01-requirement/
│   ├── 02-coding/
│   ├── 03-testing/
│   ├── 04-deploy/
│   └── 05-troubleshooting/
├── scripts/
│   └── install.sh
├── docs/
│   ├── guide.md          # 使用指南：安装、各阶段用法、改造与 FAQ
│   ├── article.md        # 发布长文：可直接发到掘金 / 知乎 / 公众号
│   └── promotion.md      # 运营推广话术：About、Release、各平台文案
├── assets/
│   ├── pipeline.svg      # 五阶段流水线示意图（README 使用）
│   ├── pipeline.png      # 同图 PNG 版，供不支持 SVG 的平台（掘金/知乎等）使用
│   └── badges/           # 本地徽章 SVG（GitHub / Gitee 均可显示）
├── examples/
│   └── spring-boot-k8s/  # 可运行示例：订单导出，五阶段产物齐全
├── README.md
├── CHANGELOG.md
└── LICENSE
```

## 贡献

欢迎补充新场景 Skill、修正规则、补 `references/` 清单。新增 Skill 请遵守上面的写法约定，并在本 README 的阶段总览表里登记。提 issue 讨论方向，提 PR 贡献内容。

## 开源协议

[MIT](LICENSE)
