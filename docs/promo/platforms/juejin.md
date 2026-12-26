# 掘金稿｜devpipeline-skills（技术向：SKILL.md 的触发机制）

标题：19 个 SKILL.md 是怎么被 Agent 正确触发的：frontmatter 六字段、目录索引与"禁止"段设计

摘要：把研发流程写成 Skill 文件，难点不在写规则，在于让 Agent 在该用的时候用上。这篇拆开讲 Agent Skills 规范里真正影响触发的几个设计点，以及怎么用 CI 把规范钉住。

正文：

我开源了一套中文研发流水线 Skill 包 `devpipeline-skills`：19 个 Skill，覆盖需求分析、代码编码、功能测试、运维部署、问题排查五个阶段，MIT。

这篇不写"AI 多能写代码"，只讲一件工程问题：**一份 `SKILL.md` 要怎么写，Agent 才会在该用的时候用上、在边界外不乱用。**

（图 1：五阶段流水线示意，仓库 `assets/pipeline.png`）

## 一、frontmatter 只能有六个字段，这是好事

Agent Skills 规范里，YAML frontmatter 只允许这六个键：

```yaml
---
name: tdd
description: 测试驱动开发。当实现新功能或修 bug 时使用。……
license: MIT
compatibility: Claude Code / Claude.ai / 通用 Agent Skills（SKILL.md）规范
metadata:
  stage: testing
  version: 0.4.0
---
```

字段少不是限制，是可校验性的来源。多一个自定义键，就得考虑：这个客户端认不认？换个客户端会不会整个 Skill 加载失败？我的 CI 里 `scripts/validate-skills.py` 干的第一件事就是按白名单查键——多一个键直接报错。

`metadata` 是唯一的自由区，我在这里放 `stage`（五个阶段之一）和 `version`。`stage` 不是装饰，它让"按阶段安装"成为可能：

```bash
bash scripts/install.sh ~/my-skills testing   # 只装测试阶段那 5 个
```

## 二、`description` 是触发器，不是简介

这是最容易写错的一个字段。它决定 Agent 在什么任务上会想起你。

**反例**（名字式）：

```
description: 测试驱动开发
```

模型看到这段，只能靠"tdd"这个词猜。它猜不准，就干脆不用。

**正例**（仓库里的真实写法）：

```
description: 测试驱动开发。当实现新功能或修 bug 时使用。强制先写失败测试（RED），
再写最小实现让它通过（GREEN），最后重构（REFACTOR）。没有失败测试不许写实现代码。
不适用于一次性脚本、代码生成产物与纯样式调整。
```

有效描述由三段构成：

1. **做什么**——一句话说清产出物；
2. **当……时使用**——给出可直接匹配的任务信号（"实现新功能或修 bug"）；
3. **不适用于……**——划掉不该触发的相邻场景。

第三段最常被省略，也最关键。不写"不适用于"，你改一行 CSS，它也会来要求你先写失败测试。等价的坑还有：写"处理数据"这种大词，Agent 会在任何与数据沾边的任务上加载它，然后按半套规则做事。

规范给的硬约束是 ≤1024 字符。我的写法通常落在 200–400 字符：太短触发不准，太长重点被稀释。

## 三、目录就是索引：必须一层平铺

```
.agents/skills/
├── interview-clarify/SKILL.md
├── spec-write/SKILL.md
├── tdd/SKILL.md
├── api-case-runner/
│   ├── SKILL.md
│   ├── scripts/…
│   ├── assets/results.schema.json
│   └── tests/selftest.py
└── …（共 19 个）
```

两条硬规则：

- **目录名必须与 frontmatter 的 `name` 一致**（小写字母、数字、连字符）；
- **`SKILL.md` 必须位于 `.agents/skills/<name>/` 这一层，嵌套目录不会被发现。**

第二条是很多人踩的坑。按 `requirement/`、`coding/`、`testing/` 分三层放，结构上更"工程"，但发现机制是扫一层目录，子目录里的直接扫不到——Skill 装了等于没装。要表达阶段，用 `metadata.stage`，不要用目录层级。

（图 2：`.agents/skills` 下 19 个 Skill 一层平铺的真实目录）

## 四、正文四段：把"禁止"和"验证"写实

我的正文结构固定四段：**何时触发 → 流程/原则 → 禁止 → 验证**。

「禁止」段不是语气加强，是冲突消解。正向要求容易被执行成"最省事的合规版本"，禁止项才能把边界立住，比如：

- 一次只动一个切片，不顺手重构无关代码；
- 一次只改一个变量，连续失败三次强制回到假设层复盘；
- 拿不出运行证据的不算完成。

「验证」段要写成**可判定的动作**，而不是态度。`functional-verify` 里不是"请仔细验证"，而是"逐条对验收标准，异常与边界都要过，每条的运行输出要能贴出来"。

