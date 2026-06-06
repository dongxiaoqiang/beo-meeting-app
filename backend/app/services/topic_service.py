import shutil
from datetime import datetime

from sqlalchemy.orm import Session

from app.core.errors import bad_request, forbidden, not_found
from app.core.logging import get_app_logger
from app.core.time_utils import app_now
from app.domains.attachments import attachment_bucket_for_topic
from app.domains.constants import PROCUREMENT_SCOPE_OPTIONS, TOPIC_CATEGORY_OPTIONS
from app.domains.normalizers import normalize_procurement_scope, normalize_topic_category, normalize_topic_duration, normalize_topic_status
from app.models import Group, Meeting, Topic, TopicShare, User
from app.repositories.meeting_repository import MeetingRepository
from app.repositories.topic_repository import TopicRepository
from app.repositories.user_repository import UserRepository
from app.schemas.topic import TopicCreate, TopicReview, TopicSubmit, TopicUpdate
from app.services.attachment_storage import AttachmentStorage
from app.services.config_service import ConfigService
from app.services.permissions import can_delete_topic, can_edit_topic, can_manage_meetings, can_review_meeting, can_share_topic, can_view_topic
from app.services.readiness_service import ReadinessService
from app.services.notification_service import NotificationService
from app.services.meeting_state_machine import meeting_state_machine


logger = get_app_logger("topic")


def utc_now() -> datetime:
    """生成与数据库 DateTime 字段兼容的系统业务时区 naive 时间。"""
    return app_now()


