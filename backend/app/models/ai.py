from copy import deepcopy
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.domains.constants import AI_PROMPT_OUTPUT_OPTIONS, PROCUREMENT_SCOPE_OPTIONS
from app.models.mixins import TimestampMixin, utc_now


class AIPrompt(TimestampMixin, Base):
    """AI Review 提示词模板。

    先保留 GLOBAL/采购方向/CUSTOM 三种范围，后续迁移旧提示词时不会丢语义。
    """

    __tablename__ = "ai_prompts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    scope: Mapped[str] = mapped_column(String(20), default="GLOBAL", index=True, nullable=False)
    special_label: Mapped[str | None] = mapped_column(String(120))
    review_goal: Mapped[str] = mapped_column(Text, nullable=False)
    focus_points: Mapped[str | None] = mapped_column(Text)
    knowledge_sources: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    output_options: Mapped[dict[str, Any]] = mapped_column(JSON, default=lambda: deepcopy(AI_PROMPT_OUTPUT_OPTIONS), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))

    @property
    def normalized_output_options(self) -> dict[str, bool]:
        options = deepcopy(AI_PROMPT_OUTPUT_OPTIONS)
        if isinstance(self.output_options, dict):
            for key in options:
                options[key] = bool(self.output_options.get(key, options[key]))
        return options

    @property
    def normalized_knowledge_sources(self) -> list[str]:
        values = self.knowledge_sources if isinstance(self.knowledge_sources, list) else []
        normalized = []
        for value in values:
            scope = (value or "").strip().upper()
            if scope in PROCUREMENT_SCOPE_OPTIONS and scope not in normalized:
                normalized.append(scope)
        if normalized:
            return normalized
        if self.scope in PROCUREMENT_SCOPE_OPTIONS:
            return [self.scope]
        return list(PROCUREMENT_SCOPE_OPTIONS)


class AIKnowHow(TimestampMixin, Base):
    """按采购方向沉淀的 AI Review know-how。"""

    __tablename__ = "ai_knowhow"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scope: Mapped[str] = mapped_column(String(10), index=True, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))

    # 旧系统 know-how 列表会显示创建/更新人；这里补齐只读关系，避免前端只能展示用户 id。
    creator: Mapped["User | None"] = relationship("User", foreign_keys=[created_by])
    updater: Mapped["User | None"] = relationship("User", foreign_keys=[updated_by])


class TopicMaterialReview(Base):
    """Topic 材料 Review 记录，包含人工和 AI 两种来源。"""

    __tablename__ = "topic_material_reviews"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    topic_id: Mapped[int] = mapped_column(ForeignKey("topics.id"), index=True, nullable=False)
    source: Mapped[str] = mapped_column(String(20), default="hoster", nullable=False)
    result: Mapped[str] = mapped_column(String(30), nullable=False)
    score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    issues: Mapped[str | None] = mapped_column(Text)
    suggestions: Mapped[str | None] = mapped_column(Text)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, index=True, nullable=False)
    knowhow_snapshot: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)

    topic = relationship("Topic", back_populates="material_reviews")
