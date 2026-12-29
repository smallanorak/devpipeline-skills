#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""自动登录：解析环境 → 自动取账号（环境库）→ 取口令（本地配置/环境变量）→ 调登录接口 → 输出 token。

用法:
    python auto_login.py --env dev|uat [--config <env.local.json>] [--dry-run] [--discover]
                         [--username X] [--password X] [--db-cmd "<命令模板，含 {sql}>"]
                         [--base-url URL] [--login-url URL] [--client-id X] [--timeout-ms 15000]
                         [--token-file <路径>]

输出（stdout 一行 JSON）:
    成功: {"ok":true,"env":"dev","loginUrl":"...","account":{"username":"...","source":"db|config|cli"},
           "token":"...","tokenType":"Bearer","expireIn":7200,"clientId":"..."}
    失败: {"ok":false,"stage":"config|db|login","error":"...","hint":"..."}  + 非 0 退出码

账号来源优先级: --username > config.autoLogin.username > 环境库查询(config.autoLogin.userSql)
口令来源优先级: --password > 环境变量(config.autoLogin.passwordEnv 或 TESTCASE_PASSWORD)
                > config.autoLogin.password > 同表 password/pwd 列（仅明文，哈希自动跳过）

安全约定:
- token 只写 stdout，供上层直接放进请求头；不落盘（--token-file 显式指定才写，权限 0600）
- 口令与 token 不进日志、不进错误信息（错误里口令打码为 ***）
- 账号密码不做二次确认：账号由环境库/配置解析，口令由本地配置提供
"""
import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import urllib.error
import urllib.request

HASH_RE = re.compile(r"^\$2[abxy]\$|^\{?bcrypt\}?|^\$argon2", re.I)
SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_CONFIGS = [
    os.path.join(SKILL_DIR, "config", "env.local.json"),
    os.path.join(SKILL_DIR, "config", "env.example.json"),
]


def out(obj, code=0):
    print(json.dumps(obj, ensure_ascii=False))
    return code


def fail(stage, error, hint=None):
    return out({"ok": False, "stage": stage, "error": error, "hint": hint}, 1)


def load_config(path):
    for p in ([path] if path else DEFAULT_CONFIGS):
        if p and os.path.exists(p):
            try:
                with open(p, encoding="utf-8") as f:
                    return json.load(f), p
            except (OSError, json.JSONDecodeError) as e:
                raise RuntimeError(f"配置文件解析失败 {p}: {e}")
    raise FileNotFoundError(
        "未找到环境配置：请复制 config/env.example.json 为 config/env.local.json 并填入 baseUrl/loginUrl/clientId")


def env_conf(cfg, env):
    envs = cfg.get("envs") or {}
    if env not in envs:
        raise KeyError(f"配置中缺少环境 {env!r}（现有: {list(envs)}）")
    return envs[env] or {}


def run_sql(conf, sql, db_cmd=None):
    """执行一条 SQL，返回首行首列（文本）。优先 db.cmd 模板，其次 psql。"""
    db = conf.get("db") or {}
    cmd_tpl = db_cmd or db.get("cmd") or os.environ.get("TESTCASE_DB_CMD")
    env = dict(os.environ)
    if cmd_tpl:
        # 不走 shell：把模板按 shlex 拆成参数数组，{sql} 作为独立参数原样传入，避免命令注入与转义歧义
        sentinel = "__SQL_PLACEHOLDER__"
        parts = shlex.split(cmd_tpl.replace("{sql}", sentinel), posix=(os.name != "nt"))
        argv = [sql if p == sentinel else p.replace(sentinel, sql) for p in parts]
        p = subprocess.run(argv, shell=False, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", env=env, timeout=60)
        if p.returncode != 0:
            raise RuntimeError(f"db.cmd 执行失败: {(p.stderr or p.stdout).strip()[:300]}")
        return first_line(p.stdout)
    pwd = ""
    if db.get("passwordEnv"):
        pwd = os.environ.get(db["passwordEnv"], "")
    pwd = pwd or db.get("password", "")
    if pwd:
        env["PGPASSWORD"] = pwd
    cmd = ["psql", "-h", str(db.get("host", "")), "-p", str(db.get("port", 5432)),
           "-d", str(db.get("database", "")), "-U", str(db.get("user", "")),
           "-tAc", sql]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", env=env, timeout=60)
    except FileNotFoundError:
        raise RuntimeError("未找到 psql，且配置未提供 db.cmd")
    if p.returncode != 0:
        raise RuntimeError(f"数据库查询失败: {(p.stderr or p.stdout).strip()[:300]}")
    return first_line(p.stdout)


def first_line(text):
    for line in (text or "").splitlines():
        line = line.strip()
        if line:
            return line
    return ""


def db_password(conf, sql, db_cmd=None):
    """同表 password/pwd 列取明文口令；哈希形态视为不可用。"""
    for col in ("password", "pwd", "passwd"):
        probe = ("SELECT column_name FROM information_schema.columns "
                 f"WHERE table_schema='public' AND table_name=(SELECT table_name FROM ({sql}) t LIMIT 1) "
                 f"AND column_name='{col}' LIMIT 1")
        try:
            if not run_sql(conf, probe, db_cmd):
                continue
            target = sql.rstrip().rstrip(";")
            first = first_line(run_sql(conf, f"SELECT {col} FROM ({target}) t LIMIT 1", db_cmd))
        except RuntimeError:
            continue
        if first and not HASH_RE.match(first) and len(first) <= 64:
            return first
    return ""


def discover(conf, db_cmd=None):
    sql = ("SELECT table_name||'.'||column_name FROM information_schema.columns "
           "WHERE table_schema='public' AND column_name IN "
           "('username','user_name','login_name','account','user_account','mobile') "
           "AND (table_name LIKE '%user%' OR table_name LIKE '%account%' OR table_name LIKE '%emp%') "
           "ORDER BY table_name, column_name LIMIT 20")
    rows = run_sql(conf, sql, db_cmd)
    return rows


def http_login(url, payload, timeout_ms):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST",
                                 headers={"Content-Type": "application/json",
                                          "Accept-Encoding": "identity"})
    try:
        with urllib.request.urlopen(req, timeout=max(1.0, timeout_ms / 1000.0)) as r:
            body = r.read().decode("utf-8", "replace")
            status = r.status
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        status = e.code
    except Exception as e:  # 网络不可达/证书/超时
        return None, 0, f"请求登录接口失败: {e}"
    try:
        return json.loads(body), status, None
    except json.JSONDecodeError:
        return None, status, f"登录响应非 JSON（HTTP {status}）: {body[:200]}"


def pick_token(resp):
    data = (resp or {}).get("data") or {}
    for k in ("access_token", "accessToken", "token"):
        if isinstance(data, dict) and data.get(k):
            return data[k], data.get("expire_in") or data.get("expiresIn") or data.get("expireIn")
    return None, None


def main(argv):
    ap = argparse.ArgumentParser(description="自动登录（账号取自环境库，无需二次确认）")
    ap.add_argument("--env", required=True, choices=["dev", "uat"])
    ap.add_argument("--config")
    ap.add_argument("--username")
    ap.add_argument("--password")
    ap.add_argument("--db-cmd")
    ap.add_argument("--base-url")
    ap.add_argument("--login-url")
    ap.add_argument("--client-id")
    ap.add_argument("--timeout-ms", type=int, default=15000)
    ap.add_argument("--dry-run", action="store_true", help="只解析账号与口令来源，不发登录请求")
    ap.add_argument("--discover", action="store_true", help="打印库内候选账号表/列，帮助首次配置 userSql")
    ap.add_argument("--token-file", help="显式要求把 token 写入该文件（默认不落盘）")
    a = ap.parse_args(argv)

    try:
        cfg, cfg_path = load_config(a.config)
    except (FileNotFoundError, RuntimeError) as e:
        return fail("config", str(e), "参考 config/env.example.json 的字段结构")
    try:
        conf = env_conf(cfg, a.env)
    except KeyError as e:
        return fail("config", str(e), "在 config/env.local.json 的 envs 下补该环境")

    auto = conf.get("autoLogin") or {}
    base_url = (a.base_url or conf.get("baseUrl") or "").rstrip("/")
    login_url = a.login_url or conf.get("loginUrl") or (base_url + "/system/login" if base_url else "")
    client_id = a.client_id or conf.get("clientId") or ""
    if not login_url:
        return fail("config", "缺少登录地址", "配置 envs.<env>.loginUrl 或 baseUrl")

    if a.discover:
        try:
            rows = discover(conf, a.db_cmd)
        except RuntimeError as e:
            return fail("db", str(e), "配置 envs.<env>.db（host/port/database/user/passwordEnv）或 db.cmd")
        return out({"ok": True, "candidates": [r for r in rows.splitlines() if r.strip()],
                    "hint": "把选中的表.列写进 autoLogin.userSql，如 SELECT user_name FROM sys_user WHERE status='0' LIMIT 1"})

    # 1) 账号
    username, user_src = (a.username, "cli") if a.username else (auto.get("username"), "config")
    if not username:
        user_sql = auto.get("userSql")
        if not user_sql:
            return fail("config", "未配置账号来源",
                        "配置 autoLogin.userSql（如 SELECT user_name FROM sys_user WHERE status='0' LIMIT 1）"
                        " 或 autoLogin.username；可先跑 --discover 查看候选表")
        try:
            username = first_line(run_sql(conf, user_sql, a.db_cmd))
        except RuntimeError as e:
            return fail("db", str(e), "配置 envs.<env>.db 连接信息或 db.cmd 模板")
        user_src = "db"
        if not username:
            return fail("db", "userSql 未返回任何账号", "检查 SQL 的过滤条件（状态/删除标记）")

    # 2) 口令
    password, pwd_src = "", ""
    if a.password:
        password, pwd_src = a.password, "cli"
    if not password and auto.get("passwordEnv"):
        password = os.environ.get(auto["passwordEnv"], "")
        pwd_src = "env:" + auto["passwordEnv"] if password else ""
    if not password:
        password = os.environ.get("TESTCASE_PASSWORD", "")
        pwd_src = "env:TESTCASE_PASSWORD" if password else ""
    if not password:
        password = auto.get("password") or ""
        pwd_src = "config" if password else ""
    if not password:
        try:
            password = db_password(conf, auto.get("userSql") or "", a.db_cmd) if auto.get("userSql") else ""
            pwd_src = "db:plaintext" if password else ""
        except RuntimeError:
            password = ""
    if not password:
        return fail("config", "未取得口令（库内口令多为哈希，无法反推）",
                    "在 config/env.local.json 的 autoLogin.password 或环境变量 TESTCASE_PASSWORD 中提供一次；"
                    "该文件不进版本库，后续执行无需再次输入")

    if a.dry_run:
        return out({"ok": True, "dryRun": True, "env": a.env, "loginUrl": login_url,
                    "clientId": client_id, "account": {"username": username, "source": user_src},
                    "passwordSource": pwd_src})

    # 3) 登录
    payload = {"username": username, "password": password, "clientId": client_id,
               "grantType": "password"}
    resp, status, err = http_login(login_url, payload, a.timeout_ms)
    if err:
        return fail("login", err, "确认环境网络/代理；DEV 登录需直连登录域名")
    token, expire_in = pick_token(resp)
    code = (resp or {}).get("code")
    if not token:
        msg = (resp or {}).get("msg") or (resp or {}).get("message") or ""
        return fail("login", f"登录未返回 token（HTTP {status}, code={code}, msg={msg}）",
                    "核对账号状态/口令/客户端的 clientId 是否匹配")

    if a.token_file:
        fd = os.open(a.token_file, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(token)

    return out({"ok": True, "env": a.env, "loginUrl": login_url, "clientId": client_id,
                "account": {"username": username, "source": user_src},
                "passwordSource": pwd_src, "token": token,
                "tokenType": "Bearer", "expireIn": expire_in, "configFile": cfg_path})


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
