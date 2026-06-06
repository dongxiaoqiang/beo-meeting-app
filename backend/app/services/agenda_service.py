from datetime import date, datetime, time, timedelta

from fastapi import HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.errors import bad_request, forbidden, not_found
from app.core.logging import get_app_logger
from app.core.time_utils import app_now
from app.domains.attachments import attachment_bucket_for_topic
from app.models import Meeting, Topic, User
from app.repositories.meeting_repository import MeetingRepository
from app.repositories.topic_repository import TopicRepository
from app.schemas.agenda import AgendaActionItem, AgendaUpdateIn
from app.services.attachment_storage import AttachmentStorage
from app.services.config_service import ConfigService
from app.services.permissions import can_access_agenda, can_manage_agenda
from app.services.readiness_service import ReadinessService
from app.services.notification_service import NotificationService
from app.services.meeting_state_machine import meeting_state_machine


# 只有草稿和准备中允许拖拽调整；实际审批进入会议仍由状态机限制为准备中。
AGENDA_EDITABLE_STATUSES = {"draft", "preparing"}
AGENDA_VISIBLE_STATUSES = {"draft", "preparing", "agenda_locked", "in_progress"}
logger = get_app_logger("agenda")


def utc_now() -> datetime:
    """生成与数据库 DateTime 字段兼容的系统业务时区 naive 时间。"""
    return app_now()


