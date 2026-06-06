from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.core.config import get_settings


def app_timezone() -> ZoneInfo:
    """返回系统业务时区，默认使用中国时区。"""
    try:
        return ZoneInfo(get_settings().app_timezone or "Asia/Shanghai")
    except ZoneInfoNotFoundError:
        return ZoneInfo("Asia/Shanghai")


def app_now() -> datetime:
    """生成数据库 DateTime 字段使用的系统时区 naive 时间。"""
    return datetime.now(app_timezone()).replace(tzinfo=None)


def date_start(value: date) -> datetime:
    """把日期转换为系统时区语义下的当天开始时间。"""
    return datetime.combine(value, time.min)


def date_exclusive_end(value: date) -> datetime:
    """把日期转换为系统时区语义下的次日开始时间，用于闭区间日期筛选。"""
    return datetime.combine(value + timedelta(days=1), time.min)


def normalize_to_app_naive(value: datetime | None) -> datetime | None:
    """把可能带时区的 datetime 统一转为系统时区 naive 时间。"""
    if value is None:
        return None
    if value.tzinfo is None:
        return value
    return value.astimezone(app_timezone()).replace(tzinfo=None)
