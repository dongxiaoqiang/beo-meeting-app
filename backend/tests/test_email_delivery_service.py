from types import SimpleNamespace

from app.services.email_delivery_service import EmailDeliveryService


def make_service(mode: str = "local") -> EmailDeliveryService:
    """构造不依赖真实数据库的邮件服务实例，聚焦验证发送状态流转。"""
    service = object.__new__(EmailDeliveryService)
    service.settings = SimpleNamespace(notification_email_mode=mode)
    return service


def make_delivery(recipient: str | None = "user@example.com"):
    """构造邮件投递记录替身，字段保持和 ORM 模型一致。"""
    return SimpleNamespace(
        notification_id=12,
        user_id=7,
        recipient=recipient,
        status="pending",
        provider_message_id=None,
        error_message=None,
        sent_at=None,
    )


def test_local_email_delivery_marks_sent():
    """local 模式应把有邮箱的投递记录标记为已发送。"""
    delivery = make_delivery()
    make_service("local")._send_delivery(delivery)
    assert delivery.status == "sent"
    assert delivery.provider_message_id == "local-12-7"
    assert delivery.sent_at is not None


def test_email_delivery_skips_user_without_email():
    """用户没有邮箱时不阻断通知主流程，只记录跳过原因。"""
    delivery = make_delivery(None)
    make_service("local")._send_delivery(delivery)
    assert delivery.status == "skipped"
    assert delivery.error_message == "用户未维护邮箱"


def test_email_delivery_can_be_disabled_by_config():
    """关闭邮件通知时应保留跳过记录，便于排查配置状态。"""
    delivery = make_delivery()
    make_service("off")._send_delivery(delivery)
    assert delivery.status == "skipped"
    assert delivery.error_message == "邮件通知已关闭"


def test_unknown_email_mode_marks_failed():
    """未知外发模式应标记失败，避免配置错误悄悄吞掉。"""
    delivery = make_delivery()
    make_service("smtp")._send_delivery(delivery)
    assert delivery.status == "failed"
    assert delivery.error_message == "暂不支持的邮件模式：smtp"
