from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.api.responses import ok
from app.db.session import get_db
from app.models import User
from app.schemas.auth import LoginRequest, LoginResponse, PasswordChange, ProfileUpdate
from app.schemas.user import UserOut
from app.services.audit_service import AuditService
from app.services.auth_service import AuthService


router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    """登录接口。

    成功时返回 Bearer Token 和用户信息；外层统一包成标准 JSON 响应。
    """
    token, user = AuthService(db).login(payload.username, payload.password)
    data = LoginResponse(access_token=token, user=UserOut.model_validate(user))
    return ok(data=data, message="登录成功")


@router.get("/me")
def me(user: User = Depends(current_user)):
    """返回当前用户信息，用于前端菜单和按钮权限判断。"""
    return ok(data=UserOut.model_validate(user))


@router.put("/profile")
def update_profile(
    payload: ProfileUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """更新当前用户个人资料。"""
    updated = AuthService(db).update_profile(user, payload)
    AuditService(db).record(
        user=updated,
        action="update_profile",
        target_type="user",
        target_id=updated.id,
        target_label=updated.username,
        metadata={"display_name": updated.display_name},
        request=request,
    )
    return ok(data=UserOut.model_validate(updated), message="个人信息已保存")


@router.post("/change-password")
def change_password(
    payload: PasswordChange,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """修改当前用户密码。"""
    AuthService(db).change_password(user, payload)
    AuditService(db).record(
        user=user,
        action="change_password",
        target_type="user",
        target_id=user.id,
        target_label=user.username,
        request=request,
    )
    return ok(message="密码修改成功，请重新登录")
