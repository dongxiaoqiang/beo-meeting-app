from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.models import Meeting, Topic, TopicShare, User


class TopicRepository:
    """Topic 数据访问层。"""

    def __init__(self, db: Session):
        self.db = db

    def get(self, topic_id: int) -> Topic | None:
        return self.db.get(Topic, topic_id)

    def list_for_meeting(self, meeting: Meeting, user_id: int | None = None, reviewer: bool = False, full_agenda: bool = False) -> list[Topic]:
        if reviewer or full_agenda:
            query = self.db.query(Topic).filter(Topic.meeting_id == meeting.id)
        else:
            query = self.db.query(Topic).filter(
                Topic.meeting_id == meeting.id,
                Topic.created_by == user_id,
                Topic.workflow_status == "approved",
            )
        return query.order_by(Topic.present_order.asc(), Topic.updated_at.desc()).all()

    def list_pending_for_meeting(self, meeting: Meeting) -> list[Topic]:
        return (
            self.db.query(Topic)
            .filter(Topic.requested_meeting_id == meeting.id, Topic.workflow_status == "submitted")
            .order_by(Topic.submitted_at.asc(), Topic.updated_at.asc())
            .all()
        )

    def list_submitted(self, host_user_id: int | None = None) -> list[Topic]:
        """审批中心待处理 Topic。

        host_user_id 为空表示 CRM/admin 查看全部；传入主持人 ID 时只返回该主持人会议下的申请。
        """
        query = self.db.query(Topic).filter(Topic.workflow_status == "submitted")
        if host_user_id is not None:
            query = query.join(Meeting, Topic.requested_meeting_id == Meeting.id).filter(Meeting.host_user_id == host_user_id)
        return query.order_by(Topic.submitted_at.asc(), Topic.updated_at.asc(), Topic.id.asc()).all()

    def list_submitted_query(
        self,
        *,
        host_user_id: int | None = None,
        title: str = "",
        owner: str = "",
        procurement_scope: str = "",
        topic_category: str = "",
        requester_name: str = "",
        target_meeting_no: str = "",
        submitted_start=None,
        submitted_end=None,
    ) -> list[Topic]:
        """按独立字段查询审批列表，避免把所有条件塞进一个 keyword。"""
        query = self.db.query(Topic).filter(Topic.workflow_status == "submitted")
        if host_user_id is not None:
            query = query.join(Meeting, Topic.requested_meeting_id == Meeting.id).filter(Meeting.host_user_id == host_user_id)
        if title:
            query = query.filter(Topic.title.ilike(f"%{title}%"))
        if owner:
            query = query.filter(Topic.owner.ilike(f"%{owner}%"))
        if procurement_scope:
            query = query.filter(Topic.procurement_scope == procurement_scope)
        if topic_category:
            query = query.filter(Topic.category == topic_category)
        if requester_name:
            query = query.outerjoin(User, Topic.created_by == User.id).filter(
                or_(User.display_name.ilike(f"%{requester_name}%"), User.username.ilike(f"%{requester_name}%"))
            )
        if target_meeting_no:
            meeting_ids = [row.id for row in self.db.query(Meeting.id).filter(Meeting.meeting_no.ilike(f"%{target_meeting_no}%")).all()]
            query = query.filter(Topic.requested_meeting_id.in_(meeting_ids)) if meeting_ids else query.filter(Topic.id == -1)
        if submitted_start:
            query = query.filter(Topic.submitted_at >= submitted_start)
        if submitted_end:
            query = query.filter(Topic.submitted_at < submitted_end)
        return query.order_by(Topic.submitted_at.asc(), Topic.updated_at.asc(), Topic.id.asc()).all()

    def list_agenda_pool(self, meeting: Meeting) -> list[Topic]:
        """议程左池。

        复刻旧系统规则：未绑定会议、状态为 submitted，且指定当前会议或开放提交的 Topic 都能进入左池。
        """
        return (
            self.db.query(Topic)
            .filter(
                Topic.meeting_id.is_(None),
                Topic.workflow_status == "submitted",
                or_(Topic.requested_meeting_id == meeting.id, Topic.requested_meeting_id.is_(None)),
            )
            .order_by(Topic.submitted_at.asc(), Topic.updated_at.asc())
            .all()
        )

    def list_agenda_bound(self, meeting: Meeting) -> list[Topic]:
        """议程右栏。"""
        return (
            self.db.query(Topic)
            .filter(Topic.meeting_id == meeting.id, Topic.workflow_status == "approved")
            .order_by(Topic.present_order.asc(), Topic.updated_at.asc())
            .all()
        )

    def count_agenda_bound(self, meeting: Meeting) -> int:
        return self.db.query(Topic).filter(Topic.meeting_id == meeting.id, Topic.workflow_status == "approved").count()

    def count_agenda_pool(self, meeting: Meeting) -> int:
        return len(self.list_agenda_pool(meeting))

    def list_drafts_for_user(
        self,
        user_id: int,
        include_shared: bool = False,
        include_all: bool = False,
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
        """查询草稿箱可见 Topic。

        admin 沿用旧系统全量可见；普通用户可见自己创建的 Topic，以及被显式授权查看的 Topic。
        """
        query = self.db.query(Topic)
        if include_all:
            pass
        elif include_shared:
            shared_ids = [row.topic_id for row in self.db.query(TopicShare.topic_id).filter(TopicShare.user_id == user_id).all()]
            query = query.filter(or_(Topic.created_by == user_id, Topic.id.in_(shared_ids))) if shared_ids else query.filter(Topic.created_by == user_id)
        else:
            query = query.filter(Topic.created_by == user_id)
        title_text = title or search
        if title_text:
            query = query.filter(Topic.title.ilike(f"%{title_text}%"))
        if owner:
            query = query.filter(Topic.owner.ilike(f"%{owner}%"))
        if status:
            query = query.filter(Topic.workflow_status == status)
        if procurement_scope:
            query = query.filter(Topic.procurement_scope == procurement_scope)
        if topic_category:
            query = query.filter(Topic.category == topic_category)
        if creator_name:
            query = query.outerjoin(User, Topic.created_by == User.id).filter(User.display_name == creator_name)
        if target_meeting_no:
            meeting_ids = [row.id for row in self.db.query(Meeting.id).filter(Meeting.meeting_no == target_meeting_no).all()]
            query = query.filter(or_(Topic.requested_meeting_id.in_(meeting_ids), Topic.meeting_id.in_(meeting_ids))) if meeting_ids else query.filter(Topic.id == -1)
        if created_start:
            query = query.filter(Topic.created_at >= created_start)
        if created_end:
            query = query.filter(Topic.created_at < created_end)
        if updated_start:
            query = query.filter(Topic.updated_at >= updated_start)
        if updated_end:
            query = query.filter(Topic.updated_at < updated_end)
        return query.order_by(Topic.updated_at.desc(), Topic.created_at.desc()).all()

    def next_topic_order(self, meeting: Meeting) -> int:
        latest = self.db.query(Topic).filter(Topic.meeting_id == meeting.id).order_by(Topic.present_order.desc()).first()
        return (latest.present_order if latest else 0) + 1

    def create(self, topic: Topic) -> Topic:
        self.db.add(topic)
        self.db.commit()
        self.db.refresh(topic)
        return topic
