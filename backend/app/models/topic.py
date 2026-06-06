from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.domains.constants import DEFAULT_PROCUREMENT_SCOPE, TOPIC_DURATION_DEFAULT_MINUTES
from app.models.mixins import TimestampMixin, utc_now


class Topic(TimestampMixin, Base):
    """会议议题。

    关键不变量：`workflow_status=approved` 通常代表已进入会议议程；
    `submitted` 则代表等待主持人/CRM 审批，期间不可编辑。
    """

    __tablename__ = "topics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    meeting_id: Mapped[int | None] = mapped_column(ForeignKey("meetings.id"), index=True)
    requested_meeting_id: Mapped[int | None] = mapped_column(ForeignKey("meetings.id"), index=True)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str | None] = mapped_column(String(100))
    procurement_scope: Mapped[str] = mapped_column(String(50), default=DEFAULT_PROCUREMENT_SCOPE, nullable=False)
    owner: Mapped[str | None] = mapped_column(String(100))
    background: Mapped[str | None] = mapped_column(Text)
    purpose: Mapped[str | None] = mapped_column(Text)
    duration_minutes: Mapped[int] = mapped_column(Integer, default=TOPIC_DURATION_DEFAULT_MINUTES, nullable=False)
    actual_started_at: Mapped[datetime | None] = mapped_column(DateTime)
    actual_finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    actual_duration_seconds: Mapped[int | None] = mapped_column(Integer)
    overrun_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    present_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending", nullable=False)
    workflow_status: Mapped[str] = mapped_column(String(20), default="draft", index=True, nullable=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    review_comment: Mapped[str | None] = mapped_column(Text)

    meeting = relationship("Meeting", back_populates="topics", foreign_keys=[meeting_id])
    requested_meeting = relationship("Meeting", foreign_keys=[requested_meeting_id])
    creator = relationship("User", foreign_keys=[created_by])
    reviewer = relationship("User", foreign_keys=[reviewed_by])
    attachments = relationship("Attachment", back_populates="topic", cascade="all, delete-orphan")
    material_reviews = relationship("TopicMaterialReview", back_populates="topic", cascade="all, delete-orphan")
    shares = relationship("TopicShare", back_populates="topic", cascade="all, delete-orphan")

    @property
    def latest_material_review(self):
        if not self.material_reviews:
            return None
        return sorted(self.material_reviews, key=lambda item: item.created_at, reverse=True)[0]

    @property
    def shared_user_ids(self) -> set[int]:
        return {share.user_id for share in self.shares}


class TopicShare(Base):
    """Topic 显式共享关系，用于跨人查看但不赋予编辑权。"""

    __tablename__ = "topic_shares"

    topic_id: Mapped[int] = mapped_column(ForeignKey("topics.id"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    granted_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    topic = relationship("Topic", back_populates="shares")
    user = relationship("User", foreign_keys=[user_id])
    granter = relationship("User", foreign_keys=[granted_by])
