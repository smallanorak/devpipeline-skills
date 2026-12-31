---
name: security-baseline
description: 安全基线与生产配置守卫。新建服务、重构鉴权/支付/存储密钥、或准备上线前使用：统一 fail-closed 鉴权、生产启动守卫、令牌失效闭环、登录限流、CORS 白名单、移动端/桌面端清单与凭据卫生，并配套负向验收用例与跨仓巡检脚本。不替代 security-check 的逐项发布审查，不适用于纯业务功能改动或性能优化。
license: MIT
compatibility: Claude Code / Claude.ai / 通用 Agent Skills（SKILL.md）规范
metadata:
  stage: coding
  version: 1.0.0
---

# 安全基线（security-baseline）

## 何时触发

- 新服务脚手架、新模块接入登录/鉴权/支付/文件下载/密钥存储。
- 评审发现高危项（P0/P1）需要"按基线补齐"而不是零散打补丁时。
- 上线前想确认"默认值不会把生产带沟里"时。

## 核心原则：安全默认值是拒绝，不是放行

| 场景 | 默认（开箱） | 显式开关才放宽 | 反例（已被本轮评审命中） |
|---|---|---|---|
| 未配置任何凭据的 API | 全部 401（fail-closed） | `ALLOW_ANON=1` / 仅 dev 档位 | 无 token/users/账号时 `resolve()` 返回匿名 admin |
| 生产配置缺密钥/口令 | 启动失败并列出全部缺失项 | `dev`/`test` 档位跳过 | `application.yml` 写死 `profiles.active: dev` + `dev-only-secret` 默认值 |
| 支付/第三方回调 | 网关不支持验签直接 503 | 受信网关 + 商户参数齐全 | stub 网关也能把订单回调成已支付 |
| 访问令牌 | 只能通过 Header/Cookie 传递 | — | `?token=` 进入 URL/日志/浏览器历史 |
| 跨域 | 仅同源 / 白名单域名 | 环境变量配置具体域名 | `allowedOriginPatterns("*")` |
| 文件/命令 | 参数数组，`shell=False` | — | `shell=True` 字符串拼接、未限制的 Range 一次读入内存 |
| 移动端 | `usesCleartextTraffic=false`、`allowBackup=false` | debug 源集 overlay 单独放开 | 主清单直接 `true` |
| 桌面端外链 | 仅 `http/https` 才 `openExternal` | — | `shell.openExternal(url)` 原样放行 |

## 必做清单（按项目类型勾选）

### 后端通用
1. **鉴权默认拒绝**：未登录/无凭据/凭据失效一律拒绝；仅健康探针与登录入口公开。
2. **生产启动守卫**：非 `dev`/`test` 档启动时强制校验：JWT/会话密钥非空且 ≥32 字节且非开发占位；存储加密密钥非空且非占位；数据库口令非空。不满足直接抛异常拒启（不是只打 warn）。
3. **默认值隔离**：开发默认值只能出现在 `application-dev.yml` / `application-test.yml`，主配置只写 `${ENV:}` 空默认。
4. **令牌失效闭环**（用户/管理员/第三方会话都要覆盖）：
   - 退出登录：服务端撤销（jti 黑名单或版本号），不能是空方法；
   - 修改密码/重置密码：旧 token 立即失效（token 内放密码指纹 `pv`，改密不匹配）；
   - 封禁/停用：已签发 token 立即失效（校验账号状态并清缓存）。
   - 冷却/缓存设计：状态缓存要有短 TTL，并在改密/封禁/登出路径主动 `evict`。
5. **登录/回调/短信接口限流**：按 IP + 账号维度限流，先限流再查库；限流键不得明文含用户名/手机号（用哈希）。
6. **CORS 白名单化**：允许来源来自配置项（逗号分隔），生产显式配置域名；无 credentials 场景也避免通配。
7. **文件下载 Range 防护**：捕获 `NumberFormatException` → 416；越界 → 416；单次响应上限（如 8MB）用钳制而非拒绝，保证视频 `bytes=0-` 可播。
8. **错误响应**：不向前端回显堆栈/SQL；鉴权失败统一文案避免账号枚举。
9. **凭据卫生**：仓库不出现明文口令/密钥/令牌/`.jks`/`*.bak-*`/带 token 的 `config.json`；部署脚本只从 `/etc/apps/credentials.txt` 或环境变量读取，缺失即 `: "${KEY:?提示}"` 中止；本地敏感目录收紧 NTFS ACL（`icacls /inheritance:r`）。

