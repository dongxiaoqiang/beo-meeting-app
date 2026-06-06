from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.core.time_utils import normalize_to_app_naive
from app.schemas.common import OrmSchema
from app.schemas.topic import TopicOut


class MeetingBaseIn(BaseModel):
    """会议基础信息入参。

    入参只接收结构化字段：计划时间、会议方式、会议室、主持部门和主持账号。
    会议日期、地点展示、主持展示都由服务层派生，避免前端保存重复含义字段。
    """

    title: str = Field(min_length=1, max_length=200)
    planned_start_at: datetime | None = None
    planned_end_at: datetime | None = None
    actual_start_at: datetime | None = None
    actual_end_at: datetime | None = None
    timezone: str = "Asia/Shanghai"
    meeting_method: str = ""
    room: str = ""
    material_deadline_at: datetime | None = None
    review_deadline_at: datetime | None = None
    agenda_lock_deadline_at: datetime | None = None
    host_dept: str = ""
    host_user_id: int | None = None
    organizer_user_id: int | None = None
    recorder_user_id: int | None = None
    participant_user_ids: list[int] = Field(default_factory=list)

    @field_validator(
        "planned_start_at",
        "planned_end_at",
        "actual_start_at",
        "actual_end_at",
        "material_deadline_at",
        "review_deadline_at",
        "agenda_lock_deadline_at",
    )
    @classmethod
    def normalize_meeting_datetime(cls, value: datetime | None) -> datetime | None:
        """会议入参时间统一按中国时区落库。"""
        return normalize_to_app_naive(value)


class MeetingCreate(MeetingBaseIn):
    """创建会议请求。"""

    topics: list[dict] = Field(default_factory=list)


class MeetingUpdate(MeetingBaseIn):
    """更新会议请求。"""

    topics: list[dict] = Field(default_factory=list)


class MeetingOut(OrmSchema):
    id: int
    meeting_no: str
    title: str
    meeting_date: date | None
    planned_start_at: datetime | None
    planned_end_at: datetime | None
    actual_start_at: datetime | None
    actual_end_at: datetime | None
    timezone: str
    meeting_method: str | None
    room: str | None
    material_deadline_at: datetime | None
    review_deadline_at: datetime | None
    agenda_lock_deadline_at: datetime | None
    agenda_locked_at: datetime | None
    agenda_lock_at: datetime | None
    host_dept: str | None
    location_text: str
    host_text: str
    location: str | None
    host: str | None
    status: str
    created_by: int | None
    host_user_id: int | None
    organizer_user_id: int | None
    recorder_user_id: int | None
    participant_user_ids: list[int] = []
    participant_users: list[dict[str, Any]] = []
    created_at: datetime
    updated_at: datetime


class MeetingPermissionOut(BaseModel):
    """单场会议权限矩阵，前端按该对象控制按钮和只读状态。"""

    can_view: bool = False
    can_review: bool = False
    can_manage: bool = False
    can_manage_agenda: bool = False
    can_control_live: bool = False
    can_edit_minutes: bool = False
    can_manage_followup: bool = False
    can_view_followup: bool = False
    can_view_own_topics: bool = False
    is_participant: bool = False
    participant_after_finish: bool = False
    is_finished: bool = False
    role_labels: list[str] = Field(default_factory=list)


class MeetingDetail(MeetingOut):
    topics: list[TopicOut] = []


class MeetingMinutesOut(OrmSchema):
    """会议纪要响应 DTO。"""

    id: int
    meeting_id: int
    summary: str | None
    decisions: str | None
    action_items: str | None
    created_by: int | None
    created_at: datetime
    updated_at: datetime


class MeetingMinutesUpsert(BaseModel):
    """保存会议纪要请求。"""

    summary: str = ""
    decisions: str = ""
    action_items: str = ""


class MeetingLiveStateOut(OrmSchema):
    """会中状态响应。"""

    meeting_id: int
    current_topic_id: int | None
    running: int
    timer_started_at: datetime | None
    timer_paused_remaining_seconds: int | None
    updated_by: int | None
    updated_at: datetime


class MeetingLiveStateUpdate(BaseModel):
    """会中状态更新请求。

    action 控制会议和 Topic 推进，remaining_seconds 用于暂停或手动校准倒计时。
    """

    action: str = Field(pattern="^(set_topic|start_topic|pause_topic|finish_topic|skip_topic)$")
    topic_id: int | None = None
    remaining_seconds: int | None = None


class MeetingStatusAction(BaseModel):
    """会议状态动作请求。

    前端只提交业务动作，状态流转由后端统一控制。
    """

    action: str = Field(pattern="^(prepare|lock_agenda|unlock_agenda|start_meeting|end_meeting|cancel_meeting)$")


class TopicDecisionCreate(BaseModel):
    """新增 Topic 决议请求。"""

    topic_id: int | None = None
    decision_type: str = "general"
    content: str = Field(min_length=1, max_length=4000)
    result: str = "recorded"


class TopicDecisionOut(OrmSchema):
    """Topic 决议响应。"""

    id: int
    meeting_id: int
    topic_id: int | None
    decision_type: str
    content: str
    result: str
    created_by: int | None
    created_at: datetime


class MeetingActionItemCreate(BaseModel):
    """新增会后行动项请求。"""

    topic_id: int | None = None
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    owner: str = ""
    owner_user_id: int | None = None
    due_at: datetime | None = None
    status: str = "todo"

    @field_validator("due_at")
    @classmethod
    def normalize_due_at(cls, value: datetime | None) -> datetime | None:
        """行动项截止时间统一按中国时区落库。"""
        return normalize_to_app_naive(value)


class MeetingActionItemUpdate(BaseModel):
    """更新会后行动项请求。"""

    topic_id: int | None = None
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    owner: str = ""
    owner_user_id: int | None = None
    due_at: datetime | None = None
    status: str = "todo"

    @field_validator("due_at")
    @classmethod
    def normalize_due_at(cls, value: datetime | None) -> datetime | None:
        """行动项截止时间统一按中国时区落库。"""
        return normalize_to_app_naive(value)


class MeetingActionItemStatusUpdate(BaseModel):
    """行动项负责人更新状态请求。"""

    status: str = "doing"


class MeetingActionItemOut(OrmSchema):
    """会后行动项响应。"""

    id: int
    meeting_id: int
    topic_id: int | None
    title: str
    description: str | None
    owner: str | None
    owner_user_id: int | None
    due_at: datetime | None
    status: str
    closed_at: datetime | None
    created_by: int | None
    created_at: datetime
    updated_at: datetime


class MyActionItemOut(MeetingActionItemOut):
    """我的会议页使用的行动项 DTO，额外带上会议跳转信息。"""

    meeting_no: str
    meeting_title: str
    meeting_status: str
    meeting_finished: bool = False


class MyMeetingOut(BaseModel):
    """我的会议列表项。"""

    meeting: MeetingOut
    readiness: dict[str, Any]
    permissions: MeetingPermissionOut
    role_labels: list[str]
    my_topic_count: int
    my_action_item_count: int
    pending_action_item_count: int
    my_action_items: list[MyActionItemOut] = []
