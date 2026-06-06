from datetime import date, datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.time_utils import app_now
from app.db.base import Base
from app.models.mixins import TimestampMixin, utc_now


class Meeting(TimestampMixin, Base):
    """BEO 会议主表。

    基础信息只保存结构化字段：计划时间、会议方式、会议室、主持部门和主持账号。
    会议日期、会议地址、主持展示名都从这些字段派生，避免同一含义在数据库中保存多份。
    """

    __tablename__ = "meetings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    meeting_no: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    planned_start_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    planned_end_at: Mapped[datetime | None] = mapped_column(DateTime)
    actual_start_at: Mapped[datetime | None] = mapped_column(DateTime)
    actual_end_at: Mapped[datetime | None] = mapped_column(DateTime)
    timezone: Mapped[str] = mapped_column(String(64), default="Asia/Shanghai", nullable=False)
    meeting_method: Mapped[str | None] = mapped_column(String(50))
    room: Mapped[str | None] = mapped_column(String(200))
    material_deadline_at: Mapped[datetime | None] = mapped_column(DateTime)
    review_deadline_at: Mapped[datetime | None] = mapped_column(DateTime)
    agenda_lock_deadline_at: Mapped[datetime | None] = mapped_column(DateTime)
    agenda_locked_at: Mapped[datetime | None] = mapped_column(DateTime)
    host_dept: Mapped[str | None] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(20), default="draft", nullable=False)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    host_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    organizer_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    recorder_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))

    host_user = relationship("User", foreign_keys=[host_user_id])
    organizer_user = relationship("User", foreign_keys=[organizer_user_id])
    recorder_user = relationship("User", foreign_keys=[recorder_user_id])
    topics = relationship("Topic", back_populates="meeting", foreign_keys="Topic.meeting_id", order_by="Topic.present_order")
    minutes: Mapped["MeetingMinutes | None"] = relationship(back_populates="meeting", uselist=False, cascade="all, delete-orphan")
    live_state: Mapped["MeetingLiveState | None"] = relationship(back_populates="meeting", uselist=False, cascade="all, delete-orphan")
    action_items = relationship("MeetingActionItem", back_populates="meeting", cascade="all, delete-orphan", order_by="MeetingActionItem.id")
    participants: Mapped[list["MeetingParticipant"]] = relationship(
        back_populates="meeting",
        cascade="all, delete-orphan",
        order_by="MeetingParticipant.id",
    )

    @property
    def participant_user_ids(self) -> list[int]:
        """返回参会人用户 ID 列表，供前端编辑表单回填。"""
        return [item.user_id for item in self.participants if item.user_id]

    @property
    def meeting_date(self) -> date | None:
        """从计划开始时间派生会议日期，避免数据库单独维护日期字段。"""
        return self.planned_start_at.date() if self.planned_start_at else None

    @property
    def location_text(self) -> str:
        """生成会议地点展示文案。"""
        room = (self.room or "").strip()
        method = (self.meeting_method or "").strip()
        if room and method:
            return f"{room} / {method}"
        return room or method

    @property
    def host_text(self) -> str:
        """生成主持信息展示文案，优先展示主持部门。"""
        if self.host_dept:
            return self.host_dept
        return self.host_user.display_name if self.host_user else ""

    @property
    def agenda_lock_at(self) -> datetime | None:
        """旧展示名的只读派生值，指实际锁定时间。"""
        return self.agenda_locked_at

    @property
    def location(self) -> str:
        """旧展示名的只读派生值，前端新代码应使用 location_text。"""
        return self.location_text

    @property
    def host(self) -> str:
        """旧展示名的只读派生值，前端新代码应使用 host_text。"""
        return self.host_text

    @property
    def participant_users(self) -> list[dict]:
        """返回参会人展示摘要，避免前端再按 ID 逐个请求用户信息。"""
        data = []
        for item in self.participants:
            user = item.user
            if not user:
                continue
            data.append(
                {
                    "id": user.id,
                    "username": user.username,
                    "display_name": user.display_name,
                    "email": user.email,
                    "dept": user.dept,
                    "group_name": user.group.name if user.group else None,
                }
            )
        return data

    @classmethod
    def next_meeting_no(cls, db) -> str:
        """沿用旧系统 CMyyyy0001 编号规则，降低迁移后的用户认知成本。"""
        prefix = f"CM{app_now().year}"
        last = db.query(cls).filter(cls.meeting_no.like(f"{prefix}%")).order_by(cls.meeting_no.desc()).first()
        if not last:
            return f"{prefix}0001"
        return f"{prefix}{int(last.meeting_no[len(prefix):]) + 1:04d}"


