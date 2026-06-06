from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.logging import get_app_logger
from app.models import EmailNotificationDelivery, Notification, User
from app.models.mixins import utc_now


logger = get_app_logger("email_delivery")


class EmailDeliveryService:
    """邮件通知外发服务。

    业务层只关心“通知已生成”；这里负责把站内通知转成可追踪的邮件出站记录。
    当前默认 local 模式不连接真实 SMTP，后续接企业邮件网关时替换 send_pending 即可。
    """

    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()

    def create_for_notification(self, notification: Notification, user: User | None = None) -> EmailNotificationDelivery:
        """为站内通知创建一条邮件出站记录。"""
        recipient_user = user or self.db.get(User, notification.user_id)
        recipient = (recipient_user.email or "").strip() if recipient_user else ""
        delivery = EmailNotificationDelivery(
            notification_id=notification.id,
            user_id=notification.user_id,
            recipient=recipient or None,
            subject=notification.title,
            body=self._mail_body(notification),
            status="pending",
        )
        self.db.add(delivery)
        self.db.flush()
        self._send_delivery(delivery)
        return delivery

    def _send_delivery(self, delivery: EmailNotificationDelivery) -> None:
        """根据配置执行发送；local 模式只标记已发送，保证业务闭环可验证。"""
        mode = (self.settings.notification_email_mode or "local").strip().lower()
        if not delivery.recipient:
            delivery.status = "skipped"
            delivery.error_message = "用户未维护邮箱"
            return
        if mode in {"off", "disabled", "none"}:
            delivery.status = "skipped"
            delivery.error_message = "邮件通知已关闭"
            return
        if mode == "local":
            delivery.status = "sent"
            delivery.provider_message_id = f"local-{delivery.notification_id}-{delivery.user_id}"
            delivery.sent_at = utc_now()
            logger.info("email_delivery_local notification_id=%s recipient=%s", delivery.notification_id, delivery.recipient)
            return
        # SMTP 参数暂不完整时不抛业务异常，只把外发记录标记失败，避免通知主流程被邮件配置拖垮。
        delivery.status = "failed"
        delivery.error_message = f"暂不支持的邮件模式：{mode}"
        logger.warning("email_delivery_failed notification_id=%s mode=%s", delivery.notification_id, mode)

    def _mail_body(self, notification: Notification) -> str:
        """生成基础邮件正文，包含站内通知内容和可选跳转链接。"""
        lines = [notification.content or ""]
        if notification.link:
            lines.append("")
            lines.append(f"系统链接：{notification.link}")
        lines.append("")
        lines.append("本邮件由 BEO Meeting 自动生成，请在系统内查看和处理。")
        return "\n".join(lines).strip()
