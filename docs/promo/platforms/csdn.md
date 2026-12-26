# CSDN 稿｜devpipeline-skills（教程向）

标题：给 Claude Code 装上一条研发流水线：5 种安装方式、一个能跑的 Spring Boot + K8s 示例，和 6 个常见坑

摘要：手把手把 19 个研发流水线 Skill 装进 Claude Code / Cursor，跑通仓库自带的订单导出示例，并记录目录嵌套、name 不一致、链接失效等 6 个实际踩到的坑。

正文：

这篇是操作向的。目标：在一台干净的机器上，把开源项目 `devpipeline-skills`（19 个 Skill，覆盖需求分析到问题排查五阶段）装进你的编码 Agent，并跑通它自带的示例项目确认能用。

（图 1：五阶段流水线示意，仓库 `assets/pipeline.png`）

## 一、先确认前置条件

| 用途 | 需要 | 说明 |
| --- | --- | --- |
| 装 Skill、跑示例 | 无（纯文件） | 17 个 Skill 是纯规则，只读 `SKILL.md` 即生效 |
| 校验脚本 | Python ≥ 3.9 | 纯标准库，不用装第三方包 |
| 示例项目 | JDK 17 + Maven | 我本机是 Java 17.0.17 + Maven 3.8.1 |
| 台账/接口两个脚本型 Skill | Python ≥ 3.9，后者另需 Node ≥ 18 | 不用它们可以跳过 |

## 二、五种安装方式，按你的场景选

### 方式一：插件市场（Claude Code，最省事）

```
/plugin marketplace add smallanorak/devpipeline-skills
/plugin install devpipeline-skills@devpipeline-skills
```

装完重启会话。升级走 `/plugin update`，不用关心文件落在哪。

### 方式二：克隆 + 建链接（多客户端共用一份）

```bash
git clone https://github.com/smallanorak/devpipeline-skills.git
cd devpipeline-skills
pwsh tools/sync-skills.ps1
```

它会在仓库里生成 `.claude/skills`、`.cursor/skills`，指向主源 `.agents/skills`。Windows 建的是 junction，Linux/macOS 建符号链接。想看状态：

```bash
pwsh tools/sync-skills.ps1 -Status
```

想撤掉链接（不动主源）：

```bash
pwsh tools/sync-skills.ps1 -Remove
```

链接目录已在 `.gitignore` 里，换机器重跑一次即可，不会把链接提交进仓库。

### 方式三：安装脚本（复制到目标目录）

```bash
bash scripts/install.sh                     # 全部 → ~/.claude/skills
bash scripts/install.sh ~/my-skills         # 自定义目录
bash scripts/install.sh ~/my-skills testing # 只装测试阶段
```

Windows：

```powershell
pwsh scripts/install.ps1
pwsh scripts/install.ps1 -Target D:\my-skills -Stage deploy
```

### 方式四：手动复制

```bash
mkdir -p ~/.claude/skills
cp -r .agents/skills/*/ ~/.claude/skills/
```

### 方式五：只挑一个

19 个 Skill 互相独立。只要 TDD，就把 `.agents/skills/tdd/` 整个文件夹拷到 `~/.claude/skills/` 即可，不需要全装。

其他客户端（Codex / Cursor / Gemini CLI / Copilot）读仓库根的 `AGENTS.md`，把它复制到你的项目根就行；它是从主源生成的：

```bash
python scripts/build-agents-md.py
```

## 三、怎么确认真的装上了

三个动作，缺一个都可能是"装了个寂寞"：

1. 看目录：`ls ~/.claude/skills`（或你指定的目录）应当有 19 个文件夹，每个都有 `SKILL.md`。
2. 跑校验：

```bash
python scripts/validate-skills.py
python scripts/check-manifests.py
```

我本机的真实输出：

```
检查 19 个 Skill：0 个错误，0 个警告
manifest 校验通过
```

（图 2：两条校验脚本的真实输出）

