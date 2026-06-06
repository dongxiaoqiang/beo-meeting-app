from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.common import OrmSchema
from app.schemas.user import UserOut


class AuditLogOut(OrmSchema):
    """审计日志响应 DTO。

    审计日志用于追踪业务动作，不替代应用级运行日志；二者分别服务于业务追溯和系统排障。
    """

    id: int
    user_id: int | None
    username_snapshot: str | None
    display_name_snapshot: str | None
    role_snapshot: str | None
    action: str
    target_type: str | None
    target_id: int | None
    target_label: str | None
    request_method: str | None
    request_path: str | None
    ip_address: str | None
    user_agent: str | None
    metadata_json: dict[str, Any] | None
    created_at: datetime


class AuditLogPage(BaseModel):
    """审计日志分页响应。"""

    items: list[AuditLogOut]
    total: int
    page: int
    page_size: int


class ActivityEventIn(BaseModel):
    """前端活跃点击上报请求。"""

    event_type: str = Field(default="feature_click", max_length=40)
    feature_key: str = Field(default="", max_length=120)
    feature_name: str = Field(default="", max_length=200)
    module: str = Field(default="", max_length=80)
    route_path: str = Field(default="", max_length=255)
    target_type: str = Field(default="", max_length=80)
    target_id: str = Field(default="", max_length=80)
    metadata: dict[str, Any] = Field(default_factory=dict)


class UserCreate(BaseModel):
    """创建用户请求。"""

    username: str = Field(min_length=2, max_length=50)
    password: str = Field(min_length=6, max_length=100)
    display_name: str = Field(min_length=1, max_length=100)
    email: str = Field(default="", max_length=200)
    dept: str = Field(default="", max_length=100)
    role: str = "user"
    enabled: bool = True
    group_id: int | None = None


class UserUpdate(BaseModel):
    """更新用户基础信息请求。"""

    display_name: str = Field(min_length=1, max_length=100)
    email: str = Field(default="", max_length=200)
    dept: str = Field(default="", max_length=100)
    role: str = "user"
    enabled: bool = True
    group_id: int | None = None


class PasswordReset(BaseModel):
    """重置用户密码请求。"""

    password: str = Field(min_length=6, max_length=100)


class GroupCreate(BaseModel):
    """创建用户组请求。"""

    code: str = Field(default="", max_length=50)
    name: str = Field(min_length=1, max_length=100)
    is_admin_group: bool = False


class GroupUpdate(BaseModel):
    """更新用户组请求。"""

    name: str = Field(min_length=1, max_length=100)
    is_admin_group: bool = False


class UserPage(BaseModel):
    """用户列表响应。"""

    items: list[UserOut]
    total: int
    page: int = 1
    page_size: int = 10


class ScoringThresholds(BaseModel):
    """准备度分档阈值。"""

    ready: int
    mostly_ready: int
    preparing: int


class MeetingReadinessWeights(BaseModel):
    """会议准备度权重。"""

    meeting_info: int
    topic_completeness: int


class MeetingReadinessConfigIn(BaseModel):
    """会议准备度配置保存请求。"""

    weights: MeetingReadinessWeights
    thresholds: ScoringThresholds


class TopicCompletenessWeights(BaseModel):
    """Topic 完善度权重。"""

    basic_info: int
    background_purpose: int
    attachment: int
    review: int


class TopicCompletenessRuleIn(BaseModel):
    """单个采购方向的 Topic 完善度规则保存请求。"""

    weights: TopicCompletenessWeights
    thresholds: ScoringThresholds


class SystemConfigOut(BaseModel):
    """系统配置页初始数据。"""

    meeting_readiness: dict[str, Any]
    topic_completeness: dict[str, Any]
    procurement_scopes: list[str]
