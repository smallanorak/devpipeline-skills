# Changelog

本项目遵循语义化版本与 Conventional Commits。

## [0.1.0] - 2026-12-11

### 新增

- 需求分析阶段：interview-clarify、spec-write、task-breakdown
- 代码编码阶段：incremental-build、doc-first、api-contract、code-review
- 功能测试阶段：tdd、functional-verify、security-check
- 运维部署阶段：ci-cd、container-deploy、observability、git-workflow
- 问题排查阶段：systematic-debug、devops-troubleshoot、error-recovery
- README、安装脚本、MIT 协议
- docs/guide.md 使用指南：安装方式、各阶段调用示例、按团队习惯改造、FAQ
- docs/promotion.md 运营推广话术：仓库 About 与 Topics、Release 文案、长文与短文案、发布节奏
- assets/pipeline.svg 五阶段流水线示意图，assets/badges/ 本地徽章 SVG（不依赖第三方图片服务，GitHub 与 Gitee 均可正常显示）
- README 增加「没装 Skill vs 装了 Skill」对比表，逐环节说明行为差异
- examples/spring-boot-k8s 可运行示例：订单导出功能，含规格（8 条验收标准）、任务清单（11 条）、12 个测试用例、Dockerfile、K8s 清单与 CI 配置
- scripts/push-all.sh 与 push-all.ps1：一条命令同时推送 GitHub 与 Gitee；使用指南补充双平台同步说明
- docs/article.md 发布长文：可直接发到掘金 / 知乎 / 公众号，含痛点、方案、三条核心纪律与实测验证
- docs/short-post.md 短文版：500 字故事型、技术群版、微博版、小红书版四种
- .github/ISSUE_TEMPLATE：新增场景 Skill 与规则反馈两种模板，降低贡献门槛
