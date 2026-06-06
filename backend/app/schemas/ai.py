from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.schemas.admin import AuditLogOut
from app.schemas.common import OrmSchema


class AIUserLiteOut(OrmSchema):
    """AI Workshop 列表里展示创建/更新人的轻量用户信息。"""

    id: int
    username: str
    display_name: str


class AIPromptIn(BaseModel):
    """AI Review Prompt 保存请求。"""

    name: str = Field(min_length=1, max_length=120)
    scope: str = "GLOBAL"
    special_label: str = ""
    review_goal: str = Field(min_length=1)
    focus_points: str = ""
    knowledge_sources: list[str] = Field(default_factory=list)
    output_options: dict[str, bool] = Field(default_factory=dict)
    is_active: bool = True
    is_default: bool = False


class AIPromptOut(OrmSchema):
    """AI Review Prompt 响应。"""

    id: int
    name: str
    scope: str
    special_label: str | None
    review_goal: str
    focus_points: str | None
    knowledge_sources: list[str]
    output_options: dict[str, Any]
    is_active: bool
    is_default: bool
    created_by: int | None
    updated_by: int | None
    created_at: datetime
    updated_at: datetime


class AIKnowHowIn(BaseModel):
    """Know-how 保存请求。"""

    scope: str
    content: str = Field(min_length=1)


class AIKnowHowOut(OrmSchema):
    """Know-how 响应。"""

    id: int
    scope: str
    content: str
    created_by: int | None
    updated_by: int | None
    created_at: datetime
    updated_at: datetime
    creator: AIUserLiteOut | None = None
    updater: AIUserLiteOut | None = None


class MaterialReviewIn(BaseModel):
    """手动材料 Review 请求。"""

    result: str = "needs_revision"
    score: int = 0
    summary: str = ""
    issues: str = ""
    suggestions: str = ""


class TopicMaterialReviewOut(OrmSchema):
    """Topic 材料 Review 响应。"""

    id: int
    topic_id: int
    source: str
    result: str
    score: int
    summary: str | None
    issues: str | None
    suggestions: str | None
    reviewed_by: int | None
    created_at: datetime
    knowhow_snapshot: list[dict[str, Any]]


class AIWorkshopState(BaseModel):
    """AI Workshop 初始页面数据。"""

    prompts: list[AIPromptOut]
    knowhow: list[AIKnowHowOut]
    scopes: list[str]
    history: list[AuditLogOut] = []
