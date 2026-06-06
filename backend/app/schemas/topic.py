from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.attachment import AttachmentOut
from app.schemas.common import OrmSchema
from app.schemas.user import UserOut


class TopicCreate(BaseModel):
    """创建 Topic 草稿的请求。"""

    title: str = Field(min_length=1, max_length=200)
    category: str = "提案"
    procurement_scope: str = "IDP"
    owner: str = ""
    background: str = ""
    purpose: str = ""
    duration_minutes: int | str | None = None
    requested_meeting_id: int | None = None


class TopicUpdate(TopicCreate):
    """更新 Topic 基础信息的请求。"""

    status: str = "pending"


class TopicSubmit(BaseModel):
    """提交 Topic 审批时选择的目标会议。

    requested_meeting_id 为空表示开放提交，主持人可以在任一可编排会议的左池中认领。
    """

    requested_meeting_id: int | None = None


class TopicReview(BaseModel):
    """审批或驳回 Topic 的请求。"""

    review_comment: str = Field(default="", max_length=2000)
    meeting_id: int | None = None


class TopicShareCreate(BaseModel):
    """创建 Topic 查看授权的请求。"""

    user_id: int


class TopicOut(OrmSchema):
    """Topic 响应 DTO。"""

    id: int
    meeting_id: int | None
    requested_meeting_id: int | None
    created_by: int | None
    title: str
    category: str | None
    procurement_scope: str
    owner: str | None
    background: str | None
    purpose: str | None
    duration_minutes: int
    actual_started_at: datetime | None = None
    actual_finished_at: datetime | None = None
    actual_duration_seconds: int | None = None
    overrun_seconds: int = 0
    present_order: int
    status: str
    workflow_status: str
    submitted_at: datetime | None
    reviewed_by: int | None
    reviewed_at: datetime | None
    review_comment: str | None
    created_at: datetime
    updated_at: datetime
    attachments: list[AttachmentOut] = []


class TopicDraftOut(TopicOut):
    """草稿箱列表响应。

    旧系统草稿箱在列表中直接展示创建人、目标会议和完善度，新接口把这些页面聚合字段集中补齐。
    """

    creator_name: str | None = None
    target_meeting_no: str | None = None
    target_meeting_title: str | None = None
    readiness: dict | None = None


class TopicShareOut(OrmSchema):
    """Topic 查看授权响应 DTO。"""

    topic_id: int
    user_id: int
    granted_by: int | None
    created_at: datetime
    user: UserOut | None = None


class TopicShareState(BaseModel):
    """Topic 授权面板所需的完整状态。"""

    shares: list[TopicShareOut]
    candidates: list[UserOut]
    can_manage: bool


class TopicApprovalOut(TopicOut):
    """审批中心 Topic 响应。

    在基础 Topic 字段外补充申请人和目标会议摘要，前端无需再额外请求会议详情。
    """

    requester_name: str | None = None
    requested_meeting_no: str | None = None
    requested_meeting_title: str | None = None
