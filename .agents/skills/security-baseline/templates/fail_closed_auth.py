"""fail-closed 鉴权模板：无凭据默认拒绝；仅在显式开关下允许匿名（本地开发/内网自用）。

接入方式：把 resolve() 作为 FastAPI 依赖或中间件调用；/healthz 与只读探活不经过它。
"""
from __future__ import annotations

import hmac
import os


def allow_anon() -> bool:
    """显式放开匿名：仅本地开发/内网自用设置 APP_ALLOW_ANON=1。"""
    return os.environ.get("APP_ALLOW_ANON", "").strip().lower() in ("1", "true", "yes")


def auth_required(configured_token: str, configured_users: list[dict]) -> bool:
    # 默认 fail-closed：没有配置任何凭据也要求鉴权，避免漏配凭据直接裸奔
    has_credential = bool(configured_token) or bool(configured_users)
    return has_credential or not allow_anon()


def resolve(token: str, configured_token: str, configured_users: list[dict]) -> tuple[str, str] | None:
    """返回 (name, role)；不通过返回 None（由上层转 401）。"""
    if not auth_required(configured_token, configured_users):
        return ("anonymous", "admin")
    for item in configured_users:
        if token and hmac.compare_digest(token, item["token"]):
            return (item["name"], item.get("role", "admin"))
    if token and configured_token and hmac.compare_digest(token, configured_token):
        return ("admin", "admin")
    return None