# 认证：自动登录、口令解析与 401 处理

目标只有一个：**执行前不需要向用户确认账号密码，执行中不因一次过期把整批刷红。**

## 配置放哪

真实域名、库连接、`clientId`、口令只放在使用者自己的 `config/env.local.json`（由模板 `config/env.example.json` 复制），**不进版本库、不进对话、不写日志**。

```json
{"envs":{"dev":{
  "baseUrl":"https://api.example.internal/api",
  "loginUrl":"https://auth.example.internal/login",
  "clientId":"<按环境约定>",
  "db":{"host":"db.example.internal","port":5432,"database":"appdb","user":"app_rw","passwordEnv":"APP_DEV_DB_PASS"},
  "autoLogin":{"username":"","userSql":"SELECT user_name FROM sys_user WHERE del_flag='0' AND status='0' LIMIT 1",
               "password":"","passwordEnv":"APP_DEV_PASSWORD"}
}}}
```

## 账号怎么来（不需要问用户）

按优先级取第一个可用的：

1. `--username`（仅排障时手工指定）；
2. `config/env.local.json` 的 `autoLogin.username`；
3. `autoLogin.userSql` 查询该环境库，取一个有效账号（状态正常、未删除，优先管理员）。

`userSql` 是使用者按自己的用户表写的，脚本不内置任何表名假设。第一次接入用 `--discover` 打印库里的候选账号表/列，照着填一次即可。

## 口令怎么来

`--password` > 环境变量（`autoLogin.passwordEnv`，默认回退 `TESTCASE_PASSWORD`）> `autoLogin.password` > 同表明文 `password/pwd` 列。

库里的口令若是 BCrypt（`$2a$`/`$2b$`）或 Argon2 哈希，**脚本直接跳过、不尝试碰撞**——反推不出明文，硬试只会把账号锁了。这种情况按前三级补配置。

## 换取 token

```bash
python scripts/auto_login.py --env dev                    # 输出一行 JSON
python scripts/auto_login.py --env dev --dry-run          # 只看账号/口令从哪来，不发请求
python scripts/auto_login.py --env dev --discover         # 查库里的候选账号表与列
python scripts/auto_login.py --env dev --token-file .auth.json   # 落盘给 run_plan 用
```

输出 `ok/token/clientId/account.source/passwordSource/expireIn`。`source` 只标来源（`db` / `config` / `env`），**不回显账号名与口令**。

失败时给 `stage`：

| stage | 含义 | 处置 |
| --- | --- | --- |
| `config` | 缺口令或 `userSql` | 一次性补 `env.local.json`，属配置动作，不是每次执行都问用户 |
| `db` | 连不上库 | 查网络/代理/库权限 |
| `login` | 登录接口拒绝 | 查账号口令、`clientId`、是否需直连 |

## 请求头约定

```
Authorization: Bearer <token>
clientid: <clientId>
content-language: zh_CN        # 多语言用例按用例指定语言
```

不同系统的头名可能不同，按目标系统约定改；本 Skill 不自造头名。

## 401 与过期

token 有效期通常 2 小时（以登录返回为准）。执行中遇 401：

1. 用同一命令重取一次 token；
2. 重放**当前这一条**请求；
3. 仍失败 → **中止整批、不回写任何结果**，汇总里输出「认证失效，已中止，未回写」。

不逐条判「阻塞」的理由：几十条全标红会掩盖真实原因（一次 token 过期），也让续跑时全部要 `--force`。认证是批次级问题，就该在批次级处理。

## 凭据不落盘的边界

- `plan.json` 里只有 `Bearer <token>` 占位，真实 token 由 `--auth-from` 运行时注入内存。
- `req.json` 被 `call_api.mjs` 读入后立即删除。
- 执行台账 `--log` 只记 method/path/status/code/耗时，不记 headers 与 body。
- 只有显式 `--token-file` 时才落盘，且该文件应写进 `.gitignore`。

## 内网与外网

内网域名默认直连（脚本会剥掉系统代理），外网目标才加 `--use-proxy`。`--use-proxy` 需要 Node ≥ 24：低版本会直接报错退出，而不是静默走直连——静默直连会让"外网调不通"变成一个查不出原因的假故障。
