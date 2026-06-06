from sqlalchemy.orm import Session

from app.core.errors import bad_request, unauthorized
from app.core.logging import get_app_logger
from app.core.security import create_access_token
from app.models import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import PasswordChange, ProfileUpdate


logger = get_app_logger("auth")


class AuthService:
    """认证服务。

    只负责登录校验和 Token 签发，不把 HTTP 细节带进业务层。
    """

    def __init__(self, db: Session):
        self.db = db
        self.users = UserRepository(db)

    def login(self, username: str, password: str) -> tuple[str, object]:
        normalized_username = username.strip()
        user = self.users.get_by_username(normalized_username)
        if not user or not user.enabled or not user.check_password(password):
            logger.warning("login_failed username=%s reason=invalid_credentials", normalized_username)
            raise unauthorized("用户名或密码错误")
        logger.info("login_success user_id=%s username=%s", user.id, user.username)
        return create_access_token(user.id), user

    def update_profile(self, user: User, payload: ProfileUpdate) -> User:
        """更新当前用户可自行维护的个人资料。"""
        display_name = payload.display_name.strip()
        if not display_name:
            raise bad_request("显示名称不能为空")
        user.display_name = display_name
        user.email = payload.email.strip()
        user.dept = payload.dept.strip()
        self.db.commit()
        self.db.refresh(user)
        logger.info("profile_update user_id=%s username=%s", user.id, user.username)
        return user

    def change_password(self, user: User, payload: PasswordChange) -> None:
        """修改当前用户密码。

        保持旧系统规则：必须校验旧密码，新密码至少 6 位，确认密码必须一致。
        """
        if not user.check_password(payload.old_password):
            raise bad_request("旧密码错误")
        if len(payload.new_password) < 6:
            raise bad_request("新密码长度至少 6 位")
        if payload.new_password != payload.confirm_password:
            raise bad_request("两次输入的新密码不一致")
        user.set_password(payload.new_password)
        self.db.commit()
        logger.info("password_change user_id=%s username=%s", user.id, user.username)
