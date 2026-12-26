# 知乎稿｜devpipeline-skills（问答体）

标题：AI 编程助手为什么总是"看起来写完了"却没真正交付？有什么办法让它按工程流程走？

摘要：不是模型不会写代码，是没人把"什么算完成"写成它能读到的东西。把研发流程写成 19 个可被自动触发的 SKILL.md，比反复调 prompt 更稳。

正文：

先说结论：**大部分"AI 写完了但其实没交付"的场景，不是模型能力问题，是流程纪律问题。**

模型很擅长写代码。它不擅长的是：知道在你的项目里"完成"到底意味着什么。而这件事模型自己是猜不出来的——你没写成文件，它就按概率补一个最像"完成"的样子给你：代码看起来跑得通、注释齐全、回复一句"已完成"。

我自己做后端十几年，用 AI 编码两年多，最后把这件事反过来做了一遍：**把一条成熟的研发流水线拆成 19 个可被 Agent 自动触发的 Skill，写成文件放进仓库。** 下面说说为什么这么做，以及它到底改变了什么。

## 一、四个我反复遇到的翻车现场

**1. 需求没问清就开工。**
"给订单加个导出"。它立刻开始写代码，不问给谁导出、导哪些字段、一次导多少行、要不要权限。等做完了你才发现：财务要的是含税金额，运营要的是按状态筛选，你要的是全量分页。返工三遍。

**2. 一次改 8–12 个文件。**
它顺手重构了两个你没让它碰的类，改了公共工具方法。跑起来 500，你面对一屏 diff，不知道是哪一处引起的。

**3. 说"已完成"，但没有运行证据。**
没跑过、没测过、没验证过异常分支。你问它"测了吗"，它说"逻辑上是通的"。

**4. 出 bug 靠猜。**
改一处，不行；再改一处，还不行；第五次改完好像好了——但到底是什么生效的，没人知道。下次同类问题再来一遍。

这四个场景的共同点，都不是"它不会写 CSV 拼接"或者"它不懂 Spring"，而是**它没有被要求按顺序做对每一步，并且每一步都留下可验证的痕迹**。

## 二、为什么调 prompt 治不了这个病

我试过很长时间的 prompt 工程，结论是：

- **一次性**。会话结束就没了，下个会话从零开始，它的"肌肉记忆"不累积。
- **不可版本化**。你改了哪条规矩、什么时候改的、为什么改，diff 里看不到。
- **不可校验**。写在 system prompt 里的三百字，没人能验证它是否真被遵守。
- **团队不一致**。你手里那套"神 prompt"，同事那边没有；就算给了，各自改一版之后又分叉了。

而文件不一样：文件能进 Git、能进 CI、能被 Review、能被复用。**把纪律从"对话里的临场约束"变成"仓库里的可执行文档"，性质就变了。**

## 三、做成了什么：五个阶段，19 个 Skill

我按一条真实流水线切分，每个阶段对应的 Skill 如下：

| 阶段 | Skill |
| --- | --- |
| 需求分析 | `interview-clarify` 需求澄清访谈、`spec-write` 规格说明书、`task-breakdown` 任务拆解 |
| 代码编码 | `incremental-build` 增量切片实现、`doc-first` 文档先行核对、`api-contract` 接口契约、`code-review` 代码评审 |
| 功能测试 | `tdd` 测试驱动、`functional-verify` 功能验收、`security-check` 发布前安全检查、`case-ledger-sync` 用例台账读写、`api-case-runner` 接口用例批量执行 |
| 运维部署 | `ci-cd` 持续集成交付、`container-deploy` 容器化与部署、`observability` 可观测性、`git-workflow` 版本控制规范 |
| 问题排查 | `systematic-debug` 系统化根因排查、`devops-troubleshoot` 基础设施排障、`error-recovery` 错误恢复兜底 |

（图 1：五阶段与 19 个 Skill 的对应关系，来自仓库 `assets/pipeline.png`）

每个 Skill 就是一个文件夹 + 一份 `SKILL.md`，正文固定四段：**何时触发 → 流程/原则 → 禁止 → 验证**。不写"你应该专业一点"这种话，写能判定的话，比如"没有失败测试不许写实现代码"。

## 四、几个真正起作用的设计

### 1. `description` 决定它会不会被触发

Agent Skills 规范里，`description` 不是简介，是**触发条件**。写成"测试驱动开发"这种名字式描述，模型很难判断什么时候该用；写成"做什么 + 当……时使用 + 不适用于……"，命中率完全不同。

举个仓库里的真实写法：

```
description: 测试驱动开发。当实现新功能或修 bug 时使用。强制先写失败测试（RED），
再写最小实现让它通过（GREEN），最后重构（REFACTOR）。没有失败测试不许写实现代码。
不适用于一次性脚本、代码生成产物与纯样式调整。
```

最后那句"不适用于……"很关键。不加，它会在你改个 CSS 的时候也来问你要失败测试。

