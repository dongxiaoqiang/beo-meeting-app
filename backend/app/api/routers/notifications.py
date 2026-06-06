from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.api.responses import ok
from app.db.session import get_db
from app.models import User
from app.schemas.common import ListQueryIn
from app.schemas.notification import NotificationOut, NotificationPage
from app.services.notification_service import NotificationService


router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.post("/query")
def query_notifications(payload: ListQueryIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """JSON ????????????????? URL?"""
    filters = payload.filters or {}
    service = NotificationService(db)
    result = service.list_for_user(
        user,
        category=_text(filters.get("category")),
        title=_text(filters.get("title")),
        content=_text(filters.get("content")),
        target_type=_text(filters.get("target_type")),
        target_label=_text(filters.get("target_label")),
        read_status=_text(filters.get("read_status")),
        created_start=_datetime_start_or_none(_text(filters.get("created_start"))),
        created_end=_datetime_exclusive_end_or_none(_text(filters.get("created_end"))),
        page=payload.page,
        page_size=payload.page_size,
    )
    data = NotificationPage(
        items=[NotificationOut.model_validate(item) for item in result["items"]],
        total=result["total"],
        page=result["page"],
        page_size=result["page_size"],
        unread_count=service.unread_count(user),
    )
    return ok(data=data)


@router.get("/unread-count")
def unread_count(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """读取当前用户未读通知数，供顶部导航徽标使用。"""
    return ok(data={"unread_count": NotificationService(db).unread_count(user)})


@router.put("/read-all")
def mark_all_read(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """标记当前用户全部通知为已读。"""
    count = NotificationService(db).mark_all_read(user)
    return ok(data={"updated": count}, message="通知已全部标记为已读")


@router.post("/action-item-reminders")
def generate_action_item_reminders(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """生成当前用户行动项临期提醒。"""
    count = NotificationService(db).generate_action_item_due_reminders(user)
    return ok(data={"created": count}, message="行动项提醒已刷新")


@router.post("/meeting-reminders")
def generate_meeting_reminders(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """生成当前用户会议会前准备提醒。"""
    count = NotificationService(db).generate_meeting_preparation_reminders(user)
    return ok(data={"created": count}, message="会议提醒已刷新")


@router.put("/{notification_id}/read")
def mark_read(notification_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """标记单条通知为已读。"""
    notification = NotificationService(db).mark_read(notification_id, user)
    return ok(data=NotificationOut.model_validate(notification), message="通知已读")

def _text(value) -> str:
    """???????? JSON ?????"""
    return str(value or "").strip()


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
