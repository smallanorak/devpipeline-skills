# 运营推广话术（GitHub / Gitee 首发）

本文件是发布时可直接复制使用的话术库：仓库 About、Release 文案、各平台发帖内容、发布节奏与运营动作。按需裁剪，不要一次全平台同文群发。

---

## 一、一句话定位（所有场合的基础句）

> 把一条成熟的研发流水线写成 19 个 Agent Skill：需求澄清 → 规格 → 拆任务 → 增量编码 → TDD → 验收 → 安全检查 → CI/CD → 容器部署 → 监控 → 系统化排障。

短版（适合标题、签名档）：

> 中文全栈研发流水线 Skill 包，19 个 Skill 覆盖从需求到排障。

## 二、GitHub 仓库信息

**About / description（≤160 字，直接填）**

> 中文全栈研发流水线 Skill 包｜19 个 Skill 覆盖需求分析、代码编码、功能测试、运维部署、问题排查，遵循 SKILL.md 标准，支持 Claude Code 等 Agent 直接加载。

**Topics（标签，决定能被搜到）**

```
claude-code  claude-skills  agent-skills  ai-coding  ai-agents  skill-md
sdlc  devops  tdd  code-review  kubernetes  java  spring-boot  chinese
prompt-engineering  developer-tools
```

**首屏三行（README 顶部建议）**

```
**19 个 Skill，把 Agent 从「会写代码」拉到「按工程纪律交付」。**
需求 → 编码 → 测试 → 部署 → 排障，每个阶段都有明确触发条件和禁止事项。
中文优先，Java 后端 / 微服务 / K8s 场景有针对性示例。
```

## 三、Release 文案

**最新（v0.4.0，可直接用于下次发版）**

```
## v0.4.0 参考资料与跨客户端

- code-review / security-check / observability 各补一份 references 清单：
  P0/P1/P2 评审清单、OWASP Top 10 × Spring 检查项、SLI/SLO 与告警四级分档
- 生成 AGENTS.md：Codex / Cursor / Gemini CLI / Copilot 也能用，CI 校验生成物同步
- 英文版 README
- 安装支持插件市场：/plugin marketplace add smallanorak/devpipeline-skills

完整变更见 CHANGELOG。
```

**首个版本（v0.1.0，留着当历史）**

```
五阶段 19 个 Skill：
- 需求分析：interview-clarify / spec-write / task-breakdown
- 代码编码：incremental-build / doc-first / api-contract / code-review
- 功能测试：tdd / functional-verify / security-check
- 运维部署：ci-cd / container-deploy / observability / git-workflow
- 问题排查：systematic-debug / devops-troubleshoot / error-recovery
安装：bash scripts/install.sh
```

## 四、仓库现状（对外可以硬说的事实）

这些是能查证的数字，比"提升效率 30%"之类更有说服力：

- 19 个 Skill，5 个阶段，全部符合 Agent Skills 六字段规范
- 一条命令安装：`/plugin marketplace add smallanorak/devpipeline-skills`
- CI 每次提交跑：规范校验 + 插件清单校验 + 示例项目 12 个测试
- 可运行示例：Java 17 + Spring Boot 3.2.5 + K8s，规格 8 条验收标准、任务 11 条
- 已发版 3 次（v0.1.0 → v0.4.0），GitHub 与 Gitee 同步
- 三份 references 清单（评审 / 安全 / 可观测性），逐条可勾选

**Gitee 侧需要手动补的两处**（API 不支持）：

1. 仓库首页右侧「简介」卡片 → 编辑 → 填标签（如 `ai`、`claude`、`devops`、`java`、`spring-boot`）
2. 「管理 → 基本信息」→ 语言改 Markdown 或 Java（现在自动识别为 Shell 100%，看着像脚本工具）；主页填 GitHub 地址

## 五、长文（掘金 / 知乎 / 公众号）

**正文已写好：[article.md](article.md)**，约 2500 字，按下面的结构成文，可直接复制到编辑器。

短版（500 字 / 群发 / 微博 / 小红书）见 [short-post.md](short-post.md)，共 4 个版本，按平台取用。

发布时注意两点：
- 首图用 `assets/pipeline.png`（掘金不支持 SVG，用 PNG 版）；
- 文中的代码片段用编辑器代码块重新包一次，不要整段当正文粘贴。

**标题备选**

1. 我给 AI 编码助手写了一套「研发纪律」：19 个 Skill 覆盖需求到排障
2. Agent 会写代码，但不会按流程交付——所以我做了这个 Skill 包
3. 从「一次改十个文件」到「一次一个切片」：用 Skill 约束 AI 的工程行为

**结构（1500–2500 字最合适）**

1. **痛点开场**（真实场景）：让 AI 加个导出功能，它一次改了 12 个文件、没问验收标准、跑不通还说自己完成了。
2. **根因**：模型不缺编码能力，缺的是流程纪律——没人告诉它「先问清需求」「先写失败测试」「改三次没解决要停下来复盘」。
3. **方案**：SKILL.md 是什么、为什么按阶段拆、为什么用「何时触发 + 流程 + 禁止事项」三段式。
4. **逐阶段展示**：每阶段贴 1 个 Skill 的核心片段（挑最有说服力的，比如 TDD 的「没有失败测试不许写实现」、排障的「一次只改一个变量，三次失败触发架构复盘」）。
5. **实测对比**：同一需求，装 Skill 前后 Agent 行为差异（列 3 条具体差异）。
6. **安装与使用**：三行命令 + 一段真实对话。
7. **结尾**：仓库链接 + 邀请场景补充 + 求 star。

