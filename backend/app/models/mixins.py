from datetime import datetime

from sqlalchemy import DateTime
from sqlalchemy.orm import Mapped, mapped_column

from app.core.time_utils import app_now


def utc_now() -> datetime:
    """统一使用系统业务时区 naive 时间，默认即中国时区。"""
    return app_now()


class TimestampMixin:
    """通用创建/更新时间字段，后续业务表默认复用。"""

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)
