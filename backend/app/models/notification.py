from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.models.mixins import utc_now


class Notification(Base):
    """站内通知。

    通知只承载轻量消息和跳转线索，不替代审计日志；审计负责追责，通知负责提醒用户下一步处理。
    """

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    content: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(50), default="system", index=True, nullable=False)
    target_type: Mapped[str | None] = mapped_column(String(50), index=True)
    target_id: Mapped[int | None] = mapped_column(Integer, index=True)
    target_label: Mapped[str | None] = mapped_column(String(200), index=True)
    link: Mapped[str | None] = mapped_column(String(500))
    read_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, index=True, nullable=False)

    user = relationship("User")
    email_deliveries: Mapped[list["EmailNotificationDelivery"]] = relationship(
        back_populates="notification",
        cascade="all, delete-orphan",
        order_by="EmailNotificationDelivery.id",
    )


class EmailNotificationDelivery(Base):
    """邮件通知外发记录。

    当前先做本地出站闭环：业务通知生成时同步落库，后续接 SMTP/企业邮件网关时只替换发送实现。
    """

    __tablename__ = "email_notification_deliveries"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    notification_id: Mapped[int] = mapped_column(ForeignKey("notifications.id", ondelete="CASCADE"), index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    recipient: Mapped[str | None] = mapped_column(String(200), index=True)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="pending", index=True, nullable=False)
    provider_message_id: Mapped[str | None] = mapped_column(String(100))
    error_message: Mapped[str | None] = mapped_column(Text)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, index=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    notification: Mapped[Notification] = relationship(back_populates="email_deliveries")
    user = relationship("User")
