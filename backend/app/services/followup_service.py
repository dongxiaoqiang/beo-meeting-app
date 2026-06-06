from datetime import datetime

from sqlalchemy.orm import Session

from app.core.time_utils import app_now
from app.core.errors import bad_request, forbidden, not_found
from app.models import MeetingActionItem, TopicDecision, User
from app.repositories.meeting_repository import MeetingRepository
from app.schemas.meeting import MeetingActionItemCreate, MeetingActionItemStatusUpdate, MeetingActionItemUpdate, TopicDecisionCreate
from app.services.permissions import can_review_meeting, can_update_own_action_item_after_meeting, can_view_meeting_followup
from app.services.notification_service import NotificationService
from app.services.meeting_state_machine import meeting_state_machine


def utc_now() -> datetime:
    """生成与数据库 DateTime 字段兼容的系统业务时区 naive 时间。"""
    return app_now()


class FollowupService:
    """会后追踪服务。

    纪要文本适合阅读，行动项和决议必须结构化，才能支撑负责人、截止日期和状态闭环。
    """

    def __init__(self, db: Session):
        self.db = db
        self.meetings = MeetingRepository(db)

    def list_action_items(self, meeting_no: str, user: User) -> list[MeetingActionItem]:
        meeting = self._visible_meeting(meeting_no, user)
        return meeting.action_items

    def create_action_item(self, meeting_no: str, payload: MeetingActionItemCreate, user: User) -> MeetingActionItem:
        meeting = self._manageable_meeting(meeting_no, user)
        meeting_state_machine.assert_can_edit_followup(meeting)
        item = MeetingActionItem(
            meeting_id=meeting.id,
            topic_id=payload.topic_id,
            title=payload.title.strip(),
            description=payload.description.strip(),
            owner=payload.owner.strip(),
            owner_user_id=payload.owner_user_id,
            due_at=payload.due_at,
            status=self._normalize_action_status(payload.status),
            created_by=user.id,
        )
        self._validate_topic(meeting.id, item.topic_id)
        self.db.add(item)
        self.db.flush()
        if item.owner_user_id and item.owner_user_id != user.id:
            NotificationService(self.db).create_for_user(
                item.owner_user_id,
                "新增会后行动项",
                f"你被分配了行动项「{item.title}」，来源会议：{meeting.meeting_no}。",
                category="followup",
                target_type="action_item",
                target_id=item.id,
                target_label=item.title,
                link=f"/meetings/{meeting.meeting_no}?view=followup",
                commit=False,
            )
        self.db.commit()
        self.db.refresh(item)
        return item

    def update_action_item(self, meeting_no: str, item_id: int, payload: MeetingActionItemUpdate, user: User) -> MeetingActionItem:
        meeting = self._manageable_meeting(meeting_no, user)
        meeting_state_machine.assert_can_edit_followup(meeting)
        item = self.db.get(MeetingActionItem, item_id)
        if not item or item.meeting_id != meeting.id:
            raise not_found("行动项不存在")
        previous_owner_user_id = item.owner_user_id
        previous_status = item.status
        item.topic_id = payload.topic_id
        item.title = payload.title.strip()
        item.description = payload.description.strip()
        item.owner = payload.owner.strip()
        item.owner_user_id = payload.owner_user_id
        item.due_at = payload.due_at
        next_status = self._normalize_action_status(payload.status)
        item.status = next_status
        item.closed_at = utc_now() if next_status in {"done", "closed"} and not item.closed_at else item.closed_at
        self._validate_topic(meeting.id, item.topic_id)
        self._notify_action_item_update(meeting.meeting_no, item, previous_owner_user_id, previous_status, user)
        self.db.commit()
        self.db.refresh(item)
        return item

    def update_my_action_item_status(self, meeting_no: str, item_id: int, payload: MeetingActionItemStatusUpdate, user: User) -> MeetingActionItem:
        """负责人更新自己的行动项状态。

        该入口只允许负责人推进状态，不允许改标题、负责人或截止日期，避免普通用户越权改会议跟踪内容。
        """
        meeting = self._meeting_by_no(meeting_no)
        item = self.db.get(MeetingActionItem, item_id)
        if not item or item.meeting_id != meeting.id:
            raise not_found("行动项不存在")
        if item.owner_user_id != user.id and not can_review_meeting(meeting, user):
            raise forbidden()
        if item.owner_user_id == user.id and not can_update_own_action_item_after_meeting(meeting, user):
            raise forbidden("会议结束后才可更新行动项状态")
        previous_status = item.status
        item.status = self._normalize_action_status(payload.status)
        if item.status in {"done", "closed"} and not item.closed_at:
            item.closed_at = utc_now()
        if item.status not in {"done", "closed"}:
            item.closed_at = None
        self._notify_action_item_update(meeting.meeting_no, item, item.owner_user_id, previous_status, user)
        self.db.commit()
        self.db.refresh(item)
        return item

    def list_decisions(self, meeting_no: str, user: User) -> list[TopicDecision]:
        meeting = self._visible_meeting(meeting_no, user)
        return (
            self.db.query(TopicDecision)
            .filter(TopicDecision.meeting_id == meeting.id)
            .order_by(TopicDecision.created_at.asc(), TopicDecision.id.asc())
            .all()
        )

    def create_decision(self, meeting_no: str, payload: TopicDecisionCreate, user: User) -> TopicDecision:
        meeting = self._manageable_meeting(meeting_no, user)
        meeting_state_machine.assert_can_edit_followup(meeting)
        self._validate_topic(meeting.id, payload.topic_id)
        decision = TopicDecision(
            meeting_id=meeting.id,
            topic_id=payload.topic_id,
            decision_type=(payload.decision_type or "general").strip(),
            content=payload.content.strip(),
            result=(payload.result or "recorded").strip(),
            created_by=user.id,
        )
        if not decision.content:
            raise bad_request("决议内容不能为空")
        self.db.add(decision)
        self.db.commit()
        self.db.refresh(decision)
        return decision

    def _visible_meeting(self, meeting_no: str, user: User):
        meeting = self._meeting_by_no(meeting_no)
        # 会后追踪是整场会议的结构化结果，不能通过 Topic 创建人或行动项负责人身份绕过整场会议权限。
        if not can_view_meeting_followup(meeting, user):
            raise forbidden()
        return meeting

    def _manageable_meeting(self, meeting_no: str, user: User):
        meeting = self._meeting_by_no(meeting_no)
        if not can_review_meeting(meeting, user):
            raise forbidden()
        return meeting

    def _meeting_by_no(self, meeting_no: str):
        """按会议号读取会议，不在这里做权限判断，调用方按具体业务入口校验。"""
        meeting = self.meetings.get_by_no(meeting_no)
        if not meeting:
            raise not_found("会议不存在")
        return meeting

    def _validate_topic(self, meeting_id: int, topic_id: int | None) -> None:
        if topic_id is None:
            return
        from app.models import Topic

        topic = self.db.get(Topic, topic_id)
        if not topic or topic.meeting_id != meeting_id:
            raise bad_request("关联 Topic 不属于当前会议")

    def _normalize_action_status(self, status: str) -> str:
        allowed = {"todo", "doing", "done", "overdue", "closed"}
        return status if status in allowed else "todo"

    def _notify_action_item_update(self, meeting_no: str, item: MeetingActionItem, previous_owner_user_id: int | None, previous_status: str, user: User) -> None:
        """行动项负责人或状态变化时发送站内通知。"""
        notifier = NotificationService(self.db)
        if item.owner_user_id and item.owner_user_id != previous_owner_user_id and item.owner_user_id != user.id:
            notifier.create_for_user(
                item.owner_user_id,
                "行动项负责人已更新",
                f"你被指定为行动项「{item.title}」负责人，来源会议：{meeting_no}。",
                category="followup",
                target_type="action_item",
                target_id=item.id,
                target_label=item.title,
                link=f"/meetings/{meeting_no}?view=followup",
                commit=False,
            )
        if item.status != previous_status and item.created_by and item.created_by != user.id:
            notifier.create_for_user(
                item.created_by,
                "行动项状态已更新",
                f"行动项「{item.title}」状态已更新为 {item.status}。",
                category="followup",
                target_type="action_item",
                target_id=item.id,
                target_label=item.title,
                link=f"/meetings/{meeting_no}?view=followup",
                commit=False,
            )