class TopicService:
    """Topic 工作流服务。

    这里集中维护 draft -> submitted -> approved/rejected/withdrawn 的状态机，路由层只负责 HTTP 入参出参。
    """

    def __init__(self, db: Session):
        self.db = db
        self.topics = TopicRepository(db)
        self.meetings = MeetingRepository(db)
        self.users = UserRepository(db)
        self.storage = AttachmentStorage()
        if db is not None:
            config = ConfigService(db)
            self.readiness = ReadinessService(config.get_meeting_readiness_config(), config.get_topic_completeness_config())
        else:
            # 契约单测会传入空 db 并替换仓储，默认评分规则足够覆盖这类纯业务测试。
            self.readiness = ReadinessService()

    def list_drafts(
        self,
        user: User,
        search: str = "",
        title: str = "",
        owner: str = "",
        status: str = "",
        procurement_scope: str = "",
        topic_category: str = "",
        creator_name: str = "",
        target_meeting_no: str = "",
        created_start=None,
        created_end=None,
        updated_start=None,
        updated_end=None,
    ) -> list[Topic]:
        """按旧系统草稿箱筛选项查询 Topic。"""
        status = status if status in {"draft", "submitted", "approved", "rejected", "withdrawn"} else ""
        procurement_scope = procurement_scope if procurement_scope in PROCUREMENT_SCOPE_OPTIONS else ""
        topic_category = topic_category if topic_category in TOPIC_CATEGORY_OPTIONS else ""
        return self.topics.list_drafts_for_user(
            user.id,
            include_shared=True,
            include_all=user.role == "admin",
            search=search,
            title=title,
            owner=owner,
            status=status,
            procurement_scope=procurement_scope,
            topic_category=topic_category,
            creator_name=creator_name,
            target_meeting_no=target_meeting_no,
            created_start=created_start,
            created_end=created_end,
            updated_start=updated_start,
            updated_end=updated_end,
        )

    def draft_options(self, user: User) -> dict:
        """返回草稿箱筛选选项。"""
        topics = self.topics.list_drafts_for_user(user.id, include_shared=True, include_all=user.role == "admin")
        creator_options = sorted({topic.creator.display_name for topic in topics if topic.creator})
        target_meeting_options = sorted(
            {
                (topic.requested_meeting.meeting_no if topic.requested_meeting else (topic.meeting.meeting_no if topic.meeting else None))
                for topic in topics
            }
            - {None}
        )
        return {"creator_options": creator_options, "target_meeting_options": target_meeting_options}

    def draft_item(self, topic: Topic) -> dict:
        """补齐草稿箱页面需要的聚合字段。"""
        target_meeting = topic.requested_meeting or topic.meeting
        return {
            "topic": topic,
            "creator_name": topic.creator.display_name if topic.creator else None,
            "target_meeting_no": target_meeting.meeting_no if target_meeting else None,
            "target_meeting_title": target_meeting.title if target_meeting else None,
            "readiness": self.readiness.topic_completeness(topic),
        }

    def get_visible_topic_detail(self, topic_id: int, user: User) -> dict:
        """读取单个 Topic 的编辑页详情。
        独立草稿编辑页需要同时展示 Topic、完整度和授权状态，权限仍统一走 can_view_topic。
        """
        topic = self.topics.get(topic_id)
        if not topic:
            raise not_found("Topic 不存在")
        if not can_view_topic(topic, user):
            raise forbidden()
        extra = self.draft_item(topic)
        share_state = self.share_state(topic_id, user)
        return {**extra, "share_state": share_state}

    def list_approvals(
        self,
        user: User,
        search: str = "",
        title: str = "",
        owner: str = "",
        procurement_scope: str = "",
        topic_category: str = "",
        requester_name: str = "",
        target_meeting_no: str = "",
        submitted_start=None,
        submitted_end=None,
    ) -> list[Topic]:
        """审批中心列表。

        CRM/admin 可以处理所有待审批 Topic；其他用户只看自己主持会议的申请。
        """
        scope = procurement_scope if procurement_scope in PROCUREMENT_SCOPE_OPTIONS else ""
        category = topic_category if topic_category in TOPIC_CATEGORY_OPTIONS else ""
        host_user_id = None if can_manage_meetings(user) else user.id
        if hasattr(self.topics, "list_submitted_query"):
            # 真实仓储走专项查询接口，按标题、汇报人、提交人、目标会议等独立字段过滤。
            topics = self.topics.list_submitted_query(
                host_user_id=host_user_id,
                title=title or search,
                owner=owner,
                procurement_scope=scope,
                topic_category=category,
                requester_name=requester_name.strip(),
                target_meeting_no=target_meeting_no.strip(),
                submitted_start=submitted_start,
                submitted_end=submitted_end,
            )
        else:
            # 单元测试使用轻量假仓储时保留原 list_submitted 契约，避免测试桩也被迫实现查询细节。
            topics = self.topics.list_submitted(host_user_id=host_user_id)
        if host_user_id is not None and not topics:
            raise forbidden()
        return topics

    def create_draft(self, payload: TopicCreate, user: User) -> Topic:
        meeting = self._selectable_meeting(payload.requested_meeting_id)
        topic = Topic(
            requested_meeting_id=meeting.id if meeting else None,
            created_by=user.id,
            title=payload.title.strip(),
            category=normalize_topic_category(payload.category),
            procurement_scope=normalize_procurement_scope(payload.procurement_scope),
            owner=payload.owner.strip(),
            background=payload.background.strip(),
            purpose=payload.purpose.strip(),
            duration_minutes=normalize_topic_duration(payload.duration_minutes),
            present_order=0,
            status="pending",
            workflow_status="draft",
        )
        if not topic.title:
            raise bad_request("Topic 标题不能为空")
        created = self.topics.create(topic)
        logger.info("topic_create_draft topic_id=%s user_id=%s title=%s", created.id, user.id, created.title)
        return created

    def update_topic(self, topic_id: int, payload: TopicUpdate, user: User) -> Topic:
        topic = self.topics.get(topic_id)
        if not topic:
            raise not_found("Topic 不存在")
        if not can_edit_topic(topic, user):
            raise forbidden()
        self._assert_topic_mutable_by_meeting_state(topic)
        old_bucket = attachment_bucket_for_topic(topic)
        meeting = self._selectable_meeting(payload.requested_meeting_id)
        topic.requested_meeting_id = meeting.id if meeting else None
        topic.title = payload.title.strip()
        topic.category = normalize_topic_category(payload.category)
        topic.procurement_scope = normalize_procurement_scope(payload.procurement_scope)
        topic.owner = payload.owner.strip()
        topic.background = payload.background.strip()
        topic.purpose = payload.purpose.strip()
        topic.duration_minutes = normalize_topic_duration(payload.duration_minutes)
        topic.status = normalize_topic_status(payload.status)
        self.storage.move_topic_folder(topic.id, old_bucket, attachment_bucket_for_topic(topic))
        self.db.commit()
        self.db.refresh(topic)
        logger.info("topic_update topic_id=%s user_id=%s workflow_status=%s", topic.id, user.id, topic.workflow_status)
        return topic

    def delete_topic(self, topic_id: int, user: User) -> dict:
        """删除 Topic，并清理附件目录。

        删除权限与旧系统一致：管理员、会议主持人/CRM 可删除会议内 Topic；创建人只能删除草稿、驳回、撤回状态。
        """
        topic = self.topics.get(topic_id)
        if not topic:
            raise not_found("Topic 不存在")
        if not can_delete_topic(topic, user):
            raise forbidden()
        self._assert_topic_mutable_by_meeting_state(topic, agenda_operation=True)
        result = {"id": topic.id, "title": topic.title, "meeting_id": topic.meeting_id, "workflow_status": topic.workflow_status}
        shutil.rmtree(self.storage.topic_dir(topic), ignore_errors=True)
        self.db.delete(topic)
        self.db.commit()
        logger.info("topic_delete topic_id=%s user_id=%s", result["id"], user.id)
        return result

    def submit(self, topic_id: int, payload: TopicSubmit, user: User) -> Topic:
        topic = self.topics.get(topic_id)
        if not topic:
            raise not_found("Topic 不存在")
        if topic.created_by != user.id or topic.workflow_status not in {"draft", "rejected", "withdrawn"}:
            raise forbidden()
        old_bucket = attachment_bucket_for_topic(topic)
        meeting = self._selectable_meeting(payload.requested_meeting_id)
        topic.requested_meeting_id = meeting.id if meeting else None
        topic.workflow_status = "submitted"
        topic.submitted_at = utc_now()
        topic.reviewed_by = None
        topic.reviewed_at = None
        topic.review_comment = ""
        # 提交时如果从开放草稿改成指定会议，需要把已有附件同步迁移到新的会议桶。
        self.storage.move_topic_folder(topic.id, old_bucket, attachment_bucket_for_topic(topic))
        self.db.commit()
        self.db.refresh(topic)
        self._notify_topic_submitted(topic, user)
        logger.info("topic_submit topic_id=%s user_id=%s requested_meeting_id=%s", topic.id, user.id, topic.requested_meeting_id)
        return topic

    def withdraw(self, topic_id: int, user: User) -> Topic:
        topic = self.topics.get(topic_id)
        if not topic:
            raise not_found("Topic 不存在")
        if topic.created_by != user.id or topic.workflow_status != "submitted":
            raise forbidden()
        topic.workflow_status = "withdrawn"
        self.db.commit()
        self.db.refresh(topic)
        logger.info("topic_withdraw topic_id=%s user_id=%s", topic.id, user.id)
        return topic

    def approve(self, topic_id: int, payload: TopicReview, user: User) -> Topic:
        topic = self.topics.get(topic_id)
        if not topic:
            raise not_found("Topic 不存在")
        meeting = self._review_target_meeting(topic, payload.meeting_id)
        if not can_review_meeting(meeting, user):
            raise forbidden()
        if topic.workflow_status != "submitted":
            raise bad_request("只有已提交的 Topic 可以审批通过")
        if topic.requested_meeting_id not in (None, meeting.id):
            raise bad_request("Topic 指定了其他会议，不能加入当前会议")
        meeting_state_machine.assert_can_approve_topic(meeting)
        old_bucket = attachment_bucket_for_topic(topic)
        topic.meeting_id = meeting.id
        topic.requested_meeting_id = None
        topic.workflow_status = "approved"
        topic.reviewed_by = user.id
        topic.reviewed_at = utc_now()
        topic.review_comment = payload.review_comment.strip()
        topic.present_order = self.topics.next_topic_order(meeting)
        # 开放提交的附件原来在 draft 桶，通过后必须迁入目标会议桶。
        self.storage.move_topic_folder(topic.id, old_bucket, attachment_bucket_for_topic(topic))
        self.db.commit()
        self.db.refresh(topic)
        self._notify_topic_reviewed(topic, approved=True, reviewer=user)
        logger.info("topic_approve topic_id=%s reviewer_id=%s meeting_id=%s", topic.id, user.id, meeting.id)
        return topic

    def reject(self, topic_id: int, payload: TopicReview, user: User) -> Topic:
        topic = self.topics.get(topic_id)
        if not topic:
            raise not_found("Topic 不存在")
        meeting = topic.requested_meeting or topic.meeting
        if meeting:
            allowed = can_review_meeting(meeting, user)
        else:
            # 开放提交没有指定会议时，只有 CRM/admin 能直接驳回。
            allowed = can_manage_meetings(user)
        if not allowed:
            raise forbidden()
        if topic.workflow_status != "submitted":
            raise bad_request("只有已提交的 Topic 可以驳回")
        topic.workflow_status = "rejected"
        topic.meeting_id = None
        topic.reviewed_by = user.id
        topic.reviewed_at = utc_now()
        topic.review_comment = payload.review_comment.strip()
        self.db.commit()
        self.db.refresh(topic)
        self._notify_topic_reviewed(topic, approved=False, reviewer=user)
        logger.info("topic_reject topic_id=%s reviewer_id=%s meeting_id=%s", topic.id, user.id, meeting.id if meeting else None)
        return topic

    def share_state(self, topic_id: int, user: User) -> dict:
        """读取 Topic 授权面板状态。

        可查看 Topic 的用户都能看到当前授权列表；只有创建人或管理员会返回候选授权对象。
        """
        topic = self.topics.get(topic_id)
        if not topic:
            raise not_found("Topic 不存在")
        if not can_view_topic(topic, user):
            raise forbidden()
        can_manage = can_share_topic(topic, user)
        excluded_ids = {share.user_id for share in topic.shares}
        excluded_ids.add(user.id)
        if topic.created_by is not None:
            excluded_ids.add(topic.created_by)
        # 授权面板前端已使用远程用户搜索；这里仅返回首屏少量候选，避免大用户量时详情接口过重。
        candidates = self.users.list_enabled_users_excluding(excluded_ids, limit=30) if can_manage else []
        return {"shares": topic.shares, "candidates": candidates, "can_manage": can_manage}

    def share_topic(self, topic_id: int, target_user_id: int, user: User) -> TopicShare:
        """为 Topic 增加查看授权。"""
        topic = self.topics.get(topic_id)
        if not topic:
            raise not_found("Topic 不存在")
        if not can_share_topic(topic, user):
            raise forbidden()
        target = self.users.get_by_id(target_user_id)
        if not target or not target.enabled or target.id == topic.created_by:
            raise bad_request("请选择有效的授权对象")
        existing = self.db.get(TopicShare, {"topic_id": topic.id, "user_id": target.id})
        if existing:
            raise bad_request("该用户已拥有查看权限")
        share = TopicShare(topic_id=topic.id, user_id=target.id, granted_by=user.id)
        self.db.add(share)
        self.db.commit()
        self.db.refresh(share)
        logger.info("topic_share topic_id=%s target_user_id=%s granted_by=%s", topic.id, target.id, user.id)
        return share

    def revoke_share(self, topic_id: int, target_user_id: int, user: User) -> TopicShare:
        """撤销 Topic 查看授权，并返回被撤销的授权对象用于审计记录。"""
        topic = self.topics.get(topic_id)
        if not topic:
            raise not_found("Topic 不存在")
        if not can_share_topic(topic, user):
            raise forbidden()
        share = self.db.get(TopicShare, {"topic_id": topic.id, "user_id": target_user_id})
        if not share:
            raise not_found("Topic 授权不存在")
        # 删除前触发 topic/user 关系加载，避免提交后审计层读取审计信息时遇到 detached 对象。
        _ = share.topic.title if share.topic else None
        _ = share.user.username if share.user else None
        self.db.delete(share)
        self.db.commit()
        logger.info("topic_share_revoke topic_id=%s target_user_id=%s revoked_by=%s", topic.id, target_user_id, user.id)
        return share

    def _selectable_meeting(self, meeting_id: int | None) -> Meeting | None:
        """校验用户在草稿或提交阶段选择的目标会议。

        meeting_id 为空表示开放提交，后续会出现在多个可编排会议的左池中。
        """
        if not meeting_id:
            return None
        meeting = self.meetings.get_by_id(meeting_id)
        if not meeting:
            raise bad_request("目标会议不存在")
        meeting_state_machine.assert_can_submit_topic(meeting)
        return meeting

    def _assert_topic_mutable_by_meeting_state(self, topic: Topic, *, agenda_operation: bool = False) -> None:
        """按会议状态限制已入会 Topic 的修改。

        草稿 Topic 仍按 Topic 自身流程控制；一旦进入会议，Topic 基础信息、附件和议程结构必须服从会议状态机。
        会议完成后只允许维护纪要、决议和行动项，不能再回头改动 Topic 材料。
        """
        if not topic.meeting:
            return
        if agenda_operation:
            meeting_state_machine.assert_can_edit_agenda(topic.meeting)
            return
        if topic.meeting.status not in {"draft", "preparing", "agenda_locked", "in_progress"}:
            raise bad_request("当前会议状态不允许修改 Topic 内容")

    def _review_target_meeting(self, topic: Topic, meeting_id: int | None) -> Meeting:
        meeting = topic.requested_meeting or topic.meeting
        if meeting:
            return meeting
        if not meeting_id:
            raise bad_request("开放提交的 Topic 需要指定审批会议")
        meeting = self.meetings.get_by_id(meeting_id)
        if not meeting:
            raise bad_request("目标会议不存在")
        return meeting

    def _notify_topic_submitted(self, topic: Topic, user: User) -> None:
        """Topic 提交后通知目标会议主持人；开放提交则通知 CRM/admin 在审批中心处理。"""
        meeting = topic.requested_meeting or topic.meeting
        service = NotificationService(self.db)
        if meeting:
            service.notify_users(
                {meeting.host_user_id, meeting.created_by, meeting.organizer_user_id},
                "有新的 Topic 待审批",
                f"{user.display_name} 提交了 Topic「{topic.title}」，目标会议：{meeting.meeting_no}。",
                category="topic",
                target_type="topic",
                target_id=topic.id,
                target_label=topic.title,
                link="/admin/topic-approvals",
                exclude_user_ids={user.id},
            )
            return
        reviewer_ids = [
            row[0]
            for row in self.db.query(User.id)
            .outerjoin(Group, User.group_id == Group.id)
            .filter((User.role == "admin") | (Group.code == "crm"))
            .all()
        ]
        service.notify_users(
            set(reviewer_ids),
            "有开放提交 Topic 待审批",
            f"{user.display_name} 提交了开放 Topic「{topic.title}」，请在 Topic 审批中选择会议。",
            category="topic",
            target_type="topic",
            target_id=topic.id,
            target_label=topic.title,
            link="/admin/topic-approvals",
            exclude_user_ids={user.id},
        )

    def _notify_topic_reviewed(self, topic: Topic, approved: bool, reviewer: User) -> None:
        """Topic 审批后通知提交人。"""
        if not topic.created_by or topic.created_by == reviewer.id:
            return
        meeting = topic.meeting or topic.requested_meeting
        result_text = "已通过" if approved else "已驳回"
        link = f"/meetings/{meeting.meeting_no}" if approved and meeting else f"/topics/drafts/{topic.id}/edit"
        NotificationService(self.db).create_for_user(
            topic.created_by,
            f"Topic {result_text}",
            f"你的 Topic「{topic.title}」{result_text}。" + (f" 会议：{meeting.meeting_no}" if meeting else ""),
            category="topic",
            target_type="topic",
            target_id=topic.id,
            target_label=topic.title,
            link=link,
        )
