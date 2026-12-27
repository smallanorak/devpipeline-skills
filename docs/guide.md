# 使用指南

本文件说明 devpipeline-skills 的完整用法：装到哪里、在哪个阶段用哪个 Skill、怎么按团队习惯改造、以及常见问题。

## 1. 它是什么

一套按研发流水线组织的 Agent Skill 集合。每个 Skill 是一个文件夹，里面只有一个 `SKILL.md`，用「何时触发 / 流程 / 禁止事项」三段式描述某个工程动作该怎么做。Agent（Claude Code、Cursor、其他支持 SKILL.md 的客户端）在工作时按任务自动匹配对应规则，把「随手发挥」约束成「按纪律执行」。

## 2. 安装

### 插件方式（Claude Code）

```
/plugin marketplace add smallanorak/devpipeline-skills
/plugin install devpipeline-skills@devpipeline-skills
```

升级走 `/plugin update`，不需要手动管理目录。

### 链接方式（多 Agent 共用一份，推荐本地开发）

```powershell
git clone https://github.com/<用户>/devpipeline-skills.git
cd devpipeline-skills
pwsh tools/sync-skills.ps1           # .claude/skills、.cursor/skills 链接到 .agents/skills
pwsh tools/sync-skills.ps1 -Status   # 查看现状
pwsh tools/sync-skills.ps1 -Remove   # 删除链接，主源保留
```

Skill 只有一份，在 `.agents/skills/`。链接目录已写进 `.gitignore`，不参与提交；Windows 上建的是目录联接（junction），不需要管理员权限，Linux/macOS 建符号链接。

### 脚本方式（最通用）

```bash
git clone https://github.com/<用户>/devpipeline-skills.git
cd devpipeline-skills
bash scripts/install.sh                     # 全部 → ~/.claude/skills
bash scripts/install.sh /path/to/dir        # 自定义目录
bash scripts/install.sh /path/to/dir testing # 只装某个阶段
```

Windows PowerShell：

```powershell
git clone https://github.com/<用户>/devpipeline-skills.git
cd devpipeline-skills
pwsh scripts/install.ps1
pwsh scripts/install.ps1 -Target D:\my-skills -Stage deploy
```

### 只装一个阶段

只需要测试规范，就 `bash scripts/install.sh ~/.claude/skills testing`，只装测试阶段三个 Skill。

### 不是 Claude Code（Codex / Cursor / Gemini CLI / Copilot）

这些工具读仓库根或项目根的 `AGENTS.md`，不扫 skill 目录。仓库已经生成好一份，直接复制到你的项目根即可：

```bash
cp AGENTS.md /path/to/your/project/AGENTS.md
```

如果内容有改动（你改了某个 Skill），重新生成：

```bash
python scripts/build-agents-md.py
```

它会把 20 个 Skill 按「需求 → 编码 → 测试 → 部署 → 排障」合成单文件，`references/` 链接自动改写为仓库内路径。CI 会检查生成物与 `.agents/skills/` 是否一致，忘了重跑会直接红。

## 3. 各阶段怎么用

| 阶段 | 先用 | 再用 | 收尾 |
| --- | --- | --- | --- |
| 需求分析 | `interview-clarify` | `spec-write` | `task-breakdown` |
| 代码编码 | `doc-first` | `incremental-build`、`api-contract` | `code-review` |
| 功能测试 | `tdd` | `functional-verify`、`test-case-excel`、`case-ledger-sync` + `api-case-runner` | `security-check` |
| 运维部署 | `ci-cd` | `container-deploy`、`observability` | `git-workflow` |
| 问题排查 | `systematic-debug` | `devops-troubleshoot` | `error-recovery` |

### 典型对话怎么开口

- 「这个需求我还没想清楚，你先问我」→ 触发 `interview-clarify`。
- 「按这个规格拆任务」→ 触发 `task-breakdown`。
- 「开始实现第一个任务」→ 触发 `incremental-build` + `tdd`。
- 「提交前帮我评审一下」→ 触发 `code-review`。
- 「上线前过一遍安全检查」→ 触发 `security-check`。
- 「Pod 一直重启，帮我看看」→ 触发 `devops-troubleshoot`。
- 「这个 bug 改三次还没好」→ 触发 `systematic-debug` 的复盘分支。
- 「把这批用例在 UAT 跑一遍」→ 触发 `api-case-runner`（自动找接口 + 批量执行），结果交 `case-ledger-sync` 回写台账。

### 用 Excel 台账跑接口用例（两个脚本型 Skill）

这是唯一需要装运行时的一对 Skill：`case-ledger-sync` 要 Python ≥ 3.9（纯标准库），`api-case-runner` 再加 Node ≥ 18。

