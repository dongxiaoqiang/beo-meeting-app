from copy import deepcopy
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import bad_request, forbidden
from app.domains.constants import MEETING_READINESS_CONFIG_KEY, PROCUREMENT_SCOPE_OPTIONS, TOPIC_COMPLETENESS_CONFIG_KEY
from app.domains.normalizers import (
    default_meeting_readiness_config,
    default_topic_completeness_config,
    normalize_meeting_readiness_config,
    normalize_procurement_scope,
    normalize_topic_completeness_config,
)
from app.models import AppConfig, User
from app.services.permissions import can_manage_config


class ConfigService:
    """系统配置应用服务。

    所有可配置评分规则都通过 AppConfig JSON 存储；读取时做归一化，写入时做严格校验。
    """

    def __init__(self, db: Session):
        self.db = db

    def system_config(self, user: User) -> dict[str, Any]:
        """读取后台配置页所需的完整配置。"""
        if not can_manage_config(user):
            raise forbidden()
        return {
            "meeting_readiness": self.get_meeting_readiness_config(),
            "topic_completeness": self.get_topic_completeness_config(),
            "procurement_scopes": list(PROCUREMENT_SCOPE_OPTIONS),
        }

    def get_meeting_readiness_config(self) -> dict[str, Any]:
        """读取会议准备度配置；缺失或脏数据回落到默认值。"""
        row = self._get_config(MEETING_READINESS_CONFIG_KEY)
        return normalize_meeting_readiness_config(row.value_json if row else default_meeting_readiness_config())

    def get_topic_completeness_config(self) -> dict[str, Any]:
        """读取 Topic 完善度配置；缺失或脏数据回落到默认值。"""
        row = self._get_config(TOPIC_COMPLETENESS_CONFIG_KEY)
        return normalize_topic_completeness_config(row.value_json if row else default_topic_completeness_config())

    def save_meeting_readiness_config(self, payload: dict[str, Any], user: User) -> dict[str, Any]:
        """保存会议准备度配置。"""
        if not can_manage_config(user):
            raise forbidden()
        config = normalize_meeting_readiness_config(payload)
        self._validate_weight_total(config["weights"], ("meeting_info", "topic_completeness"))
        self._validate_thresholds(config["thresholds"])
        self._upsert_config(MEETING_READINESS_CONFIG_KEY, config, user)
        return config

    def save_topic_completeness_config(self, scope: str, payload: dict[str, Any], user: User) -> dict[str, Any]:
        """保存单个采购方向的 Topic 完善度规则。"""
        if not can_manage_config(user):
            raise forbidden()
        normalized_scope = normalize_procurement_scope(scope)
        config = self.get_topic_completeness_config()
        rule = normalize_topic_completeness_config({"rules": {normalized_scope: payload}})["rules"][normalized_scope]
        self._validate_weight_total(rule["weights"], ("basic_info", "background_purpose", "attachment", "review"))
        self._validate_thresholds(rule["thresholds"])
        config["rules"][normalized_scope] = rule
        self._upsert_config(TOPIC_COMPLETENESS_CONFIG_KEY, config, user)
        return config

    def ensure_defaults(self, user: User | None = None) -> None:
        """初始化默认配置，重复执行保持幂等。"""
        if not self._get_config(MEETING_READINESS_CONFIG_KEY):
            self._upsert_config(MEETING_READINESS_CONFIG_KEY, default_meeting_readiness_config(), user)
        if not self._get_config(TOPIC_COMPLETENESS_CONFIG_KEY):
            self._upsert_config(TOPIC_COMPLETENESS_CONFIG_KEY, default_topic_completeness_config(), user)

    def _get_config(self, key: str) -> AppConfig | None:
        return self.db.query(AppConfig).filter(AppConfig.key == key).first()

    def _upsert_config(self, key: str, value: dict[str, Any], user: User | None) -> AppConfig:
        row = self._get_config(key)
        if not row:
            row = AppConfig(key=key, value_json={})
            self.db.add(row)
        row.value_json = deepcopy(value)
        row.updated_by = user.id if user else None
        self.db.commit()
        self.db.refresh(row)
        return row

    def _validate_weight_total(self, weights: dict[str, int], keys: tuple[str, ...]) -> None:
        total = sum(int(weights.get(key, 0)) for key in keys)
        if total != 100:
            raise bad_request("评分权重合计必须等于 100")

    def _validate_thresholds(self, thresholds: dict[str, int]) -> None:
        ready = int(thresholds.get("ready", 0))
        mostly_ready = int(thresholds.get("mostly_ready", 0))
        preparing = int(thresholds.get("preparing", 0))
        if not (100 >= ready > mostly_ready > preparing >= 0):
            raise bad_request("阈值必须满足：已就绪 > 基本就绪 > 准备中，且范围为 0-100")
