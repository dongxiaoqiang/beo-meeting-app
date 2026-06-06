from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import OrmSchema


class EmailNotificationDeliveryOut(OrmSchema):
    """邮件通知外发记录 DTO，用于让前端判断站内通知是否完成邮件触达。"""

    id: int
    recipient: str | None
    status: str
    provider_message_id: str | None
    error_message: str | None
    sent_at: datetime | None
    created_at: datetime


class NotificationOut(OrmSchema):
    """站内通知响应 DTO。"""

    id: int
    user_id: int
    title: str
    content: str | None
    category: str
    target_type: str | None
    target_id: int | None
    target_label: str | None
    link: str | None
    read_at: datetime | None
    created_at: datetime
    email_deliveries: list[EmailNotificationDeliveryOut] = Field(default_factory=list)


class NotificationPage(BaseModel):
    """通知分页响应。

    通知中心也采用统一分页结构，避免真实用户长期使用后一次性拉取过多站内消息。
    """

    items: list[NotificationOut]
    total: int = 0
    page: int = 1
    page_size: int = 10
    unread_count: int
