# 我给 AI 编码助手写了一套「研发纪律」：19 个 Skill 覆盖需求到排障

> 副标题备选：
> - Agent 会写代码，但不会按流程交付——所以我做了这个 Skill 包
> - 从「一次改十个文件」到「一次一个切片」：用 Skill 约束 AI 的工程行为

上周让 AI 助手给订单模块加个导出功能。它很配合，一口气改了 12 个文件，顺手重构了两个我没让它碰的类，然后告诉我「已完成」。

我跑了一下：导出接口 500。再问它，它说「可能是编码问题」，又改了 3 个地方，还是 500。第三次它换了个思路，把异常 try-catch 掉，接口不报错了——导出的文件里少了一半数据。

这不是能力问题。模型写那段 CSV 拼接代码的能力，比大多数刚入行的同学强。它缺的是**流程纪律**：没人告诉它要先问清验收标准、要一次只改一个地方、要说「完成」之前必须拿出运行证据。

Prompt 解决不了这件事。Prompt 是一次性指令，写在聊天框里，换个会话就没了，也不会约束它「改之前先问」。所以我把它做成了 **Skill**——写进文件的、可复用、可被 Agent 按任务自动选中的作业规范。

开源地址：`github.com/smallanorak/devpipeline-skills`（Gitee 同步：`gitee.com/cxb-work/devpipeline-skills`）

---

## 一、问题的根因：不是不会写，是没人立规矩

把那次失败拆开看，四个环节都缺同一样东西：

| 环节 | 它做了什么 | 缺的是什么 |
| --- | --- | --- |
| 动手前 | 直接开工 | 没人要求它先问「导出给谁用、导哪些字段、多大数据量」 |
| 动手时 | 一次改 12 个文件 | 没人要求它切成可验证的小片 |
| 说完成时 | 「已完成」 | 没人要求它拿出测试或运行证据 |
| 出问题时 | 猜着改 | 没人要求它先复现、再定位、一次只改一个变量 |

这四条不是玄学，是任何一个靠谱工程师的肌肉记忆。问题是肌肉记忆没法通过一句「你要严谨一点」传递。

## 二、所以我把流程拆成了 19 个 Skill

五个阶段，每个阶段 3–4 个 Skill：

```
需求分析    interview-clarify / spec-write / task-breakdown
代码编码    doc-first / incremental-build / api-contract / code-review
功能测试    tdd / functional-verify / security-check
运维部署    ci-cd / container-deploy / observability / git-workflow
问题排查    systematic-debug / devops-troubleshoot / error-recovery
```

每个 Skill 就是一个文件夹，里面一个 `SKILL.md`，结构固定三段：

1. **何时触发**——什么情况下该用它
2. **流程/原则**——具体怎么做，带判断标准
3. **禁止事项**——明确不许干什么

头部还有一个 `description`，写清「什么时候用」和「不要用于什么」。这是 Agent 匹配的唯一依据——它决定了什么时候会自动想起这条规矩。

### 三条最有用的纪律

**第一条，来自 `tdd`：没有失败测试，不许写实现。**

> 1. **RED（红）**：先写一个描述期望行为的测试，运行确认它失败，且失败原因正确（不是编译错误）。
> 2. **GREEN（绿）**：写最少的实现代码让测试通过，不做多余设计。
> 3. **REFACTOR（重构）**：测试保持通过的前提下，清理重复、改善结构。

这条一上，AI 就再也没法「写完再说对不对」了。它必须先想清楚「怎么判断这件事做成了」，这本身就是需求澄清。

**第二条，来自 `incremental-build`：一次只动一片。**

> - **只动被要求的代码**：不删看不懂的注释、不清理无关模块、不顺手重构隔壁系统。
> - **不提前抽象**：出现第三次重复再考虑抽象，第一遍写直白代码。
> - **遇到需求矛盾**：停下来指出冲突，给出取舍，不要自行二选一。

「不顺手重构」这五个字，救了我好几次 review。AI 的默认行为是「看到不好的地方就想改」，改了就得一起测，一处错全盘崩。

