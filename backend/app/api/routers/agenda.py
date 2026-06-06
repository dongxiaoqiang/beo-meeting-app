from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.api.responses import ok
from app.db.session import get_db
from app.models import User
from app.schemas.agenda import AgendaBoardOut, AgendaIndexRow, AgendaMeetingMeta, AgendaTopicOut, AgendaUpdateIn, AgendaUpdateOut
from app.schemas.common import ListQueryIn
from app.schemas.meeting import MeetingOut
from app.services.agenda_service import AgendaService
from app.services.audit_service import AuditService


router = APIRouter(prefix="/agenda", tags=["agenda"])


@router.post("/query")
def query_agenda_rows(payload: ListQueryIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """JSON 查询议程编排入口。

    议程入口也使用统一列表查询结构，字段分开提交，避免 URL query 越积越长。
    """
    filters = payload.filters or {}
    rows = AgendaService(db).list_rows(
        user,
        meeting_no=_text(filters.get("meeting_no")),
        title=_text(filters.get("title")),
        status=_text(filters.get("status")),
        location_text=_text(filters.get("location_text")),
        host_name=_text(filters.get("host_name")),
        meeting_date_start=_date_or_none(_text(filters.get("meeting_date_start"))),
        meeting_date_end=_date_or_none(_text(filters.get("meeting_date_end"))),
        has_bound=_text(filters.get("has_bound")),
        has_pool=_text(filters.get("has_pool")),
    )
    return ok(data=_agenda_page(rows, payload.page, payload.page_size))


@router.get("/{meeting_no}")
def agenda_board(meeting_no: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """读取单场会议的议程看板数据。"""
    board = AgendaService(db).get_board(meeting_no, user)
    meeting = board["meeting"]
    data = AgendaBoardOut(
        meeting=AgendaMeetingMeta(
            meeting_no=meeting.meeting_no,
            title=meeting.title,
            status=meeting.status,
            editable=board["editable"],
            updated_at=meeting.updated_at.isoformat(),
            planned_start_at=meeting.planned_start_at.isoformat() if meeting.planned_start_at else None,
            planned_end_at=meeting.planned_end_at.isoformat() if meeting.planned_end_at else None,
            agenda_lock_deadline_at=meeting.agenda_lock_deadline_at.isoformat() if meeting.agenda_lock_deadline_at else None,
            agenda_locked_at=meeting.agenda_locked_at.isoformat() if meeting.agenda_locked_at else None,
            agenda_lock_at=meeting.agenda_locked_at.isoformat() if meeting.agenda_locked_at else None,
        ),
        left_pool=[AgendaTopicOut(**topic) for topic in board["left_pool"]],
        right_column=[AgendaTopicOut(**topic) for topic in board["right_column"]],
    )
    return ok(data=data)


@router.patch("/{meeting_no}")
def update_agenda(meeting_no: str, payload: AgendaUpdateIn, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """批量审批、移出和排序议程。"""
    result = AgendaService(db).update_board(meeting_no, payload, user)
    AuditService(db).record(
        user=user,
        action="update_agenda",
        target_type="meeting",
        target_label=meeting_no,
        metadata={
            "approved_ids": result["approved_ids"],
            "unbound_ids": result["unbound_ids"],
            "final_order": result["final_order"],
            "skipped": result["skipped"],
        },
        request=request,
    )
    return ok(data=AgendaUpdateOut(**result), message="议程已保存")


def _text(value) -> str:
    """把 JSON filters 中的空值统一转成去空格字符串。"""
    return str(value or "").strip()


def _date_or_none(value: str):
    """解析 YYYY-MM-DD 日期筛选，空值保持 None。"""
    if not value:
        return None
    from datetime import datetime

    return datetime.strptime(value, "%Y-%m-%d").date()


def _agenda_page(rows: list[dict], page: int, page_size: int) -> dict:
    """议程入口分页序列化，保持与其他列表接口一致。"""
    total = len(rows)
    safe_page = max(int(page or 1), 1)
    safe_page_size = min(max(int(page_size or 10), 1), 100)
    page_rows = rows[(safe_page - 1) * safe_page_size : safe_page * safe_page_size]
    data = [
        AgendaIndexRow(
            meeting=MeetingOut.model_validate(row["meeting"]),
            bound_count=row["bound_count"],
            pool_count=row["pool_count"],
        )
        for row in page_rows
    ]
    return {"items": data, "total": total, "page": safe_page, "page_size": safe_page_size}
