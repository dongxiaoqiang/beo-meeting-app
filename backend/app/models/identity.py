from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from werkzeug.security import check_password_hash, generate_password_hash

from app.db.base import Base
from app.domains.constants import ADMIN_GROUP_CODE, DEFAULT_GROUPS
from app.models.mixins import utc_now


class Group(Base):
    """用户组。

    CRM/TPE/TPM/BEP/IDP 是旧系统核心权限边界，新系统先完整保留。
    """

    __tablename__ = "groups"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    is_admin_group: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    members: Mapped[list["User"]] = relationship(back_populates="group")

    @classmethod
    def seed_defaults(cls, db):
        """初始化内置用户组；重复执行时只更新名称与管理员标记。"""
        for code, name, is_admin in DEFAULT_GROUPS:
            group = db.query(cls).filter(cls.code == code).first()
            if not group:
                db.add(cls(code=code, name=name, is_admin_group=is_admin))
            else:
                group.name = name
                group.is_admin_group = is_admin
        db.commit()

    @classmethod
    def admin_group(cls, db):
        return db.query(cls).filter(cls.code == ADMIN_GROUP_CODE).first()


class User(Base):
    """系统用户。

    role 继续保留 admin/group_leader/user 三类，组权限由 group_id 叠加控制。
    """

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    # 邮箱和部门用于通知送达、会议干系人识别和后续组织维度统计。
    email: Mapped[str | None] = mapped_column(String(200), index=True)
    dept: Mapped[str | None] = mapped_column(String(100), index=True)
    role: Mapped[str] = mapped_column(String(30), default="admin", nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    group_id: Mapped[int | None] = mapped_column(ForeignKey("groups.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    group: Mapped[Group | None] = relationship(back_populates="members")

    def set_password(self, password: str) -> None:
        self.password_hash = generate_password_hash(password)

    def check_password(self, password: str) -> bool:
        return check_password_hash(self.password_hash, password)

    @classmethod
    def create_default_admin(cls, db):
        """创建默认管理员，便于本机首次启动后直接登录。"""
        admin = db.query(cls).filter(cls.username == "admin").first()
        if admin:
            return admin
        # 这里延迟导入配置，避免模型加载阶段过早创建 Settings 和目录。
        from app.core.config import get_settings

        admin_group = Group.admin_group(db)
        admin = cls(
            username="admin",
            display_name="管理员",
            email="",
            dept="CRM",
            role="admin",
            enabled=True,
            group_id=admin_group.id if admin_group else None,
        )
        admin.set_password(get_settings().default_admin_password)
        db.add(admin)
        db.commit()
        db.refresh(admin)
        return admin