**第三条，来自 `systematic-debug`：一次只改一个变量，失败三次强制复盘。**

> - **一次只改一个变量**，否则无法判断是哪处生效。
> - **失败三次触发复盘**：同一问题改了 3 次仍未解决，停下来重新审视假设与架构，而不是继续试。
> - **先恢复服务再根治**：线上故障先止血（回滚/降级），根因另开任务排查。

第三条是给我自己设的闸。人（和 AI）在连续失败时最容易做的事，就是同时改五个地方碰运气。

## 三、它不是「提示词模板」，差别在哪

有人会问：这不就是一堆 prompt 吗？三点不同：

**渐进式披露。** 主文件只放规则和判断标准，长清单拆到 `references/`。Agent 平时只读主文件（几十行），需要细节时再展开。全塞进一个 prompt，光 token 就吃掉半个上下文。

**可组合、可裁剪。** 只需要测试规范，就把 `tdd`、`functional-verify`、`security-check` 三个目录拷走，其余不装。团队觉得某条太严，改 `SKILL.md` 里那一段就行，不用改代码。

**可被自动选中。** 不用每次手动贴。你用自然语言说「这个需求我还没想清楚，你先问我」，`interview-clarify` 的触发条件命中，它自己就上来了。

## 四、我拿一个真项目验证了一遍

光说规则不算数。仓库里带了一个能跑的示例：`examples/spring-boot-k8s/`，Java 17 + Spring Boot 3.2.5，做的正是开头那个「订单导出」。

它按五个阶段各留了东西：

- **需求**：一份规格，8 条验收标准，每条标注对应哪个测试
- **任务**：11 条任务，10–30 分钟粒度，带完成判定
- **测试**：12 个用例，`mvn test` 全绿
- **部署**：多阶段 Dockerfile、4 份 K8s 清单、CI 配置

验证不是「编译通过就算」：

```bash
mvn test        # Tests run: 12, Failures: 0, Errors: 0
java -jar target/order-demo-0.1.0.jar
curl "http://localhost:8080/api/orders/export.csv?status=paid"
```

真实响应：`200`、`text/csv; charset=UTF-8`、21 行（1 表头 + 20 条已支付），首行 `SO202612010001,客户A,99.00,已支付,2026-12-01 09:00:00`，带 UTF-8 BOM——Excel 打开不乱码。

写这个示例时还撞上一个真 bug：`status=paid` 小写会被拒。按 `systematic-debug` 的流程走——先复现，看日志确认解析处大小写敏感，只改那一处，再补一条回归测试。没有去动 Controller，没有改异常出口，一次只改一个变量。

**一个不太体面的坦白**：示例里我没做鉴权。按 `security-check` 的要求，这件事不能藏——所以它写在规格的「风险与开放问题」和任务清单第 11 条里，标着未完成。工程上真实的状态，比漂亮的完成度更有用。

## 五、怎么装

```bash
git clone https://github.com/smallanorak/devpipeline-skills.git
cd devpipeline-skills
bash scripts/install.sh
```

Windows PowerShell：

```powershell
$target = "$env:USERPROFILE\.claude\skills"
Get-ChildItem skills -Directory | ForEach-Object {
  Get-ChildItem $_.FullName -Directory | ForEach-Object {
    Copy-Item $_.FullName -Destination $target -Recurse -Force
  }
}
```

装完重启会话。之后正常说话就行，不用记 Skill 名字。

## 六、最后

这套东西的价值不在文件本身，在于它把「靠谱工程师的判断」变成了可讨论、可修改的文本。你们团队那条「上线必须双人复核」「数据库变更必须留回滚脚本」的规矩，现在可以写成 20 行 SKILL.md，让 AI 一起遵守。

仓库：https://github.com/smallanorak/devpipeline-skills

如果它帮你少返工一次，点个 star 是最好反馈。觉得哪条不像你们团队的样子，提 issue 说清场景，我把它改成你们的。

---

*配套内容：`docs/guide.md` 使用指南、`docs/promotion.md` 发布话术、`examples/spring-boot-k8s/` 可运行示例。协议 MIT。*