### Android
- 主清单：`android:usesCleartextTraffic="false"`、`android:allowBackup="false"`。
- 本地联调：`app/src/debug/AndroidManifest.xml` 用 `tools:replace="android:usesCleartextTraffic"` 单独放开明文，release 不生效。
- 代码里不允许 `http://` 兜底域名。

### 桌面端（Electron）
- `setWindowOpenHandler` 与 `app:openExternal` 一律先 `new URL()` 或协议正则校验，仅放行 `http:`/`https:`。
- 主进程依赖（Electron）不得停留在已过开源支持期的旧主版本；升级后跑核心逻辑自测。

### Python / 脚本
- `subprocess` 一律参数数组 + `shell=False`；模板命令用 `shlex.split` 后把 `{sql}` 作为独立参数传入。
- 模板/文件路径白名单校验（禁止 `../` 与危险协议）。

## 必配负向验收用例（修复点 ≥ 负向用例数）

1. 无凭据/未登录访问受保护接口 → 401（fail-closed 场景需覆盖"未配置任何凭据"）。
2. 退出登录后旧 token 调用 → 401 + 统一"登录已失效"文案。
3. 改密后旧 token → 401；新密码可登录。
4. 封禁/停用后旧 token → 401。
5. 畸形输入：`Range: bytes=abc-def` / `bytes=-` / 超大区间 / 空 body / 坏 JSON / 参数缺失。
6. 限流：第 N+1 次触发限流码；命中限流的请求不触达查库逻辑。
7. 回调伪造：stub/无验签网关 → 503，订单保持未支付。
8. 启动守卫：非 dev/test 且缺密钥/使用占位密钥 → 启动失败并列出全部问题；dev 档跳过。
9. 登录页/管理台限流键不含明文用户名。
10. 外链/协议：`javascript:`、`file:`、`smb:` 被拒。

## 配套工具（本工作区已落地）

- 提交前凭据门禁：`D:\workspaces\gates\secret-scan.py --staged`（`install-gates.ps1` 为全部仓挂 `core.hooksPath`）。
- 跨仓基线巡检：`python D:\workspaces\gates\baseline-audit.py --root D:/workspaces --out <报告.md>`。
- 拦截方式：确实为示例时，在命中行尾加 `secret-scan: ignore` / `baseline-audit: ignore` 并写明原因。

## 已知易错点（踩过的坑）

- **进程内黑名单/缓存**：单实例部署够用；多实例或重启后失效，生产需换 Redis 并保持调用接口不变；改密/封禁/登出必须主动清缓存，否则缓存窗口内仍放行。
- **pv 指纹上线影响**：存量 token 没有 `pv` 会被判无效，所有用户需重新登录；选择低峰发布并在发布说明标注。
- **Spring Boot 3.5 升级**：`spring-boot-starter-parent` 3.2/3.3 已过支持期，升级到 3.5.x 后跑全量测试确认 MyBatis-Plus 等兼容。
- **拦截器/过滤器都要处理失效属性**：filter 里设置 `authError=REVOKED`，拦截器要把它翻译成明确的"登录已失效"而不是笼统 401。
- **Playwright/自测验收**：不要依赖列表顺序（`list[0]`），按名称/ID 查找并显式断言。

## 模板与参考

- `templates/StartupGuard.java`：生产启动守卫（Java/Spring）。
- `templates/fail_closed_auth.py`：Python 服务 fail-closed 鉴权 + 显式匿名开关。
- `templates/negative-cases.md`：负向用例清单模板。
- 工作区参考实现：`reading-platform-server`（`StartupGuard`、`AccountAuthChecker`、`TokenRevocationStore`、`JwtAuthFilter`）、`tcm-clinic`（`ProductionGuardValidator`、`PlaceholderModeReporter`）、`deploy-hub`（fail-closed auth）、`faq-platform`（管理台登录限流）。