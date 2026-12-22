# 安全检查清单：OWASP Top 10 对 Spring 场景

按 OWASP Top 10（2021）逐项映射到 Java / Spring / K8s 项目的可验证动作。高危项（标 🔴）未修复不上线。

## A01 权限控制失效 🔴

- 每个 `@RequestMapping` 是否有鉴权？方法级 `@PreAuthorize` 或网关统一拦截，二者至少有一个，且要说得清是哪个。
- 横向越权：查询条件里是否带上当前登录用户/租户 id，而不是信任前端传的 id。
- 垂直越权：后台接口是否校验角色，而非只看"已登录"。
- 对象级越权：`/orders/{id}` 是否校验该订单属于当前用户。

验证：用 A 账号的 token 请求 B 账号的资源 id，期望 403/404 而不是 200。

## A02 加密机制失效 🔴

- 密码用 BCrypt / Argon2，禁止 MD5、SHA1、明文、可逆加密。
- 密钥来自环境变量或 secret manager（K8s Secret / Vault），不在 `application.yml` 里写死。
- 敏感数据落库是否加密（手机号、身份证、银行卡），是否需要用可检索加密。
- 传输必须 TLS；内部服务间也不要裸 HTTP 传凭据。

## A03 注入 🔴

- SQL：一律 `JdbcTemplate` 参数占位或 MyBatis `#{}`，禁止 `${}` 拼接用户输入。
- 命令执行：禁止 `Runtime.exec` / `ProcessBuilder` 拼接外部输入。
- 表达式注入：`SpelExpressionParser`、`ScriptEngine`、模板引擎不解析外部字符串。
- 日志注入：外部输入写日志前去除 `\r\n`。

## A04 不安全设计

- 关键操作是否有频率限制（登录、短信、导出）。
- 批量接口是否有数量上限（一次导出 100 万行 = 变相 DoS）。
- 状态机是否可被跳过（未支付直接置为已发货）。

## A05 安全配置错误 🔴

- Actuator：只暴露 `health`，`env`/`heapdump` 绝不能对外。
- CORS：不用 `allowedOrigins("*")` 配 `allowCredentials(true)`。
- 默认账号与示例配置已清除；Swagger 生产环境关闭或加鉴权。
- 错误响应不返回堆栈、SQL、内部路径。

## A06 脆弱和过时的组件

```bash
mvn org.owasp:dependency-check-maven:check
mvn versions:display-dependency-updates
```

- 高危 CVE 必须升级或给出隔离理由（写进 PR 描述）。
- 基础镜像固定版本并定期重建，不用 `latest`。

## A07 身份认证失效 🔴

- 会话固定：登录成功后换发 session/token。
- JWT：校验签名算法（拒绝 `alg: none`）、校验 `exp`、密钥长度足够。
- 登出与改密后旧 token 是否失效。

## A08 软件与数据完整性

- 引入的第三方 SDK 来源可信，锁版本（`pom.xml` 不写范围版本）。
- 反序列化：不反序列化不可信数据（`ObjectInputStream`、`readObject`）。

## A09 日志与监控不足

- 鉴权失败、越权尝试、批量导出、密钥变更都要有日志与告警。
- 日志里不含密码、token、完整身份证号、完整银行卡号。

## A10 SSRF

- 服务端发起的请求（webhook、图片抓取、URL 导入）必须做目标地址白名单，禁止访问内网段与云元数据地址（169.254.169.254）。

## 发布前最后三问

1. 这个接口被别人拿到 token 后，最坏能做什么？
2. 如果参数是恶意构造的，会不会打到数据库、文件系统、内网？
3. 出事之后，日志能不能还原是谁、在什么时候、做了什么？
