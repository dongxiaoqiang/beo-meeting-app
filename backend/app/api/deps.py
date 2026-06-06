from fastapi import Depends, Header, Query
from sqlalchemy.orm import Session

from app.core.errors import forbidden, unauthorized
from app.core.security import verify_access_token
from app.db.session import get_db
from app.models import User
from app.services.permissions import can_access_agenda, can_manage_config, can_manage_meetings, can_manage_users


def current_user(
    authorization: str = Header(default=""),
    access_token: str = Query(default=""),
    db: Session = Depends(get_db),
) -> User:
    """解析当前用户。

    常规 API 走 Authorization: Bearer <token>；附件预览/下载由浏览器新窗口直接打开，
    无法自动携带请求头，因此允许 access_token 查询参数复用同一套签名校验。
    """
    prefix = "Bearer "
    token = authorization[len(prefix):].strip() if authorization.startswith(prefix) else access_token.strip()
    payload = verify_access_token(token)
    user_id = payload.get("sub") if payload else None
    user = db.get(User, int(user_id)) if user_id else None
    if not user or not user.enabled:
        raise unauthorized()
    return user


def require_meeting_manager(user: User = Depends(current_user)) -> User:
    if not can_manage_meetings(user):
        raise forbidden()
    return user


def require_agenda_manager(user: User = Depends(current_user)) -> User:
    if not can_access_agenda(user):
        raise forbidden()
    return user


def require_config_manager(user: User = Depends(current_user)) -> User:
    if not can_manage_config(user):
        raise forbidden()
    return user


def require_user_manager(user: User = Depends(current_user)) -> User:
    if not can_manage_users(user):
        raise forbidden()
    return user
