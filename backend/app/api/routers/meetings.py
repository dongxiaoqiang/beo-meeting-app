from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.api.responses import ok
from app.db.session import get_db
from app.models import User
from app.schemas.common import ListQueryIn
from app.schemas.meeting import (
    MeetingActionItemCreate,
    MeetingActionItemOut,
    MeetingActionItemStatusUpdate,
    MeetingActionItemUpdate,
    MeetingCreate,
    MeetingLiveStateOut,
    MeetingLiveStateUpdate,
    MeetingMinutesOut,
    MeetingMinutesUpsert,
    MeetingOut,
    MeetingPermissionOut,
    MeetingStatusAction,
    MeetingUpdate,
    MyMeetingOut,
    MyActionItemOut,
    TopicDecisionCreate,
    TopicDecisionOut,
)
from app.schemas.topic import TopicCreate, TopicOut
from app.services.audit_service import AuditService
from app.services.followup_service import FollowupService
from app.services.meeting_live_service import MeetingLiveService
from app.services.meeting_service import MeetingService
from app.services.minutes_service import MinutesService


router = APIRouter(prefix="/meetings", tags=["meetings"])


@router.post("/query")
def query_meetings(payload: ListQueryIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """JSON 查询会议列表。

    每个筛选字段保持独立，前端可按模块缓存 filters JSON，不再把查询条件拼进 URL。
    """
    filters = payload.filters or {}
    rows = MeetingService(db).list_meetings(
        user,
        meeting_no=_text(filters.get("meeting_no")),
        title=_text(filters.get("title")),
        status=_text(filters.get("status")),
        room=_text(filters.get("room")),
        meeting_method=_text(filters.get("meeting_method")),
        hoster_name=_text(filters.get("host_name")),
        topic_category=_text(filters.get("topic_category")),
        procurement_scope=_text(filters.get("procurement_scope")),
        readiness_status=_text(filters.get("readiness_status")),
        meeting_date_start=_date_or_none(_text(filters.get("meeting_date_start"))),
        meeting_date_end=_date_or_none(_text(filters.get("meeting_date_end"))),
        created_start=_datetime_start_or_none(_text(filters.get("created_start"))),
        created_end=_datetime_exclusive_end_or_none(_text(filters.get("created_end"))),
    )
    return ok(data=_meeting_page(rows, payload.page, payload.page_size))


@router.get("/options")
def meeting_options(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """会议列表筛选项。"""
    return ok(data=MeetingService(db).list_options(user))


@router.get("/candidates")
def meeting_candidates(
    limit: int = Query(default=200, ge=1, le=500),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """会议候选项，只服务表单下拉，不复用分页列表接口。"""
    return ok(data=MeetingService(db).list_candidates(user, limit=limit))


@router.post("/my/query")
def query_my_meetings(payload: ListQueryIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """JSON 查询我的会议。"""
    filters = payload.filters or {}
    rows = MeetingService(db).list_my_meetings(user)
    meeting_no = _text(filters.get("meeting_no")).lower()
    title = _text(filters.get("title")).lower()
    location_text = _text(filters.get("location_text")).lower()
    status = _text(filters.get("status"))
    my_role = _text(filters.get("my_role"))
    has_todo = _text(filters.get("has_todo"))
    start_date = _date_or_none(_text(filters.get("meeting_date_start")))
    end_date = _date_or_none(_text(filters.get("meeting_date_end")))
    if meeting_no:
        rows = [row for row in rows if meeting_no in (row["meeting"].meeting_no or "").lower()]
    if title:
        rows = [row for row in rows if title in (row["meeting"].title or "").lower()]
    if location_text:
        rows = [row for row in rows if location_text in (row["meeting"].location_text or "").lower()]
    if status:
        rows = [row for row in rows if row["meeting"].status == status]
    if my_role:
        rows = [row for row in rows if my_role in row["role_labels"]]
    if has_todo == "yes":
        rows = [row for row in rows if row["pending_action_item_count"] > 0]
    if has_todo == "no":
        rows = [row for row in rows if row["pending_action_item_count"] <= 0]
    if start_date:
        rows = [row for row in rows if row["meeting"].meeting_date and row["meeting"].meeting_date >= start_date]
    if end_date:
        rows = [row for row in rows if row["meeting"].meeting_date and row["meeting"].meeting_date <= end_date]
    return ok(data=_my_meeting_page(rows, payload.page, payload.page_size))


@router.post("")
def create_meeting(payload: MeetingCreate, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """创建会议。"""
    meeting = MeetingService(db).create_meeting(payload, user)
    AuditService(db).record(
        user=user,
        action="create_meeting",
        target_type="meeting",
        target_id=meeting.id,
        target_label=meeting.meeting_no,
        metadata={"title": meeting.title, "status": meeting.status},
        request=request,
    )
    return ok(data=MeetingOut.model_validate(meeting), message="会议已创建")


@router.get("/{meeting_no}")
def meeting_detail(meeting_no: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """会议详情。"""
    detail = MeetingService(db).get_detail(meeting_no, user)
    followup = FollowupService(db)
    live_state = detail["meeting"].live_state
    permissions = detail["permissions"]
    data = {
        "meeting": MeetingOut.model_validate(detail["meeting"]),
        "topics": [TopicOut.model_validate(topic) for topic in detail["topics"]],
        "pending_topics": [TopicOut.model_validate(topic) for topic in detail["pending_topics"]],
        "minutes": MeetingMinutesOut.model_validate(detail["meeting"].minutes) if permissions["can_view_followup"] and detail["meeting"].minutes else None,
        "live_state": MeetingLiveStateOut.model_validate(live_state) if live_state else None,
        "action_items": [MeetingActionItemOut.model_validate(item) for item in followup.list_action_items(meeting_no, user)] if permissions["can_view_followup"] else [],
        "decisions": [TopicDecisionOut.model_validate(item) for item in followup.list_decisions(meeting_no, user)] if permissions["can_view_followup"] else [],
        "readiness": detail["readiness"],
        "permissions": MeetingPermissionOut.model_validate(permissions),
        # 前端会议详情页按旧系统逐项展示 Topic 材料完整度。
        "topic_readiness": detail["topic_readiness"],
    }
    return ok(data=data)


@router.put("/{meeting_no}")
def update_meeting(meeting_no: str, payload: MeetingUpdate, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """更新会议。"""
    meeting = MeetingService(db).update_meeting(meeting_no, payload, user)
    AuditService(db).record(
        user=user,
        action="update_meeting",
        target_type="meeting",
        target_id=meeting.id,
        target_label=meeting.meeting_no,
        metadata=getattr(meeting, "_audit_metadata", {"title": meeting.title, "status": meeting.status}),
        request=request,
    )
    return ok(data=MeetingOut.model_validate(meeting), message="会议已更新")


@router.post("/{meeting_no}/status-action")
def meeting_status_action(
    meeting_no: str,
    payload: MeetingStatusAction,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """按业务动作推进会议状态。"""
    meeting = MeetingService(db).apply_status_action(meeting_no, payload.action, user)
    AuditService(db).record(
        user=user,
        action="update_meeting_status",
        target_type="meeting",
        target_id=meeting.id,
        target_label=meeting.meeting_no,
        metadata=getattr(meeting, "_audit_metadata", {"action": payload.action, "status": meeting.status}),
        request=request,
    )
    return ok(data=MeetingOut.model_validate(meeting), message="会议状态已更新")


@router.delete("/{meeting_no}")
def delete_meeting(meeting_no: str, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """删除会议。"""
    result = MeetingService(db).delete_meeting(meeting_no, user)
    AuditService(db).record(
        user=user,
        action="delete_meeting",
        target_type="meeting",
        target_id=result["id"],
        target_label=result["label"],
        metadata=result["metadata"],
        request=request,
    )
    return ok(data=result, message="会议已删除")


@router.post("/{meeting_no}/topics")
def create_topic_in_meeting(meeting_no: str, payload: TopicCreate, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """在会议内直接创建已通过 Topic。"""
    topic = MeetingService(db).create_topic_in_meeting(meeting_no, payload, user)
    AuditService(db).record(
        user=user,
        action="create_meeting_topic",
        target_type="topic",
        target_id=topic.id,
        target_label=topic.title,
        metadata={"meeting_no": meeting_no},
        request=request,
    )
    return ok(data=TopicOut.model_validate(topic), message="Topic 已创建")


@router.get("/{meeting_no}/minutes")
def get_minutes(meeting_no: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """读取会议纪要。"""
    MeetingService(db).get_detail(meeting_no, user)
    minutes = MinutesService(db).get_minutes(meeting_no)
    return ok(data=MeetingMinutesOut.model_validate(minutes) if minutes else None)


@router.put("/{meeting_no}/minutes")
def save_minutes(
    meeting_no: str,
    payload: MeetingMinutesUpsert,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """保存会议纪要。"""
    minutes = MinutesService(db).upsert_minutes(meeting_no, payload, user)
    AuditService(db).record(
        user=user,
        action="update_minutes",
        target_type="meeting",
        target_id=minutes.meeting_id,
        target_label=meeting_no,
        metadata={
            "summary_len": len(minutes.summary or ""),
            "decisions_len": len(minutes.decisions or ""),
            "action_items_len": len(minutes.action_items or ""),
        },
        request=request,
    )
    return ok(data=MeetingMinutesOut.model_validate(minutes), message="会议纪要已保存")


@router.get("/{meeting_no}/live")
def get_live_state(meeting_no: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """读取会中状态。"""
    state = MeetingLiveService(db).get_state(meeting_no, user)
    return ok(data=MeetingLiveStateOut.model_validate(state))


@router.put("/{meeting_no}/live")
def update_live_state(
    meeting_no: str,
    payload: MeetingLiveStateUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """推进会中状态。"""
    state = MeetingLiveService(db).update_state(meeting_no, payload, user)
    AuditService(db).record(
        user=user,
        action="update_live_state",
        target_type="meeting",
        target_label=meeting_no,
        metadata={"action": payload.action, "topic_id": payload.topic_id},
        request=request,
    )
    return ok(data=MeetingLiveStateOut.model_validate(state), message="会中状态已更新")


@router.post("/{meeting_no}/decisions")
def create_decision(
    meeting_no: str,
    payload: TopicDecisionCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """新增结构化 Topic 决议。"""
    decision = FollowupService(db).create_decision(meeting_no, payload, user)
    AuditService(db).record(
        user=user,
        action="create_topic_decision",
        target_type="meeting",
        target_label=meeting_no,
        metadata={"topic_id": payload.topic_id, "result": payload.result},
        request=request,
    )
    return ok(data=TopicDecisionOut.model_validate(decision), message="决议已记录")


@router.post("/{meeting_no}/action-items")
def create_action_item(
    meeting_no: str,
    payload: MeetingActionItemCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """新增会后行动项。"""
    item = FollowupService(db).create_action_item(meeting_no, payload, user)
    AuditService(db).record(
        user=user,
        action="create_action_item",
        target_type="meeting",
        target_label=meeting_no,
        metadata={"topic_id": payload.topic_id, "status": item.status},
        request=request,
    )
    return ok(data=MeetingActionItemOut.model_validate(item), message="行动项已创建")


@router.put("/{meeting_no}/action-items/{item_id}")
def update_action_item(
    meeting_no: str,
    item_id: int,
    payload: MeetingActionItemUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """更新会后行动项。"""
    item = FollowupService(db).update_action_item(meeting_no, item_id, payload, user)
    AuditService(db).record(
        user=user,
        action="update_action_item",
        target_type="meeting",
        target_label=meeting_no,
        metadata={"item_id": item_id, "status": item.status},
        request=request,
    )
    return ok(data=MeetingActionItemOut.model_validate(item), message="行动项已更新")


@router.patch("/{meeting_no}/action-items/{item_id}/status")
def update_my_action_item_status(
    meeting_no: str,
    item_id: int,
    payload: MeetingActionItemStatusUpdate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """负责人推进自己的会后行动项状态。"""
    item = FollowupService(db).update_my_action_item_status(meeting_no, item_id, payload, user)
    AuditService(db).record(
        user=user,
        action="update_my_action_item_status",
        target_type="meeting",
        target_label=meeting_no,
        metadata={"item_id": item_id, "status": item.status},
        request=request,
    )
    return ok(data=MeetingActionItemOut.model_validate(item), message="行动项状态已更新")


def _date_or_none(value: str):
    if not value:
        return None
    from datetime import datetime

    return datetime.strptime(value, "%Y-%m-%d").date()


def _datetime_start_or_none(value: str):
    if not value:
        return None
    from datetime import datetime, time

    return datetime.combine(datetime.strptime(value, "%Y-%m-%d").date(), time.min)


def _datetime_exclusive_end_or_none(value: str):
    if not value:
        return None
    from datetime import datetime, time, timedelta

    return datetime.combine(datetime.strptime(value, "%Y-%m-%d").date() + timedelta(days=1), time.min)


def _text(value) -> str:
    """把 JSON filters 中的空值统一转成去空格字符串，避免各接口重复判断 None。"""
    return str(value or "").strip()


def _meeting_page(rows: list[dict], page: int, page_size: int) -> dict:
    """会议列表分页序列化，确保所有会议列表返回同一结构。"""
    total = len(rows)
    safe_page = max(int(page or 1), 1)
    safe_page_size = min(max(int(page_size or 10), 1), 100)
    page_rows = rows[(safe_page - 1) * safe_page_size : safe_page * safe_page_size]
    data = [
        {
            "meeting": MeetingOut.model_validate(row["meeting"]),
            "readiness": row["readiness"],
            "permissions": MeetingPermissionOut.model_validate(row["permissions"]),
        }
        for row in page_rows
    ]
    return {"items": data, "total": total, "page": safe_page, "page_size": safe_page_size}


def _my_meeting_page(rows: list[dict], page: int, page_size: int) -> dict:
    """我的会议分页序列化，保留个人角色、待办和行动项摘要。"""
    total = len(rows)
    safe_page = max(int(page or 1), 1)
    safe_page_size = min(max(int(page_size or 10), 1), 100)
    page_rows = rows[(safe_page - 1) * safe_page_size : safe_page * safe_page_size]
    data = [
        MyMeetingOut(
            meeting=MeetingOut.model_validate(row["meeting"]),
            readiness=row["readiness"],
            permissions=MeetingPermissionOut.model_validate(row["permissions"]),
            role_labels=row["role_labels"],
            my_topic_count=row["my_topic_count"],
            my_action_item_count=row["my_action_item_count"],
            pending_action_item_count=row["pending_action_item_count"],
            my_action_items=[
                MyActionItemOut.model_validate(
                    {
                        **MeetingActionItemOut.model_validate(item).model_dump(),
                        "meeting_no": row["meeting"].meeting_no,
                        "meeting_title": row["meeting"].title,
                        "meeting_status": row["meeting"].status,
                        "meeting_finished": bool(row["meeting"].status == "completed" or row["meeting"].actual_end_at),
                    }
                )
                for item in row["my_action_items"]
            ],
        )
        for row in page_rows
    ]
    return {"items": data, "total": total, "page": safe_page, "page_size": safe_page_size}