`tdd` 里的 RED 也做了同样的收紧：先写测试、运行、**确认失败原因是断言不通过而不是编译错误**。少了后半句，模型很容易交一个编译不过的"失败测试"来糊弄流程。

（图 3：某份 SKILL.md 的四段结构实拍）

## 五、一份源，多客户端：别拷副本

Claude Code 读 `.claude/skills`，Cursor 读 `.cursor/skills`，还有一批客户端读仓库根的 `AGENTS.md`。三种约定，如果各拷一份，改一次要同步三处，早晚漂移。

做法是只保留一份主源 `.agents/skills/`，其余全部指向它：

```powershell
pwsh tools/sync-skills.ps1           # 生成 .claude/skills、.cursor/skills
pwsh tools/sync-skills.ps1 -Status   # 只看现状
pwsh tools/sync-skills.ps1 -Remove   # 撤掉链接，不动主源
```

Windows 建 junction，Linux/macOS 建符号链接，脚本语义一致。链接目录写进 `.gitignore`，换机器重跑一次即可。

对读 `AGENTS.md` 的客户端（Codex / Cursor / Gemini CLI / Copilot），由一个脚本从同一份源生成合并文本：

```bash
python scripts/build-agents-md.py
```

生成物也进仓库，CI 会重新生成一次并比对——避免有人改了 Skill 忘了更新 `AGENTS.md`，导致两套客户端看到不同规则。

## 六、用 CI 把规范钉住

写规范容易，长期守住难。三项检查进 CI：

```bash
python scripts/validate-skills.py   # 目录名、字段白名单、description 长度与边界说明
python scripts/check-manifests.py   # 插件清单字段与版本一致性
cd examples/spring-boot-k8s && mvn -B test
```

本机刚跑的真实输出：

```
检查 19 个 Skill：0 个错误，0 个警告
manifest 校验通过
```

示例项目是"订单导出 CSV"，Java 17 + Spring Boot 3.2.5：

```
Tests run: 7, Failures: 0, Errors: 0, Skipped: 0 -- in OrderExportApiTest
Tests run: 5, Failures: 0, Errors: 0, Skipped: 0 -- in OrderServiceTest
```

第三项的意义是：**规范不只约束文档，还得有个真能跑的东西证明这套流程走得通。** 没有人会相信一份只有 Markdown 的方法论。

（图 4：校验与测试的真实终端输出）

顺便说插件清单。`.claude-plugin/marketplace.json` 让它可以一行装：

```
/plugin marketplace add smallanorak/devpipeline-skills
/plugin install devpipeline-skills@devpipeline-skills
```

清单里的 `"skills": ["./.agents/skills/"]` 指的就是主源目录，装出来仍是同一份 19 个 Skill，不存在"插件版和仓库版不一致"。

## 七、两个带脚本的 Skill，几条可抄的约束

其余 17 个是纯规则（零依赖），只有两个带可执行脚本。它们的工程约束我写进了规范，也值得单独说：

- **只用标准库**：Python 纯标准库、Node 无 npm 依赖。不许引入 `openpyxl` 这类要装的包——否则"装上就能用"变成"先配环境"。
- **必须能离线自测**：每个脚本 Skill 自带 `tests/selftest.py`，自己造夹具、自己起桩服务，不依赖真实 Excel 与真实环境。
- **凭据不进仓库**：域名、库连接走使用者的 `config/env.local.json`，仓库里只留 `*.example.json`。
- **跨 Skill 用 schema 定契约**：`api-case-runner` 产出、`case-ledger-sync` 消费的 `results.json`，字段以 `assets/results.schema.json` 为准，不靠口头约定。

`api-case-runner` 里有一条我认为很典型的设计：**用例到接口的映射由代码注解自动推导**，不接受人工指定 URL。它扫 Spring 的 `@RequestMapping` 家族建路由索引，再按用例文本匹配。一旦允许人填 URL，这套东西就退化成一次性脚本了。

## 八、边界

- 这是**规则包**，不提升模型能力。模型理解不了领域约束时，它会照字面执行，产出格式正确但内容不对的东西，仍需人复核。
- 只覆盖研发五阶段，不含产品设计、数据分析、UI/UX、算法选型。
- 两个脚本型 Skill 需要 Python ≥ 3.9，`api-case-runner` 另需 Node ≥ 18；其余零依赖。
- 不替代 CI 平台、K8s、监控系统，它让 Agent 按纪律去操作这些系统。
- 走 `AGENTS.md` 的客户端拿到的是合并文本，能力弱于原生 skills 目录。

## 九、拿去看

```
git clone https://github.com/smallanorak/devpipeline-skills.git
cd devpipeline-skills
pwsh tools/sync-skills.ps1
python scripts/validate-skills.py
```

仓库：https://github.com/smallanorak/devpipeline-skills（镜像 https://gitee.com/cxb-work/devpipeline-skills）

如果你也在写 Skill，欢迎把你那套 `description` 的写法发到 Issue 里对比——触发率这件事，多几份样本比一个人拍脑袋准。
