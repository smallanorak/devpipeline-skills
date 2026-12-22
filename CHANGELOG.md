# Changelog

本项目遵循 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/) 与语义化版本，提交信息遵循 Conventional Commits。

## [Unreleased]

### 新增

- `tools/sync-skills.ps1`：把 Skill 主源 `.agents/skills` 链接给 `.claude/skills`、`.cursor/skills`，支持 `-Status` 与 `-Remove`；Windows 用目录联接（无需管理员），Linux/macOS 用符号链接

### 变更

- Skill 主源迁到 `.agents/skills/`，仓库内只保留一份 Skill；`.claude/skills`、`.cursor/skills` 为脚本生成的链接目录，已加入 `.gitignore`
- `scripts/install.sh`、`scripts/install.ps1`、`scripts/validate-skills.py`、`scripts/build-agents-md.py` 改用新路径；`AGENTS.md` 重新生成
- 手动复制过旧 `skills/` 的，请重新执行安装脚本或 `tools/sync-skills.ps1`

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
- `docs/guide.md` 使用指南；`docs/promotion.md` 运营话术；`docs/article.md` 发布长文；`docs/short-post.md` 短文四版。
- `assets/pipeline.svg` 与 `pipeline.png`、`assets/badges/` 本地徽章（不依赖第三方图片服务，GitHub 与 Gitee 均可显示）。
- `.github/ISSUE_TEMPLATE/`：新增 Skill 与规则反馈模板。
- `scripts/push-all.sh` / `push-all.ps1`：同时推送 GitHub 与 Gitee。
