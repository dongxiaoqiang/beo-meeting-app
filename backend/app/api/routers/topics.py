from datetime import datetime, time, timedelta

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.api.responses import ok
from app.db.session import get_db
from app.models import User
from app.schemas.common import ListQueryIn
from app.schemas.topic import (
    TopicApprovalOut,
    TopicCreate,
    TopicDraftOut,
    TopicOut,
    TopicReview,
    TopicShareCreate,
    TopicShareOut,
    TopicShareState,
    TopicSubmit,
    TopicUpdate,
)
from app.services.audit_service import AuditService
from app.services.topic_service import TopicService


router = APIRouter(prefix="/topics", tags=["topics"])


@router.post("/drafts/query")
def query_drafts(payload: ListQueryIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """JSON ?? Topic ?????????????????????"""
    filters = payload.filters or {}
    service = TopicService(db)
    topics = service.list_drafts(
        user,
        title=_text(filters.get("title")),
        owner=_text(filters.get("owner")),
        status=_text(filters.get("status")),
        procurement_scope=_text(filters.get("procurement_scope")),
        topic_category=_text(filters.get("topic_category")),
        creator_name=_text(filters.get("creator_name")),
        target_meeting_no=_text(filters.get("target_meeting_no")),
        created_start=_datetime_start_or_none(_text(filters.get("created_start"))),
        created_end=_datetime_exclusive_end_or_none(_text(filters.get("created_end"))),
        updated_start=_datetime_start_or_none(_text(filters.get("updated_start"))),
        updated_end=_datetime_exclusive_end_or_none(_text(filters.get("updated_end"))),
    )
    return ok(data=_draft_page(service, topics, payload.page, payload.page_size))


@router.get("/drafts/options")
def draft_options(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """读取草稿箱筛选项。"""
    return ok(data=TopicService(db).draft_options(user))


@router.post("/approvals/query")
def query_approvals(payload: ListQueryIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """JSON ?? Topic ??????? URL ??????????"""
    filters = payload.filters or {}
    topics = TopicService(db).list_approvals(
        user,
        title=_text(filters.get("title")),
        owner=_text(filters.get("owner")),
        procurement_scope=_text(filters.get("procurement_scope")),
        topic_category=_text(filters.get("topic_category")),
        requester_name=_text(filters.get("requester_name")),
        target_meeting_no=_text(filters.get("target_meeting_no")),
        submitted_start=_datetime_start_or_none(_text(filters.get("submitted_start"))),
        submitted_end=_datetime_exclusive_end_or_none(_text(filters.get("submitted_end"))),
    )
    return ok(data=_approval_page(topics, payload.page, payload.page_size))


@router.get("/{topic_id}")
def get_topic(topic_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """读取单个 Topic 详情，供旧系统独立草稿编辑页复刻使用。"""
    detail = TopicService(db).get_visible_topic_detail(topic_id, user)
    item = TopicDraftOut.model_validate(detail["topic"])
    item.creator_name = detail["creator_name"]
    item.target_meeting_no = detail["target_meeting_no"]
    item.target_meeting_title = detail["target_meeting_title"]
    item.readiness = detail["readiness"]
    return ok(
        data={
            "topic": item,
            "readiness": detail["readiness"],
            "share_state": TopicShareState(**detail["share_state"]),
        }
    )


@router.post("/drafts")
def create_draft(payload: TopicCreate, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """创建 Topic 草稿。"""
    topic = TopicService(db).create_draft(payload, user)
    AuditService(db).record(
        user=user,
        action="create_topic_draft",
        target_type="topic",
        target_id=topic.id,
        target_label=topic.title,
        metadata={"requested_meeting_id": topic.requested_meeting_id},
        request=request,
    )
    return ok(data=TopicOut.model_validate(topic), message="Topic 草稿已创建")


@router.put("/{topic_id}")
def update_topic(topic_id: int, payload: TopicUpdate, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """更新 Topic 草稿或被驳回的 Topic。"""
    topic = TopicService(db).update_topic(topic_id, payload, user)
    AuditService(db).record(
        user=user,
        action="update_topic",
        target_type="topic",
        target_id=topic.id,
        target_label=topic.title,
        metadata={"workflow_status": topic.workflow_status},
        request=request,
    )
    return ok(data=TopicOut.model_validate(topic), message="Topic 已更新")


@router.delete("/{topic_id}")
def delete_topic(topic_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """删除 Topic。"""
    result = TopicService(db).delete_topic(topic_id, user)
    AuditService(db).record(
        user=user,
        action="delete_topic",
        target_type="topic",
        target_id=result["id"],
        target_label=result["title"],
        metadata={"meeting_id": result["meeting_id"], "workflow_status": result["workflow_status"]},
        request=request,
    )
    return ok(data=result, message="Topic 已删除")


@router.post("/{topic_id}/submit")
def submit_topic(topic_id: int, payload: TopicSubmit, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """提交 Topic 进入审批。"""
    topic = TopicService(db).submit(topic_id, payload, user)
    AuditService(db).record(
        user=user,
        action="submit_topic",
        target_type="topic",
        target_id=topic.id,
        target_label=topic.title,
        metadata={"requested_meeting_id": topic.requested_meeting_id},
        request=request,
    )
    return ok(data=TopicOut.model_validate(topic), message="Topic 已提交")


@router.post("/{topic_id}/withdraw")
def withdraw_topic(topic_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """撤回已提交但未审批的 Topic。"""
    topic = TopicService(db).withdraw(topic_id, user)
    AuditService(db).record(
        user=user,
        action="withdraw_topic",
        target_type="topic",
        target_id=topic.id,
        target_label=topic.title,
        request=request,
    )
    return ok(data=TopicOut.model_validate(topic), message="Topic 已撤回")


@router.get("/{topic_id}/shares")
def topic_share_state(topic_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """读取 Topic 查看授权状态。"""
    state = TopicService(db).share_state(topic_id, user)
    return ok(data=TopicShareState(**state))


@router.post("/{topic_id}/shares")
def share_topic(
    topic_id: int,
    payload: TopicShareCreate,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """为 Topic 授权其他用户查看。"""
    share = TopicService(db).share_topic(topic_id, payload.user_id, user)
    AuditService(db).record(
        user=user,
        action="share_topic",
        target_type="topic",
        target_id=share.topic_id,
        target_label=share.topic.title if share.topic else str(share.topic_id),
        metadata={"shared_with": share.user.username if share.user else share.user_id},
        request=request,
    )
    return ok(data=TopicShareOut.model_validate(share), message="Topic 授权已保存")


@router.delete("/{topic_id}/shares/{target_user_id}")
def revoke_topic_share(
    topic_id: int,
    target_user_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """撤销 Topic 查看授权。"""
    share = TopicService(db).revoke_share(topic_id, target_user_id, user)
    AuditService(db).record(
        user=user,
        action="revoke_topic_share",
        target_type="topic",
        target_id=topic_id,
        target_label=share.topic.title if share.topic else str(topic_id),
        metadata={"revoked_from": share.user.username if share.user else target_user_id},
        request=request,
    )
    return ok(message="Topic 授权已撤销")


@router.post("/{topic_id}/approve")
def approve_topic(topic_id: int, payload: TopicReview, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """审批通过 Topic 并加入会议议程。"""
    topic = TopicService(db).approve(topic_id, payload, user)
    AuditService(db).record(
        user=user,
        action="approve_topic",
        target_type="topic",
        target_id=topic.id,
        target_label=topic.title,
        metadata={"meeting_id": topic.meeting_id, "review_comment": topic.review_comment},
        request=request,
    )
    return ok(data=TopicOut.model_validate(topic), message="Topic 已通过")


@router.post("/{topic_id}/reject")
def reject_topic(topic_id: int, payload: TopicReview, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """驳回 Topic。"""
    topic = TopicService(db).reject(topic_id, payload, user)
    AuditService(db).record(
        user=user,
        action="reject_topic",
        target_type="topic",
        target_id=topic.id,
        target_label=topic.title,
        metadata={"review_comment": topic.review_comment},
        request=request,
    )
    return ok(data=TopicOut.model_validate(topic), message="Topic 已驳回")


def _datetime_start_or_none(value: str):
    if not value:
        return None
    return datetime.combine(datetime.strptime(value, "%Y-%m-%d").date(), time.min)


def _datetime_exclusive_end_or_none(value: str):
    if not value:
        return None
    return datetime.combine(datetime.strptime(value, "%Y-%m-%d").date() + timedelta(days=1), time.min)


def _text(value) -> str:
    """统一清洗 JSON 查询字段，路由层只负责入参规整。"""
    return str(value or "").strip()


def _draft_page(service: TopicService, topics: list, page: int, page_size: int) -> dict:
    """草稿箱分页序列化，补齐创建人、目标会议和完善度。"""
    total = len(topics)
    safe_page = max(int(page or 1), 1)
    safe_page_size = min(max(int(page_size or 10), 1), 100)
    page_topics = topics[(safe_page - 1) * safe_page_size : safe_page * safe_page_size]
    data = []
    for topic in page_topics:
        extra = service.draft_item(topic)
        item = TopicDraftOut.model_validate(topic)
        item.creator_name = extra["creator_name"]
        item.target_meeting_no = extra["target_meeting_no"]
        item.target_meeting_title = extra["target_meeting_title"]
        item.readiness = extra["readiness"]
        data.append(item)
    return {"items": data, "total": total, "page": safe_page, "page_size": safe_page_size}


def _approval_page(topics: list, page: int, page_size: int) -> dict:
    """审批列表分页序列化，保留申请人和目标会议摘要。"""
    total = len(topics)
    safe_page = max(int(page or 1), 1)
    safe_page_size = min(max(int(page_size or 10), 1), 100)
    page_topics = topics[(safe_page - 1) * safe_page_size : safe_page * safe_page_size]
    data = []
    for topic in page_topics:
        item = TopicApprovalOut.model_validate(topic)
        item.requester_name = topic.creator.display_name if topic.creator else None
        item.requested_meeting_no = topic.requested_meeting.meeting_no if topic.requested_meeting else None
        item.requested_meeting_title = topic.requested_meeting.title if topic.requested_meeting else None
        data.append(item)
    return {"items": data, "total": total, "page": safe_page, "page_size": safe_page_size}
