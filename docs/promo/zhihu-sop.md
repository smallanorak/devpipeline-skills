# devpipeline-skills 站外推广约束（SOP）

本文件约束本项目在知乎、掘金、简书、CSDN、今日头条、百家号等平台的推广稿写法与发布动作，避免同题重复与口径漂移。

## 一、定位口径（所有稿件不得偏离）

- 一句话：把一条成熟的研发流水线写成 19 个 Agent Skill，覆盖需求分析 → 代码编码 → 功能测试 → 运维部署 → 问题排查五个阶段。
- 它给的是**流程与纪律**，不是模型能力，也不是代码生成器。
- 主体是纯规则 Skill（只读 `SKILL.md` 即生效，零依赖）；`case-ledger-sync`、`api-case-runner` 两个额外带脚本，需要 Python ≥ 3.9，后者另需 Node ≥ 18。
- 协议 MIT，无托管服务、无 SaaS 后台、无付费档。

## 二、必写内容（每篇都要有）

1. 仓库地址：`https://github.com/smallanorak/devpipeline-skills`（镜像 `https://gitee.com/cxb-work/devpipeline-skills`）。
2. 上手入口：插件市场两行命令，或 `git clone` + `pwsh tools/sync-skills.ps1`，或 `bash scripts/install.sh`。
3. 边界（至少三条）：规则不弥补模型能力、只覆盖研发五阶段、脚本型 Skill 有运行时要求、不替代 CI/监控/K8s 本身。
4. 可复现证据：`检查 19 个 Skill：0 个错误，0 个警告`、`manifest 校验通过`、示例项目 `Tests run: 7 + 5 = 12, Failures: 0`。引用时必须与仓库当前状态一致，不得编造新的数字。

## 三、选题分散（同一问题/同一角度只写一次）

| 平台 | 角度 | 不允许重复的点 |
| --- | --- | --- |
| 知乎 | 问答：为什么 AI 总是"看起来写完了" | 不写安装教程细节 |
| 掘金 | 技术原理：SKILL.md 如何被正确触发 | 不写"AI 翻车故事" |
| CSDN | 教程：安装、验证、跑示例、踩坑 | 不写规范设计动机 |
| 简书 | 叙事：从被"已完成"坑到写成文件 | 不写字段与 CI 细节 |
| 今日头条 | 大众/管理向：为什么快反而更乱 | 不含外链与命令 |
| 百家号 | 观点/选型：上 AI 编码先定四条规矩 | 不含外链与命令 |

## 四、截图与图注规范

本项目是 CLI / 文件型项目，没有 Web 界面，**不使用界面截图**，改用三类真实素材，每张都要有图注：

1. 仓库自带示意图 `assets/pipeline.png`（五阶段流水线）。
2. 终端实拍：`python scripts/validate-skills.py`、`python scripts/check-manifests.py`、`mvn -B test` 的真实输出。
3. 文件实拍：`.agents/skills` 目录结构、某个 `SKILL.md` 的 frontmatter 四段结构、示例项目 `docs/specs` 与 `docs/tasks`。

知乎稿图位不少于 5 张；头条、百家号各 1–2 张（示意图 + 一张终端实拍），其余平台 3–4 张。

## 五、平台硬规则

- 今日头条、百家号：正文与外链一律不出现，改为"GitHub 搜 devpipeline-skills"；标题 ≤ 30 字（头条）。
- 简书：不渲染 Markdown，发布前必须做纯文本化（去 `#`、`**`，列表改「· 」）。
- CSDN：代码块保留语言标注，命令与输出分开写；标签只用平台已有标签。
- 掘金：技术文，分类选「后端」或「开发工具」，标签上限按账号等级。
- 知乎：问答体，先给结论再展开；不在同一问题下重复作答。

## 六、发布纪律

- 先落盘到 `docs/promo/platforms/<platform>.md`，人审后再发；未经确认不发布。
- 发布后把标题、链接、状态回填 `docs/promo/platforms/published.md`，并提交推送双远端。
- CTA 口径：礼貌感谢，不用"赶紧""必须""你应该"这类命令式表述。