### 2. "禁止"段比"应该"段有用

只写正向要求，模型会做"最省事的合规版本"。写上禁止项，边界才立得住：

- 一次只动一个切片，不顺手重构（`incremental-build`）
- 一次只改一个变量，失败三次强制回到假设层复盘（`systematic-debug`）
- 拿不出运行证据的不算完成（`functional-verify`）

### 3. 把"完成"定义成有证据

这条最有效。以前它说"已完成"，现在它得贴出：跑了哪条命令、输出是什么、哪条验收标准对应哪个用例。**没有证据，就没有完成。**

### 4. 一份源，多客户端共用

仓库里只有一个 Skill 主源 `.agents/skills/`，Claude Code 的 `.claude/skills`、Cursor 的 `.cursor/skills` 由脚本建链接指过去，不会出现"两边拷一份然后改漂移"。给读 `AGENTS.md` 的客户端（Codex / Cursor / Gemini CLI / Copilot），用脚本从同一份源生成。

（图 2：`.agents/skills` 下 19 个 Skill 一层平铺的真实目录结构）

### 5. CI 会验规范，不靠自觉

```
python scripts/validate-skills.py    # 目录名、字段白名单、description 长度与边界说明
python scripts/check-manifests.py    # 插件清单字段与版本一致性
```

我本机刚跑的真实输出：

```
检查 19 个 Skill：0 个错误，0 个警告
manifest 校验通过
```

（图 3：两条校验脚本的真实终端输出）

写规范容易，长期守住规范难。有 CI 就不一样了——加 Skill 的人必须过这两道。

## 五、它到底能不能落地？拿示例验证

仓库里放了一个**能跑的最小项目**：`examples/spring-boot-k8s/`，Java 17 + Spring Boot 3.2.5 + K8s，用"订单导出 CSV"这一个需求把五个阶段走了一遍，留下：8 条可验收标准的规格文档、11 条任务清单、可追溯的测试、Dockerfile、四份 K8s 清单、一份 CI 配置。

我本机实际执行 `mvn -B test`：

```
Tests run: 7, Failures: 0, Errors: 0, Skipped: 0 -- in OrderExportApiTest
Tests run: 5, Failures: 0, Errors: 0, Skipped: 0 -- in OrderServiceTest
```

（图 4：示例项目 12 个用例全绿的真实测试报告）

12 个用例，0 失败。重点不在"12 个"这个数字，重点在**每条验收标准都能找到对应测试**——这是"完成有证据"的具体样子。

（图 5：`docs/specs/order-export.md` 与 `docs/tasks/order-export.md` 的真实文件结构，规格先于代码）

## 六、边界：它做不到什么（这段比上面都重要）

不想把它说成万能药，几个明确的边界：

1. **规则不能弥补模型能力。** 模型理解不了你的领域约束时，它会照字面执行规则，产出"格式正确但内容不对"的东西。人仍然要复核。
2. **只覆盖研发流水线五阶段。** 不含产品设计、数据分析、UI/UX、算法选型。
3. **两个带脚本的 Skill 有运行时要求。** `case-ledger-sync`、`api-case-runner` 需要 Python ≥ 3.9，后者还要 Node ≥ 18。其余 17 个是纯规则，零依赖。
4. **不替代 CI 平台、监控系统、K8s。** 它做的是让 Agent 按纪律去操作这些系统，而不是把系统换掉。
5. **多客户端能力有差别。** 原生读 skills 目录的客户端体验最完整；走 `AGENTS.md` 的客户端只能拿到合并后的一份规则文本。
6. **它是一套纪律，不是一个产品。** MIT，无托管服务、无 SaaS 后台、无付费档。

## 七、怎么用起来

最快是插件方式（Claude Code）：

```
/plugin marketplace add smallanorak/devpipeline-skills
/plugin install devpipeline-skills@devpipeline-skills
```

不用插件就克隆下来建链接：

```bash
git clone https://github.com/smallanorak/devpipeline-skills.git
cd devpipeline-skills
pwsh tools/sync-skills.ps1
```

也可以 `bash scripts/install.sh` 复制到 `~/.claude/skills/`，或者只挑一个 Skill 文件夹拷走——19 个互相独立，不需要全装。

**我的建议是先装三个**：`interview-clarify`（先问清）、`incremental-build`（一次动一片）、`functional-verify`（完成要有证据）。这三个覆盖了最常见的翻车原因，先跑两周，再决定要不要补测试与部署那一段。

仓库：https://github.com/smallanorak/devpipeline-skills
镜像：https://gitee.com/cxb-work/devpipeline-skills
可运行示例：`examples/spring-boot-k8s/`（`mvn test` 直接跑）

如果这套流程对你有用，欢迎点个 Star；规则里哪条不合你的场景，也欢迎提 Issue 一起改——这套东西的价值本来就在于被不同团队改出自己的版本。
