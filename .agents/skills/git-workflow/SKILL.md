---
name: git-workflow
description: 版本控制与提交规范。当写提交、建分支、合并、写 commit message 时使用。原子提交、conventional commit 动宾结构、分支清晰、可回滚，历史可读可追溯。不适用于仓库权限与分支保护的组织级策略制定。
license: MIT
compatibility: Claude Code / Claude.ai / 通用 Agent Skills（SKILL.md）规范
metadata:
  stage: deploy
  version: 0.4.0
---

# Git 工作流（git-workflow）

## 何时触发

- 每次提交、分支管理、合并、打标签。

## 提交规范

- **原子提交**：一次提交只做一件事，可单独回滚。
- **conventional commit**：`<type>(<scope>): <动宾短语>`，如 `feat(auth): 增加登录验证码校验`、`fix(order): 修复重复扣减库存`。
- type：feat / fix / refactor / test / docs / chore / perf / ci。
- 用平实工程化中文，动宾结构，不写口号、不加引号噱头。

## 分支策略

- 主干保持可发布；功能从主干切分支，完成后合并。
- 合并前跑测试与评审；用 squash 或保持原子历史，视团队约定。

## 安全与历史

- 提交前确认无密钥、无大文件。
- 打版本标签对应发布制品，便于回滚。
- 不 force push 共享分支。

## 禁止

- 一次提交混多个无关改动。
- commit message 写"修改""更新代码"这类无信息量内容。
- 把密钥、大二进制文件提交进历史。