class AgendaService:
    """议程编排服务。

    该服务复刻旧系统左池/右栏模型，同时把审批、移出、排序作为一个事务处理。
    """

    def __init__(self, db: Session):
        self.db = db
        self.meetings = MeetingRepository(db)
        self.topics = TopicRepository(db)
        # 议程卡片的 Topic 完善度与会议详情共用同一套系统配置。
        config = ConfigService(db)
        self.readiness = ReadinessService(config.get_meeting_readiness_config(), config.get_topic_completeness_config())
        self.storage = AttachmentStorage()

    def list_rows(
        self,
        user: User,
        *,
        meeting_no: str = "",
        title: str = "",
        status: str = "",
        location_text: str = "",
        host_name: str = "",
        meeting_date_start: date | None = None,
        meeting_date_end: date | None = None,
        has_bound: str = "",
        has_pool: str = "",
    ) -> list[dict]:
        """查询议程入口会议。

        基础字段先下推到数据库过滤；议程数量和待编排池数量需要基于 Topic 规则计算，所以在行级聚合后再筛。
        """
        query = self.db.query(Meeting).filter(Meeting.status.in_(AGENDA_VISIBLE_STATUSES))
        if not can_access_agenda(user):
            query = query.filter(Meeting.host_user_id == user.id)
        if meeting_no:
            query = query.filter(Meeting.meeting_no.ilike(f"%{meeting_no}%"))
        if title:
            query = query.filter(Meeting.title.ilike(f"%{title}%"))
        if status in AGENDA_VISIBLE_STATUSES:
            query = query.filter(Meeting.status == status)
        if location_text:
            pattern = f"%{location_text}%"
            query = query.filter(or_(Meeting.room.ilike(pattern), Meeting.meeting_method.ilike(pattern)))
        if host_name:
            pattern = f"%{host_name}%"
            query = query.outerjoin(User, Meeting.host_user_id == User.id).filter(
                or_(Meeting.host_dept.ilike(pattern), User.display_name.ilike(pattern), User.username.ilike(pattern))
            )
        if meeting_date_start:
            query = query.filter(Meeting.planned_start_at >= datetime.combine(meeting_date_start, time.min))
        if meeting_date_end:
            query = query.filter(Meeting.planned_start_at < datetime.combine(meeting_date_end + timedelta(days=1), time.min))
        meetings = query.order_by(Meeting.planned_start_at.asc().nullslast(), Meeting.updated_at.asc()).all()

        rows: list[dict] = []
        for meeting in meetings:
            bound_count = self.topics.count_agenda_bound(meeting)
            pool_count = self.topics.count_agenda_pool(meeting)
            if has_bound == "yes" and bound_count <= 0:
                continue
            if has_bound == "no" and bound_count > 0:
                continue
            if has_pool == "yes" and pool_count <= 0:
                continue
            if has_pool == "no" and pool_count > 0:
                continue
            rows.append(
                {
                    "meeting": meeting,
                    "bound_count": bound_count,
                    "pool_count": pool_count,
                }
            )
        return rows

    def get_board(self, meeting_no: str, user: User) -> dict:
        meeting = self._manageable_meeting(meeting_no, user)
        right_column = self.topics.list_agenda_bound(meeting)
        topic_slots = self._topic_time_slots(meeting, right_column)
        return {
            "meeting": meeting,
            "editable": meeting.status in AGENDA_EDITABLE_STATUSES and can_manage_agenda(meeting, user),
            "left_pool": [self._serialize_topic(topic, meeting.id) for topic in self.topics.list_agenda_pool(meeting)],
            "right_column": [self._serialize_topic(topic, meeting.id, topic_slots.get(topic.id)) for topic in right_column],
        }

    def update_board(self, meeting_no: str, payload: AgendaUpdateIn, user: User) -> dict:
        meeting = self._manageable_meeting(meeting_no, user)
        if meeting.status not in AGENDA_EDITABLE_STATUSES:
            raise forbidden("会议状态不允许编辑议程")
        meeting_state_machine.assert_can_edit_agenda(meeting)
        current_updated_at = meeting.updated_at.isoformat()
        if payload.expected_updated_at and payload.expected_updated_at != current_updated_at:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail={"message": "议程已被其他人更新，请刷新后重试", "current_updated_at": current_updated_at},
            )

        approved_ids: list[int] = []
        unbound_ids: list[int] = []
        skipped: list[dict] = []
        folder_moves: list[tuple[int, str, str]] = []
        now = utc_now()

        for item in payload.approve:
            result = self._approve_from_pool(meeting, item, user.id, now, folder_moves)
            if result == "approved":
                approved_ids.append(item.id)
            elif isinstance(result, dict):
                skipped.append(result)

        for item in payload.unbind:
            result = self._unbind_from_agenda(meeting, item, now, folder_moves)
            if result == "unbound":
                unbound_ids.append(item.id)
            elif isinstance(result, dict):
                skipped.append(result)

        self.db.flush()
        final_order = self._apply_dense_order(meeting, payload.reorder)
        for topic_id, old_bucket, new_bucket in folder_moves:
            self.storage.move_topic_folder(topic_id, old_bucket, new_bucket)
        self._notify_agenda_changes(meeting, approved_ids, unbound_ids, user)
        meeting.updated_at = now
        self.db.commit()
        self.db.refresh(meeting)
        logger.info(
            "agenda_update meeting_no=%s user_id=%s approved=%s unbound=%s final_order=%s skipped=%s",
            meeting.meeting_no,
            user.id,
            approved_ids,
            unbound_ids,
            final_order,
            skipped,
        )
        return {
            "ok": True,
            "updated_at": meeting.updated_at.isoformat(),
            "approved_ids": approved_ids,
            "unbound_ids": unbound_ids,
            "final_order": final_order,
            "skipped": skipped,
        }

    def _manageable_meeting(self, meeting_no: str, user: User) -> Meeting:
        meeting = self.meetings.get_by_no(meeting_no)
        if not meeting:
            raise not_found("会议不存在")
        if not can_manage_agenda(meeting, user):
            raise forbidden()
        return meeting

    def _approve_from_pool(
        self,
        meeting: Meeting,
        item: AgendaActionItem,
        reviewer_id: int,
        now: datetime,
        folder_moves: list[tuple[int, str, str]],
    ):
        topic = self.db.get(Topic, item.id)
        if not topic or topic.meeting_id is not None:
            return {"id": item.id, "reason": "topic_unavailable"}
        meeting_state_machine.assert_can_approve_topic(meeting)
        if topic.workflow_status != "submitted":
            return {"id": item.id, "reason": "invalid_state"}
        if topic.requested_meeting_id not in (None, meeting.id):
            return {"id": item.id, "reason": "requested_other_meeting"}
        review_comment = item.review_comment.strip()
        if not review_comment:
            raise bad_request(f"Topic #{item.id} 缺少审批意见")
        old_bucket = attachment_bucket_for_topic(topic)
        topic.workflow_status = "approved"
        topic.requested_meeting_id = None
        topic.reviewed_by = reviewer_id
        topic.reviewed_at = now
        topic.review_comment = review_comment
        topic.meeting_id = meeting.id
        topic.present_order = self.topics.next_topic_order(meeting)
        folder_moves.append((topic.id, old_bucket, attachment_bucket_for_topic(topic)))
        return "approved"

    def _unbind_from_agenda(self, meeting: Meeting, item: AgendaActionItem, now: datetime, folder_moves: list[tuple[int, str, str]]):
        topic = self.db.get(Topic, item.id)
        if not topic or topic.meeting_id != meeting.id or topic.workflow_status != "approved":
            return {"id": item.id, "reason": "topic_unavailable"}
        reason = item.review_comment.strip()
        if not reason:
            raise bad_request(f"Topic #{item.id} 缺少移出理由")
        old_bucket = attachment_bucket_for_topic(topic)
        topic.workflow_status = "submitted"
        topic.submitted_at = now
        topic.meeting_id = None
        topic.requested_meeting_id = None
        topic.present_order = 0
        topic.reviewed_by = None
        topic.reviewed_at = None
        topic.review_comment = f"{topic.review_comment or ''}\n[{meeting.meeting_no} 移出议程] {reason}".strip()
        folder_moves.append((topic.id, old_bucket, attachment_bucket_for_topic(topic)))
        return "unbound"

    def _apply_dense_order(self, meeting: Meeting, reorder_ids: list[int]) -> list[int]:
        current_bound = self.topics.list_agenda_bound(meeting)
        current_ids = [topic.id for topic in current_bound]
        if reorder_ids:
            if set(reorder_ids) != set(current_ids):
                raise bad_request("排序列表与当前议程不一致，请刷新")
            ordered_ids = list(reorder_ids)
        else:
            ordered_ids = current_ids
        id_to_topic = {topic.id: topic for topic in current_bound}
        for index, topic_id in enumerate(ordered_ids, start=1):
            id_to_topic[topic_id].present_order = index
        return ordered_ids

    def _topic_time_slots(self, meeting: Meeting, topics: list[Topic]) -> dict[int, dict]:
        """按会议计划开始时间和 Topic 时长推算议程时间轴。"""
        if not meeting.planned_start_at:
            return {}
        cursor = meeting.planned_start_at
        slots: dict[int, dict] = {}
        for topic in topics:
            start = cursor
            end = start + timedelta(minutes=max(1, topic.duration_minutes or 1))
            slots[topic.id] = {"planned_start_at": start.isoformat(), "planned_end_at": end.isoformat()}
            cursor = end
        return slots

    def _serialize_topic(self, topic: Topic, meeting_id: int, slot: dict | None = None) -> dict:
        readiness = self.readiness.topic_completeness(topic)
        requester = topic.creator
        return {
            "id": topic.id,
            "title": topic.title,
            "category": topic.category or "",
            "procurement_scope": topic.procurement_scope or "",
            "owner": topic.owner or "",
            "background_len": len(topic.background or ""),
            "purpose_len": len(topic.purpose or ""),
            "duration_minutes": topic.duration_minutes,
            "attachment_count": len(topic.attachments),
            "kind": self._topic_kind(topic, meeting_id),
            "workflow_status": topic.workflow_status,
            "present_order": topic.present_order,
            "requester": requester.display_name if requester else "",
            "submitted_at": topic.submitted_at.isoformat() if topic.submitted_at else None,
            "planned_start_at": slot["planned_start_at"] if slot else None,
            "planned_end_at": slot["planned_end_at"] if slot else None,
            "readiness": {
                "score": readiness["score"],
                "missing": readiness["missing"],
                "review_passed": readiness["review_passed"],
            },
        }

    def _topic_kind(self, topic: Topic, meeting_id: int) -> str:
        if topic.workflow_status == "submitted":
            if topic.requested_meeting_id == meeting_id:
                return "target"
            if topic.requested_meeting_id is None:
                return "open"
        return "other"

    def _notify_agenda_changes(self, meeting: Meeting, approved_ids: list[int], unbound_ids: list[int], user: User) -> None:
        """议程编排变化后通知 Topic 提交人。"""
        service = NotificationService(self.db)
        for topic_id in approved_ids:
            topic = self.db.get(Topic, topic_id)
            if topic and topic.created_by and topic.created_by != user.id:
                service.create_for_user(
                    topic.created_by,
                    "Topic 已加入议程",
                    f"你的 Topic「{topic.title}」已加入 {meeting.meeting_no} 的会议议程。",
                    category="agenda",
                    target_type="topic",
                    target_id=topic.id,
                    target_label=topic.title,
                    link=f"/meetings/{meeting.meeting_no}",
                    commit=False,
                )
        for topic_id in unbound_ids:
            topic = self.db.get(Topic, topic_id)
            if topic and topic.created_by and topic.created_by != user.id:
                service.create_for_user(
                    topic.created_by,
                    "Topic 已移出议程",
                    f"你的 Topic「{topic.title}」已从 {meeting.meeting_no} 议程移出，请关注审批状态。",
                    category="agenda",
                    target_type="topic",
                    target_id=topic.id,
                    target_label=topic.title,
                    link=f"/topics/drafts/{topic.id}/edit",
                    commit=False,
                )
