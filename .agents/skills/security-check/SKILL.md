---
name: security-check
description: 发布前安全检查。当功能即将合并或上线前使用。检查鉴权与越权、输入校验、注入风险、密钥与敏感数据、依赖漏洞，按 OWASP 常见风险逐项过一遍，高危项未修复不放行。不适用于渗透测试与合规审计；不替代专业安全扫描工具。
license: MIT
compatibility: Claude Code / Claude.ai / 通用 Agent Skills（SKILL.md）规范
metadata:
  stage: testing
  version: 0.4.0
---

# 发布前安全检查（security-check）

## 何时触发

- 功能合并前、上线前的最后一道检查。
- 涉及登录、权限、支付、数据导出、对外接口时必做。

## 检查清单

1. **鉴权与越权**：每个接口是否校验登录与角色？能否横向越权访问他人/其他租户数据？
2. **输入校验**：所有外部输入都校验类型、长度、格式；不信任前端传的身份标识。
3. **注入风险**：SQL 是否用参数绑定（防 SQL 注入）；模板/命令拼接是否安全；XSS 输出转义。
4. **密钥与配置**：密钥、密码、Token 不硬编码、不进 Git；走 secret manager / 环境变量。
5. **敏感数据**：日志不打印身份证、手机号、密码；响应不回传敏感字段；传输加密。
6. **依赖漏洞**：跑依赖扫描（如 dependency-check / npm audit / pip-audit），高危依赖升级。
7. **错误处理**：异常不泄露堆栈、SQL、内网信息给前端。

## 处理

- 高危（越权、注入、密钥泄露）= P0，必须修复再放行。
- 中低危记录并排期，不阻塞本次但要建任务。

## 禁止

- 把安全检查留到"上线后再说"。
- 用前端隐藏按钮代替后端鉴权。
- 为了调试把密钥写进配置文件提交。

## 详细清单

OWASP Top 10 对应到 Spring / K8s 的逐项检查动作与验证方法：[references/owasp-spring.md](references/owasp-spring.md)。