3. 试触发：新起一个会话，提一个明确的需求，比如"给这个方法补一个失败测试再实现"。装好了，它会走 RED-GREEN-REFACTOR；没装好，它会直接给你实现代码。**这一步最容易被跳过，也最能说明问题。**

## 四、跑一遍示例，确认这套流程真能出东西

`examples/spring-boot-k8s/` 是个能跑的最小项目：Java 17 + Spring Boot 3.2.5 + K8s，用"订单导出 CSV"这一个需求把五个阶段各走了一遍，留下规格（8 条验收标准）、任务清单（11 条）、测试、Dockerfile、四份 K8s 清单和一份 CI 配置。

```bash
cd examples/spring-boot-k8s
mvn test
```

我本机执行结果：

```
Tests run: 7, Failures: 0, Errors: 0, Skipped: 0 -- in OrderExportApiTest
Tests run: 5, Failures: 0, Errors: 0, Skipped: 0 -- in OrderServiceTest
```

12 个用例，0 失败。（图 3：示例项目的测试报告）

起来试一下接口：

```bash
mvn spring-boot:run
curl -OJ "http://localhost:8080/api/orders/export.csv?status=PAID"
```

然后回头看两份文档，这里是整套东西的关键：

- `docs/specs/order-export.md`：8 条验收标准，每条都能落到一个用例上；
- `docs/tasks/order-export.md`：11 条任务，每条 10–30 分钟能做完。

（图 4：规格与任务清单的真实文件）

**先有规格和任务清单，再写代码**，这个顺序就是这套 Skill 想固化的东西。示例本身没多复杂，它的作用是给你一个"完成长什么样"的参照物。

## 五、6 个我实际踩到的坑

**1. 目录嵌套了，Skill 扫不到。**
把 Skill 按 `requirement/`、`coding/` 分层放，看起来整齐，但发现机制只扫一层。`SKILL.md` 必须在 `.agents/skills/<name>/SKILL.md` 这一层。阶段信息用 frontmatter 的 `metadata.stage` 表达，别用目录层级。

**2. 目录名和 frontmatter 的 `name` 不一致。**
文件夹叫 `test-driven`，`name` 写 `tdd`，校验脚本会报错。规范要求一致，改一个即可，但两处都要同步。

**3. 装完没重启会话。**
Skill 在会话初始化时加载。装完不重启，你会以为没生效，然后开始怀疑文件写错了。

**4. Windows 下用 bash 跑 `install.sh` 失败。**
Windows 上请走 `pwsh scripts/install.ps1`，或者走 `sync-skills.ps1` 建链接。`install.sh` 是给 Linux/macOS 与 Git Bash 用的。

**5. 把链接目录提交进了仓库。**
`sync-skills.ps1` 生成的 `.claude/skills`、`.cursor/skills` 已在 `.gitignore`。如果手工建链接，记得自己加，否则换机器 clone 下来是一堆坏链接。

**6. 以为装了 Skill 就不会翻车。**
这套东西是纪律，不是能力。它能让 Agent 按顺序做事、留下证据，但领域约束还得你给。第一次用建议先装三个：`interview-clarify`、`incremental-build`、`functional-verify`，跑两周再扩展。

## 六、边界

- 规则包，不提升模型自身能力；
- 只覆盖研发五阶段，不含产品设计、数据分析、UI/UX；
- 两个脚本型 Skill 有 Python / Node 版本要求，其余零依赖；
- 不替代 CI 平台、K8s、监控系统；
- MIT，无托管服务、无 SaaS 后台、无付费档。

## 七、地址

- GitHub：https://github.com/smallanorak/devpipeline-skills
- Gitee 镜像：https://gitee.com/cxb-work/devpipeline-skills
- 使用指南：仓库内 `docs/guide.md`；示例：`examples/spring-boot-k8s/`

按上面五步走完，正常 20 分钟内能装上并跑通示例。装的过程里如果踩到别的坑，欢迎在仓库提 Issue，我会把它补进这份清单。
