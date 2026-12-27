# 贡献指南

这套 Skill 的价值来自"被真实项目验证过的规矩"，所以最受欢迎的贡献不是新名词，而是**你们团队踩过坑总结出的那一条纪律**。

合并门槛只有一条判断：**这条规矩能不能被机检或复现**。能落到 `validate-skills.py` 的判定、能写成一条可跑的测试、能在示例项目里复现行为差异的，优先合并；只能靠"更优雅""更规范"论证的，先开 Issue 讨论。规范基线全文见 [docs/standards.md](docs/standards.md)。

## 提交前先跑校验

```bash
python scripts/validate-skills.py    # 结构、字段、命名
python scripts/check-manifests.py    # 插件清单
# 改了带脚本的 Skill，再跑它自己的离线自测（没有脚本的 Skill 跳过这一步）
python .agents/skills/case-ledger-sync/tests/selftest.py
python .agents/skills/api-case-runner/tests/selftest.py
```

CI 会跑同样的脚本，加上 `examples/spring-boot-k8s` 的 `mvn test`。

## 新增一个 Skill

1. 在 `.agents/skills/` 下建目录，目录名即 Skill 名：小写字母、数字、连字符，≤64 字符，不用 `claude` / `anthropic` 等保留字。
2. 目录内必须有 `SKILL.md`，**不能再嵌套子目录来放 SKILL.md**（Claude Code 只认一层）。

frontmatter 只允许规范内的六个字段：

```yaml
---
name: your-skill          # 必须与目录名一致
description: 做什么。当……时使用。不适用于……。   # ≤1024 字符，必须写清触发时机与不适用范围
license: MIT
compatibility: Claude Code / Claude.ai / 通用 Agent Skills（SKILL.md）规范
metadata:
  stage: coding           # orchestration | requirement | coding | testing | deploy | troubleshooting
  version: 0.3.0
---
```

正文结构固定四段，保持简短（建议 500 行内，细节放 `references/`）：

```markdown
## 何时触发
- 具体到"用户在做什么"的场景，不写"当需要时"

## 流程 / 原则
- 可执行的步骤或判断标准，能给数字就给数字

## 禁止
- 最有价值的部分：明确写出不做什么

## 验证
- 怎么证明这条规矩被执行了（跑什么命令、看什么产物）
```

## 修一条已有规则

直接改对应 `SKILL.md`，在 PR 描述里写清：**什么场景下原来的规则会导致错误行为**，以及你们团队实际怎么做。没有真实场景的"更优雅写法"一般不会被合并。

## 提交信息

`<type>(<scope>): <动宾短语>`，中文，平实描述。例如：

- `feat(skill): 增加接口幂等性检查`
- `fix(tdd): 修正 RED 阶段判定条件`

## PR 检查清单

- [ ] `python scripts/validate-skills.py` 通过
- [ ] 新增/修改的这条规则有真实项目依据
- [ ] 改了阶段归属或新增 stage，同步更新 README 阶段总览表、本文件与 `docs/standards.md` 的枚举说明
- [ ] 结构或门槛变化（新增校验项、改字段规则），同步更新 `docs/standards.md`，并确认 `python scripts/build-agents-md.py` 重新生成过 `AGENTS.md`
- [ ] 带脚本的 Skill：`tests/selftest.py` 全绿，且新增脚本仍是零依赖
- [ ] 带脚本的 Skill：没有把真实域名、库连接、账号口令提交进仓库（模板只留 `*.example.json`）
- [ ] 在 `CHANGELOG.md` 的 `[Unreleased]` 里记一条
