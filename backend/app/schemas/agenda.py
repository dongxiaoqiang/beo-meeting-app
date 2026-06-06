from pydantic import BaseModel, Field

from app.schemas.meeting import MeetingOut


class AgendaTopicOut(BaseModel):
    """议程看板 Topic DTO。

    左池和右栏都使用同一个结构，前端可以通过 kind/workflow_status 判断展示方式。
    """

    id: int
    title: str
    category: str
    procurement_scope: str
    owner: str
    background_len: int
    purpose_len: int
    duration_minutes: int
    attachment_count: int
    kind: str
    workflow_status: str
    present_order: int
    requester: str
    submitted_at: str | None
    planned_start_at: str | None = None
    planned_end_at: str | None = None
    readiness: dict


class AgendaIndexRow(BaseModel):
    """议程入口列表行。"""

    meeting: MeetingOut
    bound_count: int
    pool_count: int


class AgendaMeetingMeta(BaseModel):
    """议程看板中的会议摘要。"""

    meeting_no: str
    title: str
    status: str
    editable: bool
    updated_at: str
    planned_start_at: str | None = None
    planned_end_at: str | None = None
    agenda_lock_deadline_at: str | None = None
    agenda_locked_at: str | None = None
    agenda_lock_at: str | None = None


class AgendaBoardOut(BaseModel):
    """议程看板整体响应。"""

    meeting: AgendaMeetingMeta
    left_pool: list[AgendaTopicOut]
    right_column: list[AgendaTopicOut]


class AgendaActionItem(BaseModel):
    """议程 PATCH 中单个操作项。

    review_comment 在 approve 时表示审批意见，在 unbind 时表示移出议程理由。
    """

    id: int
    review_comment: str = Field(default="", max_length=2000)


class AgendaUpdateIn(BaseModel):
    """议程 PATCH 请求。

    expected_updated_at 用作乐观锁，防止两位主持人同时编排时互相覆盖。
    """

    expected_updated_at: str | None = None
    approve: list[AgendaActionItem] = Field(default_factory=list)
    unbind: list[AgendaActionItem] = Field(default_factory=list)
    reorder: list[int] = Field(default_factory=list)


class AgendaUpdateOut(BaseModel):
    """议程 PATCH 响应。"""

    ok: bool
    updated_at: str
    approved_ids: list[int]
    unbound_ids: list[int]
    final_order: list[int]
    skipped: list[dict]