```bash
# 1) 读台账，先确认跳过的是封面/统计页而不是真用例
python .agents/skills/case-ledger-sync/scripts/read_cases.py 用例.xlsx --strict

# 2) 建路由索引（换分支后重扫）
python .agents/skills/api-case-runner/scripts/api_index.py --repo /path/to/backend --out-index api_index.json

# 3) 用例 → 计划（不写任何 URL）+ 映射报告（score/review/unmapped）
python .agents/skills/api-case-runner/scripts/api_index.py --index api_index.json --xlsx 用例.xlsx \
       --sheets "研发自测用例,系统用例" --base-url https://api.example.internal/api \
       --out plan.json --report mapping.json

# 4) 认证：真实凭据只放 config/env.local.json，token 运行时注入
python .agents/skills/api-case-runner/scripts/auto_login.py --env dev --dry-run   # 先看账号/口令来源
python .agents/skills/api-case-runner/scripts/auto_login.py --env dev --token-file .auth.json

# 5) 执行（写操作批次用 --concurrency 1）
node .agents/skills/api-case-runner/scripts/run_plan.mjs plan.json \
     --results results.jsonl --log run.jsonl --auth-from .auth.json --concurrency 3

# 6) 回写并核对 coverage（每页 empty 必须为 0）
python .agents/skills/case-ledger-sync/scripts/write_results.py 用例.xlsx results.json
```

四条纪律：`mapping.json` 里 `review:true` 自己裁定、`unmapped:true` 判阻塞不硬凑；`results.json` 每条必须带 `id`；回写后看 `coverage`；`env.local.json`、`.auth.json`、`plan.json` 都不进版本库（已在 `.gitignore`）。

不装脚本也能用：两个 `SKILL.md` 写的是同一套判定口径与回写纪律，手工照做同样成立。

## 4. 目录约定

Skill 运行时会往项目里写这些位置（可在 Skill 里改）：

- `docs/specs/<feature>.md` 规格说明书
- `docs/tasks/<feature>.md` 任务清单
- `docs/api/` 接口说明

## 5. 按团队习惯改造

- **改触发条件**：只改 `description`，写清「什么时候用」和「不要用于什么」，这是 Agent 匹配的唯一依据。
- **改纪律强度**：把「禁止」段加严（例如强制提交前跑全量测试），或删掉不适用的条目。
- **拆细节**：主 `SKILL.md` 保持在 100 行以内，长清单拆到同目录 `references/xxx.md`，正文里写「详见 references/xxx.md」。仓库里 `code-review`、`security-check`、`observability` 已经是这个结构，可直接照抄。
- **加新阶段**：在 `.agents/skills/<skill-name>/SKILL.md` 的 `metadata.stage` 里用新阶段名，并在 README 阶段总览表登记。
- **改完必跑**：

```bash
python scripts/validate-skills.py    # 字段、命名、边界说明
python scripts/build-agents-md.py    # 重新生成 AGENTS.md
```

## 6. 常见问题

**装了但 Agent 没用？** 检查是否重启了会话；检查 `description` 里的触发词是否覆盖你的表达方式。

**会不会强制每次都走全流程？** 不会。Skill 是按需触发的，轻量改动通常只命中其中一两个。

**和项目自带的 CLAUDE.md 冲突？** 项目级规则优先，Skill 提供的是通用方法论，冲突时以项目约定为准。

**能不能用于非 Claude 的 Agent？** 支持 `SKILL.md` 约定的客户端可直接用；不支持时用仓库根的 `AGENTS.md`（见上面「不是 Claude Code」一节），它由脚本从 20 个 Skill 生成，内容一致。

## 7. 双平台同步（GitHub + Gitee）

推荐配置两个 remote，用一条命令推两边，避免版本漂移：

```bash
git remote add origin https://github.com/<你>/devpipeline-skills.git
git remote add gitee  https://gitee.com/<你>/devpipeline-skills.git

# 之后每次改完只需一条
bash scripts/push-all.sh "feat: 说明"
# Windows
pwsh scripts/push-all.ps1 "feat: 说明"
```

脚本会检查工作区、自动提交、依次推送两个远端，并打印最终 HEAD。

Gitee 侧还有两件只能在网页做的事（API 不开放）：

1. **仓库标签**：Gitee 的标签决定项目能否被标签搜索到。位置在仓库页右上角「管理」→「仓库设置」，填 AI、DevOps、研发效能、Java、Claude 等标签。
2. **镜像/同步**：Gitee 没有稳定的双向镜像，长期维护建议以双推脚本为准；若想单向自动同步，可以改用 GitHub Actions + Gitee Mirror 的方式推送。

仓库可见性、描述、Issue 开关这些都能用 API 改，已经配好了。