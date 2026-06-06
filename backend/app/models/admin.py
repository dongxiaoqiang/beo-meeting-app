from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import utc_now


class AppConfig(Base):
    """系统配置表。

    使用 JSON 存放可调评分规则、AI 参数等结构化配置，避免频繁新增小字段。
    """

    __tablename__ = "app_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(80), unique=True, index=True, nullable=False)
    value_json: Mapped[dict[str, Any]] = mapped_column("value", JSON, nullable=False)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    updater = relationship("User", foreign_keys=[updated_by])


class AuditLog(Base):
    """操作审计日志。

    写入型 API 后续都应调用审计服务，方便追踪会议和 Topic 生命周期。
    """

    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    username_snapshot: Mapped[str | None] = mapped_column(String(50), index=True)
    display_name_snapshot: Mapped[str | None] = mapped_column(String(100))
    role_snapshot: Mapped[str | None] = mapped_column(String(30))
    action: Mapped[str] = mapped_column(String(50), index=True, nullable=False)
    target_type: Mapped[str | None] = mapped_column(String(50), index=True)
    target_id: Mapped[int | None] = mapped_column(Integer, index=True)
    target_label: Mapped[str | None] = mapped_column(String(255), index=True)
    request_method: Mapped[str | None] = mapped_column(String(10))
    request_path: Mapped[str | None] = mapped_column(String(255))
    ip_address: Mapped[str | None] = mapped_column(String(80))
    user_agent: Mapped[str | None] = mapped_column(String(255))
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, index=True, nullable=False)

    user = relationship("User")


class UserActivityEvent(Base):
    """用户活跃事件。

    审计日志只记录关键业务动作；活跃统计按用户点击功能计算，因此需要独立事件表。
    前端对导航、按钮、查看、搜索等功能点击做静默上报，后台按该表统计 DAU、趋势和模块热度。
    """

    __tablename__ = "user_activity_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    username_snapshot: Mapped[str | None] = mapped_column(String(50), index=True)
    display_name_snapshot: Mapped[str | None] = mapped_column(String(100))
    role_snapshot: Mapped[str | None] = mapped_column(String(30))
    event_type: Mapped[str] = mapped_column(String(40), default="feature_click", index=True, nullable=False)
    feature_key: Mapped[str | None] = mapped_column(String(120), index=True)
    feature_name: Mapped[str | None] = mapped_column(String(200))
    module: Mapped[str | None] = mapped_column(String(80), index=True)
    route_path: Mapped[str | None] = mapped_column(String(255), index=True)
    target_type: Mapped[str | None] = mapped_column(String(80), index=True)
    target_id: Mapped[str | None] = mapped_column(String(80))
    ip_address: Mapped[str | None] = mapped_column(String(80))
    user_agent: Mapped[str | None] = mapped_column(String(255))
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, index=True, nullable=False)

    user = relationship("User")
