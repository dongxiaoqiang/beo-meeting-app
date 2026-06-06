from __future__ import annotations

from datetime import date, datetime, time, timedelta

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.models import Meeting, MeetingParticipant, Topic, User


class MeetingRepository:
    """会议数据访问层。"""

    def __init__(self, db: Session):
        self.db = db

    def get_by_no(self, meeting_no: str) -> Meeting | None:
        return self.db.query(Meeting).filter(Meeting.meeting_no == meeting_no).first()

    def get_by_id(self, meeting_id: int) -> Meeting | None:
        return self.db.get(Meeting, meeting_id)

    def list(
        self,
        *,
        search: str = "",
        meeting_no: str = "",
        title: str = "",
        status: str = "",
        room: str = "",
        meeting_method: str = "",
        hoster_name: str = "",
        topic_category: str = "",
        procurement_scope: str = "",
        meeting_date_start: date | None = None,
        meeting_date_end: date | None = None,
        created_start=None,
        created_end=None,
        limit_to_user_id: int | None = None,
    ) -> list[Meeting]:
        query = self.db.query(Meeting)
        if meeting_no:
            query = query.filter(Meeting.meeting_no.ilike(f"%{meeting_no}%"))
        # 列表专项查询拆成独立字段；旧的 search 只作为内部兼容入口，前端不再提交它。
        title_text = title or search
        if title_text:
            query = query.filter(Meeting.title.ilike(f"%{title_text}%"))
        if status:
            query = query.filter(Meeting.status == status)
        if meeting_date_start:
            query = query.filter(Meeting.planned_start_at >= datetime.combine(meeting_date_start, time.min))
        if meeting_date_end:
            query = query.filter(Meeting.planned_start_at < datetime.combine(meeting_date_end + timedelta(days=1), time.min))
        if created_start:
            query = query.filter(Meeting.created_at >= created_start)
        if created_end:
            query = query.filter(Meeting.created_at < created_end)
        if room:
            query = query.filter(Meeting.room == room)
        if meeting_method:
            query = query.filter(Meeting.meeting_method == meeting_method)
        if hoster_name:
            query = query.outerjoin(User, Meeting.host_user_id == User.id).filter(
                or_(
                    Meeting.host_dept == hoster_name,
                    User.display_name == hoster_name,
                    User.username == hoster_name,
                )
            )
        if limit_to_user_id:
            # 普通用户的会议列表展示真实可进入的会议角色，也展示本人已进入议程的 Topic 所在会议。
            # 后者只会获得“本人 Topic 范围”详情权限，不会放开整场会议。
            query = query.outerjoin(
                Topic,
                (Topic.meeting_id == Meeting.id)
                & (Topic.created_by == limit_to_user_id)
                & (Topic.workflow_status == "approved"),
            ).outerjoin(
                MeetingParticipant,
                (MeetingParticipant.meeting_id == Meeting.id) & (MeetingParticipant.user_id == limit_to_user_id),
            ).filter(
                or_(
                    Topic.id.isnot(None),
                    Meeting.created_by == limit_to_user_id,
                    Meeting.host_user_id == limit_to_user_id,
                    Meeting.organizer_user_id == limit_to_user_id,
                    Meeting.recorder_user_id == limit_to_user_id,
                    and_(or_(Meeting.status == "completed", Meeting.actual_end_at.isnot(None)), MeetingParticipant.id.isnot(None)),
                )
            )
            query = query.distinct()
        if topic_category or procurement_scope:
            # 按 Topic 维度筛选时，仅以已进入会议议程的 Topic 为准，和旧系统会议列表保持一致。
            query = query.join(Topic, (Topic.meeting_id == Meeting.id) & (Topic.workflow_status == "approved"))
            if topic_category:
                query = query.filter(Topic.category == topic_category)
            if procurement_scope:
                query = query.filter(Topic.procurement_scope == procurement_scope)
            query = query.distinct()
        return query.order_by(Meeting.planned_start_at.desc().nullslast(), Meeting.updated_at.desc()).all()

    def candidate_options(self, limit_to_user_id: int | None = None, limit: int = 200) -> list[Meeting]:
        """返回表单下拉需要的会议候选项，只取近期可选会议，不承载列表查询职责。"""
        query = self.db.query(Meeting)
        if limit_to_user_id:
            query = query.outerjoin(
                Topic,
                (Topic.meeting_id == Meeting.id)
                & (Topic.created_by == limit_to_user_id)
                & (Topic.workflow_status == "approved"),
            ).outerjoin(
                MeetingParticipant,
                (MeetingParticipant.meeting_id == Meeting.id) & (MeetingParticipant.user_id == limit_to_user_id),
            ).filter(
                or_(
                    Topic.id.isnot(None),
                    Meeting.created_by == limit_to_user_id,
                    Meeting.host_user_id == limit_to_user_id,
                    Meeting.organizer_user_id == limit_to_user_id,
                    Meeting.recorder_user_id == limit_to_user_id,
                    and_(or_(Meeting.status == "completed", Meeting.actual_end_at.isnot(None)), MeetingParticipant.id.isnot(None)),
                )
            )
            query = query.distinct()
        return query.order_by(Meeting.planned_start_at.desc().nullslast(), Meeting.updated_at.desc()).limit(min(max(limit, 1), 500)).all()

    def create(self, meeting: Meeting) -> Meeting:
        self.db.add(meeting)
        self.db.commit()
        self.db.refresh(meeting)
        return meeting

    def delete(self, meeting: Meeting) -> None:
        self.db.delete(meeting)
        self.db.commit()

    def hoster_options(self) -> list[str]:
        rows = self.db.query(Meeting.host_dept, User.display_name).outerjoin(User, Meeting.host_user_id == User.id).all()
        return sorted({host_dept or display_name for host_dept, display_name in rows if host_dept or display_name})

    def room_options(self) -> list[str]:
        """会议室筛选项只返回结构化会议室字段，不再混合会议方式。"""
        rows = self.db.query(Meeting.room).filter(Meeting.room.isnot(None), Meeting.room != "").distinct().all()
        return sorted({(row[0] or "").strip() for row in rows if (row[0] or "").strip()})