**结尾 CTA 写法**

> 仓库在 GitHub（链接见评论/文末），这套东西如果对你有用，欢迎点个 Star；你所在团队如果有更硬的工程规矩（比如灰度发布审批、数据库变更双人复核），欢迎提 Issue 说清场景，一起补成 Skill。

## 六、短文案

**V2EX（技术区，语气务实）**

> 标题：把自己团队的研发流程写成了 19 个 Claude Skill，开源了
>
> 一直觉得 AI 编码的问题是「能力够、纪律不够」：不问需求就动手、一次大改没法回滚、写完不测就交付。所以把研发流程拆成 19 个 Skill（需求澄清、规格、拆任务、增量编码、TDD、验收、安全检查、CI/CD、容器部署、可观测性、系统化排障），每个都写清「何时触发、怎么做、禁止什么」。
>
> 结构是标准 SKILL.md，复制到 ~/.claude/skills 就能用。中文优先，Java 后端 + K8s 场景有具体例子。MIT。
>
> 仓库：<链接>
> 想问下大家团队里还有哪些「不成文但必须遵守」的规矩，适合写成 Skill 的？

**即刻 / 朋友圈（口语、短）**

> 花了一晚上把研发流程写成了 19 个 Agent Skill：需求先问清再动手、一次只改一个切片、先写失败测试、上线前过安全检查、排障时一次只改一个变量。
>
> 说白了就是把「靠谱工程师的肌肉记忆」写成文件，让 AI 照着做。
>
> 开源了，觉得有帮助欢迎点个 Star ⭐ <链接>，感谢关注

**技术群 / 微信群（一句话 + 链接）**

> 开源了个中文研发流水线 Skill 包，19 个 Skill 覆盖需求→编码→测试→部署→排障，复制到 ~/.claude/skills 即用，MIT。<链接> 有想补的场景直接提 issue。

**X / Twitter（英文，面向国际受众）**

> Shipped `devpipeline-skills`: 19 agent skills encoding a real engineering pipeline — clarify → spec → breakdown → incremental build → TDD → verify → security → CI/CD → deploy → observability → systematic debugging.
>
> Plain SKILL.md files, drop into `~/.claude/skills`. MIT. Feedback welcome.
> <链接>

**Reddit r/ClaudeAI（英文，别硬广，先讲问题）**

> Title: I turned our team's SDLC into 19 SKILL.md files — here's what changed in agent behavior
>
> Body: The problem wasn't code quality, it was process discipline... (讲三点行为变化) ... Repo: <链接>. Happy to hear which internal rules you'd want encoded as skills.

## 七、Gitee 侧

- 仓库简介：`中文全栈研发流水线 Skill 包：19 个 Skill 覆盖需求分析、编码、测试、部署、排障`
- 标签：`AI` `Claude` `Agent` `研发效能` `DevOps` `Java`
- 国内用户更习惯先看中文 README，Gitee 的「开源中国」动态可以直接同步 Release 文案。
- 不要指望 Gitee 的仓库镜像：实测双向同步不可靠（曾是私有仓库问题的来源），统一用 `scripts/push-all.sh` 双推。

## 八、发布节奏

| 时间 | 动作 |
| --- | --- |
| 发布当天 | 先发 GitHub（带 Topics + Release），1 小时后发 Gitee，再发 V2EX / 掘金 |
| 第 1 天 | 回复所有评论和 issue，24 小时内响应是冷启动关键 |
| 第 2–3 天 | 发即刻/朋友圈短文案，转到 3–5 个技术群 |
| 第 1 周 | 补一个 Spring Boot + K8s 完整实战示例（文章 + 仓库 example 目录），再发一篇「实测对比」 |
| 第 2 周 | 发英文版到 X / Reddit；整理 issue 里的高频场景，做 v0.2 |
| 第 1 月 | 写「19 个 Skill 逐个拆解」系列，每篇带一个 Skill 全文，持续导流 |

## 九、运营小技巧

- **About 里别只写「中文」**：同时带上 `claude-skills`、`agent-skills` 这类被搜索的词，否则搜不到。
- **README 前 10 行决定 star**：放一行定位 + 一张阶段流程图 + 一行安装命令，别铺垫。
- **每个 Skill 标题用英文名 + 中文说明**，方便中文用户搜、也方便国际用户认。
- **issue 模板**：提供「新增场景 Skill」模板（场景描述 / 触发条件 / 期望行为 / 禁止事项），降低贡献门槛。
- **不要刷 star**：短时间大量 star 会触发风控，稳定增长才有推荐权重。
- **数据观察**：首周看 GitHub Traffic（views/clones）判断渠道效果，哪个平台带来 clone 就加大投入。

## 十、可直接复用的「求 star」句式（不油腻版）

> 如果这套流程帮你少返工一次，欢迎点个 Star，这就是我们收到的鼓励。
>
> 觉得哪条规矩和你们团队不太一样，也欢迎提 Issue 一起打磨。