class MeetingParticipant(Base):
    """会议参会人关系。

    参会人独立成表，后续可扩展签到、会议邀请状态和外部日历同步，不把人员 ID 塞进会议主表字符串。
    """

    __tablename__ = "meeting_participants"
    __table_args__ = (UniqueConstraint("meeting_id", "user_id", name="uq_meeting_participant_user"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    meeting_id: Mapped[int] = mapped_column(ForeignKey("meetings.id"), index=True, nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    role: Mapped[str] = mapped_column(String(30), default="attendee", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    meeting: Mapped[Meeting] = relationship(back_populates="participants")
    user = relationship("User", foreign_keys=[user_id])


class MeetingMinutes(Base):
    """会议纪要，一场会议最多一条。"""

    __tablename__ = "meeting_minutes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    meeting_id: Mapped[int] = mapped_column(ForeignKey("meetings.id"), unique=True, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    decisions: Mapped[str | None] = mapped_column(Text)
    action_items: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    meeting: Mapped[Meeting] = relationship(back_populates="minutes")


class MeetingLiveState(Base):
    """会议会中状态。

    会中页面需要多人看到同一进度，所以当前议题、计时器和会议实际开始/结束状态不能只放在前端内存。
    """

    __tablename__ = "meeting_live_states"

    meeting_id: Mapped[int] = mapped_column(ForeignKey("meetings.id"), primary_key=True)
    current_topic_id: Mapped[int | None] = mapped_column(ForeignKey("topics.id"))
    running: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    timer_started_at: Mapped[datetime | None] = mapped_column(DateTime)
    timer_paused_remaining_seconds: Mapped[int | None] = mapped_column(Integer)
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    meeting: Mapped[Meeting] = relationship(back_populates="live_state")
    current_topic = relationship("Topic", foreign_keys=[current_topic_id])
    updater = relationship("User", foreign_keys=[updated_by])


class TopicDecision(Base):
    """Topic 现场决议。

    纪要中的决议文本用于阅读，结构化决议用于会后统计和行动项联动。
    """

    __tablename__ = "topic_decisions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    meeting_id: Mapped[int] = mapped_column(ForeignKey("meetings.id"), index=True, nullable=False)
    topic_id: Mapped[int | None] = mapped_column(ForeignKey("topics.id"), index=True)
    decision_type: Mapped[str] = mapped_column(String(50), default="general", nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    result: Mapped[str] = mapped_column(String(50), default="recorded", nullable=False)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    meeting = relationship("Meeting")
    topic = relationship("Topic")
    creator = relationship("User", foreign_keys=[created_by])


class MeetingActionItem(Base):
    """会后行动项。

    从自由文本拆成结构化任务后，系统才能按负责人、截止日期和状态追踪闭环。
    """

    __tablename__ = "meeting_action_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    meeting_id: Mapped[int] = mapped_column(ForeignKey("meetings.id"), index=True, nullable=False)
    topic_id: Mapped[int | None] = mapped_column(ForeignKey("topics.id"), index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    owner: Mapped[str | None] = mapped_column(String(100))
    owner_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    due_at: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    status: Mapped[str] = mapped_column(String(30), default="todo", index=True, nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)

    meeting: Mapped[Meeting] = relationship(back_populates="action_items")
    topic = relationship("Topic")
    owner_user = relationship("User", foreign_keys=[owner_user_id])
    creator = relationship("User", foreign_keys=[created_by])
