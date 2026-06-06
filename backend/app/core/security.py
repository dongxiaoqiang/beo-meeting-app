from datetime import datetime, timezone
from typing import Any

from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.core.config import get_settings


def _serializer() -> URLSafeTimedSerializer:
    """创建 Token 签名器。"""
    return URLSafeTimedSerializer(get_settings().secret_key, salt="beo-meeting-auth")


def create_access_token(user_id: int) -> str:
    """创建前后端分离使用的签名 Token，替代旧 Flask Session。"""
    payload = {"sub": user_id, "iat": int(datetime.now(timezone.utc).timestamp())}
    return _serializer().dumps(payload)


def verify_access_token(token: str) -> dict[str, Any] | None:
    """校验 Token，失败时返回 None，让依赖层统一转换为 401。"""
    if not token:
        return None
    try:
        payload = _serializer().loads(token, max_age=get_settings().access_token_ttl_seconds)
    except (BadSignature, SignatureExpired):
        return None
    return payload if isinstance(payload, dict) else None
