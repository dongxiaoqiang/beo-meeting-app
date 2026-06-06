from copy import deepcopy
from typing import Any

from app.domains.constants import (
    DEFAULT_MEETING_READINESS_CONFIG,
    DEFAULT_PROCUREMENT_SCOPE,
    DEFAULT_TOPIC_COMPLETENESS_CONFIG,
    DEFAULT_TOPIC_COMPLETENESS_RULE,
    PROCUREMENT_SCOPE_OPTIONS,
    TOPIC_CATEGORY_OPTIONS,
    TOPIC_DURATION_DEFAULT_MINUTES,
    TOPIC_DURATION_MAX_MINUTES,
    TOPIC_DURATION_MIN_MINUTES,
    TOPIC_STATUS_LABELS,
)


LEGACY_PROCUREMENT_SCOPE_MAP = {
    "前道设备": "TPE",
    "前道原材料": "TPM",
    "后道采购": "BEP",
    "IDP/Others": "IDP",
}


def normalize_topic_category(value: str | None) -> str:
    """归一化 Topic 分类，非法值回落到旧系统默认分类。"""
    value = (value or "").strip()
    return value if value in TOPIC_CATEGORY_OPTIONS else TOPIC_CATEGORY_OPTIONS[0]


def normalize_procurement_scope(value: str | None) -> str:
    """归一化采购方向，兼容旧中文方向和新英文代码。"""
    value = (value or "").strip()
    value = LEGACY_PROCUREMENT_SCOPE_MAP.get(value, value)
    return value if value in PROCUREMENT_SCOPE_OPTIONS else DEFAULT_PROCUREMENT_SCOPE


def normalize_topic_duration(value: Any) -> int:
    """归一化汇报时长，限制在旧系统允许的范围内。"""
    value = "" if value is None else str(value).strip()
    if not value:
        return TOPIC_DURATION_DEFAULT_MINUTES
    try:
        minutes = int(value)
    except ValueError:
        return TOPIC_DURATION_DEFAULT_MINUTES
    return max(TOPIC_DURATION_MIN_MINUTES, min(TOPIC_DURATION_MAX_MINUTES, minutes))


def normalize_topic_status(value: str | None) -> str:
    """归一化 Topic 会中/会后状态，兼容历史 action item 风格的 done 值。"""
    normalized = (value or "").strip()
    aliases = {
        "done": "presented",
        "closed": "presented",
    }
    normalized = aliases.get(normalized, normalized)
    return normalized if normalized in TOPIC_STATUS_LABELS else "pending"


def clamp_int(value: Any, minimum: int = 0, maximum: int = 100) -> int:
    """把配置输入转换为范围内整数，防止伪造非法权重或阈值。"""
    try:
        number = int(value)
    except (TypeError, ValueError):
        return minimum
    return max(minimum, min(maximum, number))


def normalize_scoring_rule(value: Any, default_rule: dict[str, Any]) -> dict[str, Any]:
    """归一化一套评分规则，缺失字段按默认配置补齐。"""
    rule = deepcopy(default_rule)
    if not isinstance(value, dict):
        return rule
    weights = value.get("weights") if isinstance(value.get("weights"), dict) else {}
    thresholds = value.get("thresholds") if isinstance(value.get("thresholds"), dict) else {}
    for key, default in rule["weights"].items():
        rule["weights"][key] = clamp_int(weights.get(key, default))
    for key, default in rule["thresholds"].items():
        rule["thresholds"][key] = clamp_int(thresholds.get(key, default))
    return rule


def default_meeting_readiness_config() -> dict[str, Any]:
    """返回会议准备度默认配置的深拷贝。"""
    return deepcopy(DEFAULT_MEETING_READINESS_CONFIG)


def normalize_meeting_readiness_config(value: Any) -> dict[str, Any]:
    """归一化会议准备度配置。"""
    return normalize_scoring_rule(value, DEFAULT_MEETING_READINESS_CONFIG)


def default_topic_completeness_config() -> dict[str, Any]:
    """返回 Topic 完善度默认配置的深拷贝。"""
    return deepcopy(DEFAULT_TOPIC_COMPLETENESS_CONFIG)


def normalize_topic_completeness_config(value: Any) -> dict[str, Any]:
    """归一化所有采购方向的 Topic 完善度配置。"""
    config = default_topic_completeness_config()
    stored_rules = value.get("rules") if isinstance(value, dict) and isinstance(value.get("rules"), dict) else {}
    for scope in PROCUREMENT_SCOPE_OPTIONS:
        config["rules"][scope] = normalize_scoring_rule(stored_rules.get(scope), DEFAULT_TOPIC_COMPLETENESS_RULE)
    return config
