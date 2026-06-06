from datetime import datetime

from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.errors import bad_request, forbidden, not_found
from app.domains.attachments import attachment_bucket_for_topic
from app.domains.constants import PROCUREMENT_SCOPE_OPTIONS, TOPIC_CATEGORY_OPTIONS
from app.domains.normalizers import normalize_procurement_scope, normalize_topic_category, normalize_topic_duration
from app.models import Meeting, MeetingActionItem, MeetingLiveState, MeetingParticipant, Topic, User
from app.models.mixins import utc_now
from app.repositories.meeting_repository import MeetingRepository
from app.repositories.topic_repository import TopicRepository
from app.schemas.meeting import MeetingCreate, MeetingUpdate
from app.services.config_service import ConfigService
from app.services.permissions import can_manage_meetings, can_review_meeting, can_view_meeting_detail, is_meeting_finished, meeting_permission_context, should_limit_meetings_to_own_approved_topics
from app.services.readiness_service import ReadinessService
from app.services.attachment_storage import AttachmentStorage
from app.services.notification_service import NotificationService
from app.services.meeting_state_machine import meeting_state_machine


class MeetingService:
    """会议应用服务。

    路由层只处理 HTTP 输入输出；会议可见性、准备度和状态变更规则集中在这里。
    """

    def __init__(self, db: Session):
        self.db = db
        self.meetings = MeetingRepository(db)
        self.topics = TopicRepository(db)
        self.storage = AttachmentStorage()
        # 准备度规则来自 AppConfig，避免会议列表和议程看板各自使用不同默认值。
        config = ConfigService(db)
        self.readiness = ReadinessService(config.get_meeting_readiness_config(), config.get_topic_completeness_config())

    def list_meetings(
        self,
        user: User,
        search: str = "",
        meeting_no: str = "",
        title: str = "",
        status: str = "",
        room: str = "",
        meeting_method: str = "",
        hoster_name: str = "",
        topic_category: str = "",
        procurement_scope: str = "",
        readiness_status: str = "",
        meeting_date_start=None,
        meeting_date_end=None,
        created_start=None,
        created_end=None,
    ) -> list[dict]:
        limit_user_id = user.id if should_limit_meetings_to_own_approved_topics(user) else None
        topic_category = topic_category if topic_category in TOPIC_CATEGORY_OPTIONS else ""
        procurement_scope = procurement_scope if procurement_scope in PROCUREMENT_SCOPE_OPTIONS else ""
        readiness_status = readiness_status if readiness_status in {"ready", "mostly_ready", "preparing", "risk", "not_started"} else ""
        meetings = self.meetings.list(
            search=search,
            meeting_no=meeting_no,
            title=title,
            status=status,
            room=room,
            meeting_method=meeting_method,
            hoster_name=hoster_name,
            topic_category=topic_category,
            procurement_scope=procurement_scope,
            meeting_date_start=meeting_date_start,
            meeting_date_end=meeting_date_end,
            created_start=created_start,
            created_end=created_end,
            limit_to_user_id=limit_user_id,
        )
        rows = []
        for meeting in meetings:
            permissions = meeting_permission_context(meeting, user)
            my_topic_count = self._my_topic_count(meeting, user)
            permissions = self._merge_own_topic_permission(permissions, my_topic_count)
            visible_topics = self.topics.list_for_meeting(meeting, user.id, reviewer=permissions.can_review, full_agenda=permissions.can_view)
            readiness = self.readiness.meeting_summary(meeting, visible_topics)
            if readiness_status and readiness["status_key"] != readiness_status:
                continue
            rows.append({"meeting": meeting, "readiness": readiness, "permissions": permissions.as_dict()})
        return rows

    def list_options(self, user: User) -> dict:
        """返回会议列表筛选项。"""
        if should_limit_meetings_to_own_approved_topics(user):
            rows = self.list_meetings(user)
            meetings = [row["meeting"] for row in rows]
            rooms = sorted({(meeting.room or "").strip() for meeting in meetings if (meeting.room or "").strip()})
            hosters = sorted({meeting.host_text for meeting in meetings if meeting.host_text})
        else:
            rooms = self.meetings.room_options()
            hosters = self.meetings.hoster_options()
        return {"rooms": rooms, "hosters": hosters}

    def list_candidates(self, user: User, limit: int = 200) -> list[dict]:
        """返回表单下拉使用的轻量会议候选项。
        候选接口只暴露 id、编号、标题、日期和状态，避免前端为了下拉框复用分页列表接口。
        """
        limit_user_id = user.id if should_limit_meetings_to_own_approved_topics(user) else None
        meetings = self.meetings.candidate_options(limit_to_user_id=limit_user_id, limit=limit)
        return [
            {
                "id": meeting.id,
                "meeting_no": meeting.meeting_no,
                "title": meeting.title,
                "meeting_date": meeting.meeting_date.isoformat() if meeting.meeting_date else None,
                "status": meeting.status,
            }
            for meeting in meetings
        ]

    def list_my_meetings(self, user: User) -> list[dict]:
        """按当前用户聚合“我的会议”。"""
        meeting_ids: set[int] = set()
        direct_rows = (
            self.db.query(Meeting.id)
            .filter(
                or_(
                    Meeting.created_by == user.id,
                    Meeting.host_user_id == user.id,
                    Meeting.organizer_user_id == user.id,
                    Meeting.recorder_user_id == user.id,
                )
            )
            .all()
        )
        meeting_ids.update(row[0] for row in direct_rows)
        participant_rows = (
            self.db.query(MeetingParticipant.meeting_id)
            .join(Meeting, Meeting.id == MeetingParticipant.meeting_id)
            .filter(MeetingParticipant.user_id == user.id)
            .filter(or_(Meeting.status == "completed", Meeting.actual_end_at.isnot(None)))
            .distinct()
            .all()
        )
        meeting_ids.update(row[0] for row in participant_rows if row[0])
        topic_rows = self.db.query(Topic.meeting_id).filter(Topic.meeting_id.isnot(None), Topic.created_by == user.id).distinct().all()
        meeting_ids.update(row[0] for row in topic_rows if row[0])
        action_rows = (
            self.db.query(MeetingActionItem.meeting_id)
            .filter(MeetingActionItem.owner_user_id == user.id)
            .distinct()
            .all()
        )
        meeting_ids.update(row[0] for row in action_rows if row[0])
        if not meeting_ids:
            return []
        meetings = (
            self.db.query(Meeting)
            .filter(Meeting.id.in_(meeting_ids))
            .order_by(Meeting.planned_start_at.desc().nullslast(), Meeting.updated_at.desc())
            .all()
        )
        rows: list[dict] = []
        for meeting in meetings:
            permissions = meeting_permission_context(meeting, user)
            my_topic_count = self._my_topic_count(meeting, user)
            permissions = self._merge_own_topic_permission(permissions, my_topic_count)
            visible_topics = self.topics.list_for_meeting(meeting, user.id, reviewer=permissions.can_review, full_agenda=permissions.can_view)
            my_action_count = self.db.query(MeetingActionItem).filter(MeetingActionItem.meeting_id == meeting.id, MeetingActionItem.owner_user_id == user.id).count()
            my_action_items = (
                self.db.query(MeetingActionItem)
                .filter(MeetingActionItem.meeting_id == meeting.id, MeetingActionItem.owner_user_id == user.id)
                .order_by(MeetingActionItem.due_at.asc().nullslast(), MeetingActionItem.updated_at.desc())
                .limit(5)
                .all()
            )
            pending_action_count = (
                self.db.query(MeetingActionItem)
                .filter(
                    MeetingActionItem.meeting_id == meeting.id,
                    MeetingActionItem.owner_user_id == user.id,
                    MeetingActionItem.status.in_(["todo", "doing", "overdue"]),
                )
                .count()
            )
            rows.append(
                {
                    "meeting": meeting,
                    "readiness": self.readiness.meeting_summary(meeting, visible_topics),
                    "role_labels": self._my_meeting_roles(meeting, user, my_topic_count, my_action_count, permissions.participant_after_finish),
                    "permissions": permissions.as_dict(),
                    "my_topic_count": my_topic_count,
                    "my_action_item_count": my_action_count,
                    "pending_action_item_count": pending_action_count,
                    "my_action_items": my_action_items,
                }
            )
        return rows

    def get_detail(self, meeting_no: str, user: User) -> dict:
        meeting = self.meetings.get_by_no(meeting_no)
        if not meeting:
            raise not_found("会议不存在")
        permissions = meeting_permission_context(meeting, user)
        my_topic_count = self._my_topic_count(meeting, user)
        permissions = self._merge_own_topic_permission(permissions, my_topic_count)
        if not permissions.can_view and not permissions.can_view_own_topics:
            raise forbidden()
        topics = self.topics.list_for_meeting(meeting, user.id, reviewer=permissions.can_review, full_agenda=permissions.can_view)
        pending_topics = self.topics.list_pending_for_meeting(meeting) if permissions.can_review else []
        # 会议详情页需要逐个 Topic 展示材料完整度，统一在服务层聚合，避免前端重复拼装规则。
        topic_readiness = {topic.id: self.readiness.topic_completeness(topic) for topic in [*topics, *pending_topics]}
        return {
            "meeting": meeting,
            "topics": topics,
            "pending_topics": pending_topics,
            "readiness": self.readiness.meeting_summary(meeting, topics),
            "topic_readiness": topic_readiness,
            "permissions": permissions.as_dict(),
        }

    def _merge_own_topic_permission(self, permissions, my_topic_count: int):
        """叠加“本人 Topic 范围”权限。

        会议级权限仍按参会人/主持人/管理员矩阵判断；当用户在该会议中也是 Topic 提报人时，
        允许其在会前查看自己的 Topic 和材料，但不开放整场会议、会后追踪或 Live 控制权限。
        """
        if my_topic_count <= 0 or permissions.can_view:
            return permissions
        from dataclasses import replace

        role_labels = list(permissions.role_labels)
        if "Topic 提报人" not in role_labels:
            role_labels.append("Topic 提报人")
        return replace(permissions, can_view_own_topics=True, role_labels=role_labels)

    def _my_topic_count(self, meeting: Meeting, user: User) -> int:
        """统计当前用户在会议中已进入议程的 Topic 数量。"""
        if not hasattr(self.db, "query"):
            return 0
        return self.db.query(Topic).filter(Topic.meeting_id == meeting.id, Topic.created_by == user.id).count()

    def create_meeting(self, payload: MeetingCreate, user: User) -> Meeting:
        if not can_manage_meetings(user):
            raise forbidden()
        host_user = self.db.get(User, payload.host_user_id) if payload.host_user_id else user
        if not host_user or host_user.role != "admin":
            host_user = user
        meeting = Meeting(
            meeting_no=Meeting.next_meeting_no(self.db),
            title=payload.title.strip(),
            planned_start_at=payload.planned_start_at,
            planned_end_at=payload.planned_end_at,
            actual_start_at=payload.actual_start_at,
            actual_end_at=payload.actual_end_at,
            timezone=(payload.timezone or "Asia/Shanghai").strip(),
            meeting_method=payload.meeting_method.strip(),
            room=payload.room.strip(),
            material_deadline_at=payload.material_deadline_at,
            review_deadline_at=payload.review_deadline_at,
            agenda_lock_deadline_at=payload.agenda_lock_deadline_at,
            host_dept=payload.host_dept.strip() or (host_user.dept or ""),
            # 新建会议默认进入准备中；状态推进统一走 MeetingStateMachine，避免表单直接跳状态。
            status="preparing",
            created_by=user.id,
            host_user_id=host_user.id,
            organizer_user_id=payload.organizer_user_id,
            recorder_user_id=payload.recorder_user_id,
        )
        self._validate_schedule(meeting)
        if not meeting.title:
            raise bad_request("会议标题不能为空")
        self.db.add(meeting)
        self.db.flush()
        self._sync_participants(meeting, payload.participant_user_ids)
        for index, item in enumerate(payload.topics or [], start=1):
            title = str(item.get("title") or "").strip()
            if not title:
                continue
            self.db.add(
                Topic(
                    meeting_id=meeting.id,
                    title=title,
                    category=normalize_topic_category(item.get("category")),
                    procurement_scope=normalize_procurement_scope(item.get("procurement_scope")),
                    owner=str(item.get("owner") or "").strip(),
                    background=str(item.get("background") or "").strip(),
                    purpose=str(item.get("purpose") or "").strip(),
                    duration_minutes=normalize_topic_duration(item.get("duration_minutes")),
                    present_order=int(item.get("present_order") or index),
                    status="pending",
                    workflow_status="approved",
                    created_by=user.id,
                )
            )
        self.db.flush()
        self._notify_meeting_participants(
            meeting,
            user,
            "会议已创建",
            f"{meeting.meeting_no} {meeting.title} 已创建，请关注会议时间、材料截止和议程安排。",
        )
        self.db.commit()
        self.db.refresh(meeting)
        return meeting

    def update_meeting(self, meeting_no: str, payload: MeetingUpdate, user: User) -> Meeting:
        if not can_manage_meetings(user):
            raise forbidden()
        meeting = self.meetings.get_by_no(meeting_no)
        if not meeting:
            raise not_found("会议不存在")
        meeting_state_machine.assert_can_edit_basic(meeting)
        meeting.title = payload.title.strip()
        meeting.planned_start_at = payload.planned_start_at
        meeting.planned_end_at = payload.planned_end_at
        meeting.actual_start_at = payload.actual_start_at
        meeting.actual_end_at = payload.actual_end_at
        meeting.timezone = (payload.timezone or "Asia/Shanghai").strip()
        meeting.meeting_method = payload.meeting_method.strip()
        meeting.room = payload.room.strip()
        meeting.material_deadline_at = payload.material_deadline_at
        meeting.review_deadline_at = payload.review_deadline_at
        meeting.agenda_lock_deadline_at = payload.agenda_lock_deadline_at
        meeting.host_dept = payload.host_dept.strip()
        if meeting.status in {"draft", "preparing"}:
            meeting.host_user_id = payload.host_user_id or meeting.host_user_id
            meeting.organizer_user_id = payload.organizer_user_id
            meeting.recorder_user_id = payload.recorder_user_id
        else:
            # 议程锁定后只允许调整会务信息和参会人，不允许改变主持/组织/纪要职责。
            meeting.recorder_user_id = payload.recorder_user_id
        self._validate_schedule(meeting)
        self._sync_participants(meeting, payload.participant_user_ids)
        metadata = {"title": meeting.title, "status": meeting.status}
        self._notify_meeting_participants(
            meeting,
            user,
            "会议信息已更新",
            f"{meeting.meeting_no} {meeting.title} 的会议时间、地点或参会信息已更新，请及时确认。",
        )
        self.db.commit()
        self.db.refresh(meeting)
        meeting._audit_metadata = metadata
        return meeting

    def apply_status_action(self, meeting_no: str, action: str, user: User) -> Meeting:
        """按业务动作推进会议状态。"""
        meeting = self.meetings.get_by_no(meeting_no)
        if not meeting:
            raise not_found("会议不存在")
        if not can_review_meeting(meeting, user):
            raise forbidden()
        previous_status = meeting.status
        agenda_topic_count = self.topics.count_agenda_bound(meeting)
        meeting_state_machine.transition(meeting, action, agenda_topic_count=agenda_topic_count)
        if action == "lock_agenda":
            self._notify_meeting_participants(
                meeting,
                user,
                "会议议程已锁定",
                f"{meeting.meeting_no} {meeting.title} 的议程已锁定，可进入会中页面准备展示。",
            )
        elif action == "unlock_agenda":
            self._notify_meeting_participants(
                meeting,
                user,
                "会议议程已解锁",
                f"{meeting.meeting_no} {meeting.title} 的议程已解锁，可继续调整议程。",
            )
        elif action == "start_meeting":
            if previous_status != "in_progress":
                self._notify_meeting_participants(
                    meeting,
                    user,
                    "会议已开始",
                    f"{meeting.meeting_no} {meeting.title} 已进入会中模式，请关注当前议程和现场记录。",
                )
        elif action == "end_meeting":
            completed_count = self.complete_topics(meeting)
            meeting._audit_metadata = {"title": meeting.title, "action": action, "status": meeting.status, "completed_topics": completed_count}
            self._notify_meeting_participants(
                meeting,
                user,
                "会议已结束",
                f"{meeting.meeting_no} {meeting.title} 已结束，请查看会议纪要和会后行动项。",
            )
        elif action == "cancel_meeting":
            self.release_topics(meeting, "已取消", user.id)
            self._notify_meeting_participants(
                meeting,
                user,
                "会议已取消",
                f"{meeting.meeting_no} {meeting.title} 已取消，相关 Topic 已进入后续处理流程。",
            )
        self.db.commit()
        self.db.refresh(meeting)
        if not hasattr(meeting, "_audit_metadata"):
            meeting._audit_metadata = {"title": meeting.title, "action": action, "status": meeting.status}
        return meeting

    def delete_meeting(self, meeting_no: str, user: User) -> dict:
        """删除会议，并按旧系统规则释放关联 Topic。"""
        if not can_manage_meetings(user):
            raise forbidden()
        meeting = self.meetings.get_by_no(meeting_no)
        if not meeting:
            raise not_found("会议不存在")
        metadata = {"title": meeting.title}
        rejected_count, reverted_count = self.release_topics(meeting, "已删除", user.id)
        if rejected_count:
            metadata["auto_rejected_topics"] = rejected_count
        if reverted_count:
            metadata["reverted_topics"] = reverted_count
        meeting_id = meeting.id
        meeting_label = meeting.meeting_no
        self.db.delete(meeting)
        self.db.commit()
        return {"id": meeting_id, "label": meeting_label, "metadata": metadata}

    def release_topics(self, meeting: Meeting, reason_suffix: str, reviewer_id: int) -> tuple[int, int]:
        """会议结束或删除时释放 Topic。

        已通过且绑定会议的 Topic 退回 submitted，等待后续会议重新认领；待审批且指定该会议的 Topic 自动驳回。
        """
        rejected = 0
        reverted = 0
        now = utc_now()
        label = meeting.meeting_no
        for topic in self.db.query(Topic).filter(Topic.meeting_id == meeting.id).all():
            old_bucket = attachment_bucket_for_topic(topic)
            topic.meeting_id = None
            topic.present_order = 0
            if topic.workflow_status == "approved":
                topic.workflow_status = "submitted"
                topic.requested_meeting_id = None
                topic.submitted_at = now
                topic.reviewed_by = None
                topic.reviewed_at = None
                topic.review_comment = f"{topic.review_comment or ''}\n[{label} {reason_suffix}] 已退回待审批".strip()
                reverted += 1
            self.storage.move_topic_folder(topic.id, old_bucket, attachment_bucket_for_topic(topic))
        submitted_topics = (
            self.db.query(Topic)
            .filter(Topic.requested_meeting_id == meeting.id, Topic.workflow_status == "submitted")
            .all()
        )
        for topic in submitted_topics:
            topic.workflow_status = "rejected"
            topic.requested_meeting_id = None
            topic.reviewed_by = reviewer_id
            topic.reviewed_at = now
            topic.review_comment = f"系统自动驳回：目标会议 {label} {reason_suffix}，请在草稿箱重新选择会议"
            rejected += 1
        for topic in (
            self.db.query(Topic)
            .filter(Topic.requested_meeting_id == meeting.id, Topic.workflow_status != "submitted")
            .all()
        ):
            topic.requested_meeting_id = None
        return rejected, reverted

    def complete_topics(self, meeting: Meeting) -> int:
        """会议完成时归档已进入议程的 Topic。

        删除/取消会议才释放 Topic；完成会议代表议题已经发生，应保留绑定关系并进入会后追踪。
        """
        completed = 0
        now = utc_now()
        if meeting.actual_end_at is None:
            meeting.actual_end_at = now
        self._stop_live_timer_on_complete(meeting, now)
        for topic in self.db.query(Topic).filter(Topic.meeting_id == meeting.id, Topic.workflow_status == "approved").all():
            if topic.status == "presenting":
                if topic.actual_duration_seconds is None:
                    self._finalize_topic_duration(topic, now, remaining_seconds=0)
                topic.status = "presented"
                completed += 1
            elif topic.status == "presented":
                completed += 1
            elif topic.status in {"pending", "ready", "scheduled"}:
                topic.status = "skipped"
        for topic in (
            self.db.query(Topic)
            .filter(Topic.requested_meeting_id == meeting.id, Topic.workflow_status == "submitted")
            .all()
        ):
            topic.workflow_status = "rejected"
            topic.requested_meeting_id = None
            topic.reviewed_at = now
            topic.review_comment = f"系统自动驳回：目标会议 {meeting.meeting_no} 已完成，请重新选择会议"
        return completed

    def _stop_live_timer_on_complete(self, meeting: Meeting, now: datetime) -> None:
        """会议结束时停止会中计时器，避免完成后的 Live 页面继续跳表。"""
        state = self.db.get(MeetingLiveState, meeting.id)
        if not state:
            return
        current_topic = self.db.get(Topic, state.current_topic_id) if state.current_topic_id else None
        if current_topic and current_topic.meeting_id == meeting.id and current_topic.status == "presenting":
            remaining = self._server_remaining_seconds(state, now)
            self._finalize_topic_duration(current_topic, now, remaining)
        state.running = 0
        state.timer_started_at = None
        state.timer_paused_remaining_seconds = 0
        state.updated_at = now

    def _server_remaining_seconds(self, state: MeetingLiveState, now: datetime) -> int:
        """基于服务端时间计算当前剩余秒数，避免依赖某个浏览器本地计时。"""
        remaining = state.timer_paused_remaining_seconds or 0
        if state.running and state.timer_started_at:
            remaining -= max(0, int((now - state.timer_started_at).total_seconds()))
        return remaining

    def _finalize_topic_duration(self, topic: Topic, now: datetime, remaining_seconds: int | None) -> None:
        """记录 Topic 实际汇报用时和超时秒数。"""
        planned_seconds = max(1, topic.duration_minutes or 1) * 60
        remaining = remaining_seconds if remaining_seconds is not None else 0
        actual_seconds = max(0, planned_seconds - remaining)
        if remaining < 0:
            actual_seconds = planned_seconds + abs(remaining)
        topic.actual_started_at = topic.actual_started_at or now
        topic.actual_finished_at = now
        topic.actual_duration_seconds = actual_seconds
        topic.overrun_seconds = max(0, actual_seconds - planned_seconds)

    def create_topic_in_meeting(self, meeting_no: str, payload, user: User) -> Topic:
        # 主持人直接在会议内新增的 Topic 视为已审批并绑定会议。
        meeting = self.meetings.get_by_no(meeting_no)
        if not meeting:
            raise not_found("会议不存在")
        if not can_review_meeting(meeting, user):
            raise forbidden()
        meeting_state_machine.assert_can_edit_agenda(meeting)
        topic = Topic(
            meeting_id=meeting.id,
            title=payload.title.strip(),
            category=normalize_topic_category(payload.category),
            procurement_scope=normalize_procurement_scope(payload.procurement_scope),
            owner=payload.owner.strip(),
            background=payload.background.strip(),
            purpose=payload.purpose.strip(),
            duration_minutes=normalize_topic_duration(payload.duration_minutes),
            present_order=self.topics.next_topic_order(meeting),
            status="pending",
            workflow_status="approved",
            created_by=user.id,
        )
        return self.topics.create(topic)

    def _my_meeting_roles(self, meeting: Meeting, user: User, my_topic_count: int, my_action_item_count: int, is_participant: bool = False) -> list[str]:
        """返回当前用户在会议中的业务身份标签。"""
        roles: list[str] = []
        if meeting.host_user_id == user.id:
            roles.append("主持人")
        if meeting.organizer_user_id == user.id:
            roles.append("组织人")
        if meeting.recorder_user_id == user.id:
            roles.append("纪要人")
        if meeting.created_by == user.id:
            roles.append("创建人")
        if my_topic_count:
            roles.append("Topic 提报人")
        if my_action_item_count:
            roles.append("行动项负责人")
        if is_participant:
            roles.append("参会人")
        return roles or ["相关人"]

    def _notify_meeting_participants(self, meeting: Meeting, actor: User, title: str, content: str) -> None:
        """通知会议相关人员。"""
        if not hasattr(self.db, "query"):
            return
        topic_creator_ids = [
            row[0]
            for row in self.db.query(Topic.created_by)
            .filter(Topic.meeting_id == meeting.id, Topic.created_by.isnot(None))
            .distinct()
            .all()
        ]
        user_ids = {
            meeting.created_by,
            meeting.host_user_id,
            meeting.organizer_user_id,
            meeting.recorder_user_id,
            *meeting.participant_user_ids,
            *topic_creator_ids,
        }
        NotificationService(self.db).notify_users(
            user_ids,
            title,
            content,
            category="meeting",
            target_type="meeting",
            target_id=meeting.id,
            target_label=meeting.meeting_no,
            link=f"/meetings/{meeting.meeting_no}",
            exclude_user_ids={actor.id},
            commit=False,
        )

    def _sync_participants(self, meeting: Meeting, user_ids: list[int] | None) -> None:
        """同步会议参会人。

        前端提交的是用户 ID 列表；服务层负责去重、过滤无效用户，并保留主持/组织/纪要人自己的业务字段。
        """
        normalized_ids = {int(user_id) for user_id in user_ids or [] if user_id}
        if not normalized_ids:
            meeting.participants.clear()
            return
        valid_ids = {
            row[0]
            for row in self.db.query(User.id)
            .filter(User.id.in_(normalized_ids), User.enabled.is_(True))
            .all()
        }
        existing_by_user_id = {item.user_id: item for item in meeting.participants}
        meeting.participants[:] = [existing_by_user_id[user_id] if user_id in existing_by_user_id else MeetingParticipant(user_id=user_id) for user_id in sorted(valid_ids)]

    def _is_participant(self, meeting: Meeting, user_id: int | None) -> bool:
        """判断用户是否为会议参会人。"""
        return bool(user_id and user_id in meeting.participant_user_ids)

    def _validate_schedule(self, meeting: Meeting) -> None:
        """校验会议时间顺序。"""
        if not meeting.planned_start_at:
            raise bad_request("计划开始时间不能为空")
        if meeting.planned_start_at and meeting.planned_end_at and meeting.planned_end_at <= meeting.planned_start_at:
            raise bad_request("会议计划结束时间必须晚于开始时间")
        if meeting.actual_start_at and meeting.actual_end_at and meeting.actual_end_at <= meeting.actual_start_at:
            raise bad_request("会议实际结束时间必须晚于开始时间")
        for field_name, value in {
            "材料截止时间": meeting.material_deadline_at,
            "Review 截止时间": meeting.review_deadline_at,
            "议程锁定计划时间": meeting.agenda_lock_deadline_at,
        }.items():
            if value and meeting.planned_end_at and value > meeting.planned_end_at:
                raise bad_request(f"{field_name}不能晚于会议计划结束时间")
