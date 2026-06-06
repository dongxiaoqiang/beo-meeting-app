from copy import deepcopy

from sqlalchemy.orm import Session

from app.core.errors import bad_request, forbidden, not_found
from app.domains.constants import AI_PROMPT_OUTPUT_OPTIONS, AI_PROMPT_SCOPE_OPTIONS, DEFAULT_AI_REVIEW_PROMPT, PROCUREMENT_SCOPE_OPTIONS
from app.domains.normalizers import normalize_procurement_scope
from app.models import AIKnowHow, AIPrompt, AuditLog, Topic, TopicMaterialReview, User
from app.schemas.ai import AIKnowHowIn, AIPromptIn, MaterialReviewIn
from app.services.permissions import can_manage_ai_prompt, can_manage_ai_scope, can_review_topic_material, can_view_meeting_topic, can_view_topic, visible_ai_scopes


class AIService:
    """AI Workshop 应用服务。

    当前阶段实现 Prompt/Know-how 管理和材料 Review 基础链路；真实智枢调用后续接在 generate_ai_review。
    """

    def __init__(self, db: Session):
        self.db = db

    def workshop_state(self, user: User) -> dict:
        if not can_manage_ai_prompt(user):
            raise forbidden()
        scopes = visible_ai_scopes(user)
        prompt_query = self.db.query(AIPrompt)
        if not self._can_manage_all_ai(user):
            prompt_query = prompt_query.filter(AIPrompt.scope.in_(scopes))
        prompts = prompt_query.order_by(AIPrompt.scope.asc(), AIPrompt.is_default.desc(), AIPrompt.updated_at.desc()).all()
        knowhow = self.db.query(AIKnowHow).filter(AIKnowHow.scope.in_(scopes)).order_by(AIKnowHow.scope.asc(), AIKnowHow.updated_at.desc()).all()
        history = (
            self.db.query(AuditLog)
            .filter(AuditLog.action.in_(("create_ai_prompt", "update_ai_prompt", "delete_ai_prompt", "create_knowhow", "update_knowhow", "delete_knowhow")))
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .limit(10)
            .all()
        )
        return {"prompts": prompts, "knowhow": knowhow, "scopes": list(scopes), "history": history}

    def save_prompt(self, payload: AIPromptIn, user: User, prompt_id: int | None = None) -> AIPrompt:
        prompt = self.db.get(AIPrompt, prompt_id) if prompt_id else AIPrompt(created_by=user.id)
        if not prompt:
            raise not_found("Prompt 不存在")
        scope = self._normalize_prompt_scope(payload.scope)
        # 更新时同时校验原范围和目标范围，避免用户通过修改 scope 接管其他采购方向的模板。
        if prompt_id and not can_manage_ai_scope(prompt.scope, user):
            raise forbidden()
        if not can_manage_ai_scope(scope, user):
            raise forbidden()
        prompt.name = payload.name.strip()
        prompt.scope = scope
        prompt.special_label = payload.special_label.strip() if scope == "CUSTOM" else ""
        prompt.review_goal = payload.review_goal.strip()
        prompt.focus_points = payload.focus_points.strip()
        prompt.knowledge_sources = self._normalize_knowledge_sources(payload.knowledge_sources, scope)
        prompt.output_options = self._normalize_output_options(payload.output_options)
        prompt.is_active = payload.is_active
        prompt.is_default = payload.is_default
        prompt.updated_by = user.id
        if not prompt.review_goal:
            raise bad_request("评审目标不能为空")
        if scope == "CUSTOM" and not prompt.special_label:
            raise bad_request("专项模板需要填写专项名称")
        if not prompt_id:
            self.db.add(prompt)
        self.db.flush()
        if prompt.is_default:
            self.db.query(AIPrompt).filter(AIPrompt.scope == prompt.scope, AIPrompt.id != prompt.id).update(
                {"is_default": False},
                synchronize_session=False,
            )
            prompt.is_default = True
        self.db.commit()
        self.db.refresh(prompt)
        return prompt

    def delete_prompt(self, prompt_id: int, user: User) -> None:
        prompt = self.db.get(AIPrompt, prompt_id)
        if not prompt:
            raise not_found("Prompt 不存在")
        if not can_manage_ai_scope(prompt.scope, user):
            raise forbidden()
        self.db.delete(prompt)
        self.db.commit()

    def save_knowhow(self, payload: AIKnowHowIn, user: User, knowhow_id: int | None = None) -> AIKnowHow:
        scope = normalize_procurement_scope(payload.scope)
        if not can_manage_ai_scope(scope, user):
            raise forbidden()
        entry = self.db.get(AIKnowHow, knowhow_id) if knowhow_id else AIKnowHow(created_by=user.id)
        if not entry:
            raise not_found("Know-how 不存在")
        entry.scope = scope
        entry.content = payload.content.strip()
        entry.updated_by = user.id
        if not entry.content:
            raise bad_request("Know-how 内容不能为空")
        if not knowhow_id:
            self.db.add(entry)
        self.db.commit()
        self.db.refresh(entry)
        return entry

    def delete_knowhow(self, knowhow_id: int, user: User) -> None:
        entry = self.db.get(AIKnowHow, knowhow_id)
        if not entry:
            raise not_found("Know-how 不存在")
        if not can_manage_ai_scope(entry.scope, user):
            raise forbidden()
        self.db.delete(entry)
        self.db.commit()

    def list_reviews(self, topic_id: int, user: User) -> list[TopicMaterialReview]:
        topic = self._viewable_topic(topic_id, user)
        return sorted(topic.material_reviews, key=lambda item: item.created_at, reverse=True)

    def create_manual_review(self, topic_id: int, payload: MaterialReviewIn, user: User) -> TopicMaterialReview:
        topic = self._reviewable_topic(topic_id, user)
        review = TopicMaterialReview(
            topic_id=topic.id,
            source="hoster",
            result=self._normalize_review_result(payload.result),
            score=self._clamp_score(payload.score),
            summary=payload.summary.strip(),
            issues=payload.issues.strip(),
            suggestions=payload.suggestions.strip(),
            reviewed_by=user.id,
        )
        self.db.add(review)
        self.db.commit()
        self.db.refresh(review)
        return review

    def create_ai_review(self, topic_id: int, user: User) -> TopicMaterialReview:
        """生成 AI Review。

        当前先使用本地规则模拟 AI 输出，确保完整链路、审计和准备度可用；真实模型调用后续替换这里即可。
        """
        topic = self._reviewable_topic(topic_id, user)
        prompt, knowhow_snapshot = self.render_prompt_for_topic(topic)
        missing = []
        if not topic.background:
            missing.append("缺少背景")
        if not topic.purpose:
            missing.append("缺少目的")
        if not topic.attachments:
            missing.append("缺少附件")
        score = max(0, 100 - len(missing) * 20)
        result = "approved" if score >= 80 else "needs_revision"
        review = TopicMaterialReview(
            topic_id=topic.id,
            source="ai",
            result=result,
            score=score,
            summary=f"基于模板「{prompt.name if prompt else '默认模板'}」完成自动检查。",
            issues="；".join(missing) if missing else "未发现关键缺口",
            suggestions="请补充缺失材料后重新提交 Review。" if missing else "材料完整度较好，可进入会议讨论。",
            reviewed_by=user.id,
            knowhow_snapshot=knowhow_snapshot,
        )
        self.db.add(review)
        self.db.commit()
        self.db.refresh(review)
        return review

    def render_prompt_for_topic(self, topic: Topic) -> tuple[AIPrompt | None, list[dict]]:
        prompt = self._selected_prompt_for_topic(topic)
        scope = normalize_procurement_scope(topic.procurement_scope)
        sources = prompt.normalized_knowledge_sources if prompt else [scope]
        knowhow_entries = (
            self.db.query(AIKnowHow)
            .filter(AIKnowHow.scope.in_(sources))
            .order_by(AIKnowHow.scope.asc(), AIKnowHow.created_at.asc())
            .all()
        )
        snapshot = [{"scope": entry.scope, "content": entry.content} for entry in knowhow_entries]
        return prompt, snapshot

    def ensure_default_prompt(self, user: User | None = None) -> None:
        if self.db.query(AIPrompt).first():
            return
        prompt = AIPrompt(
            name="通用默认模板",
            scope="GLOBAL",
            review_goal="评估 Topic 材料是否完整，判断是否可以进入 BEO Meeting。",
            focus_points="重点关注背景、目的、附件、风险点和补充动作。",
            knowledge_sources=list(PROCUREMENT_SCOPE_OPTIONS),
            output_options=deepcopy(AI_PROMPT_OUTPUT_OPTIONS),
            is_active=True,
            is_default=True,
            created_by=user.id if user else None,
            updated_by=user.id if user else None,
        )
        self.db.add(prompt)
        self.db.commit()

    def _viewable_topic(self, topic_id: int, user: User) -> Topic:
        topic = self.db.get(Topic, topic_id)
        if not topic:
            raise not_found("Topic 不存在")
        # 已进入会议的 Topic 材料 Review 是会议材料能力，必须按会议权限矩阵收缩。
        allowed = can_view_meeting_topic(topic, user) if topic.meeting else can_view_topic(topic, user)
        if not allowed:
            raise forbidden()
        return topic

    def _reviewable_topic(self, topic_id: int, user: User) -> Topic:
        topic = self._viewable_topic(topic_id, user)
        if not can_review_topic_material(topic, user):
            raise forbidden()
        if topic.meeting and topic.meeting.status not in {"draft", "preparing", "agenda_locked", "in_progress"}:
            # 材料 Review 影响会前准备度，会议完成后只允许维护纪要、决议和行动项。
            raise bad_request("当前会议状态不允许维护材料 Review")
        return topic

    def _selected_prompt_for_topic(self, topic: Topic) -> AIPrompt | None:
        scope = normalize_procurement_scope(topic.procurement_scope)
        for query_scope in (scope, "CUSTOM", "GLOBAL"):
            prompt = (
                self.db.query(AIPrompt)
                .filter(AIPrompt.scope == query_scope, AIPrompt.is_active.is_(True), AIPrompt.is_default.is_(True))
                .order_by(AIPrompt.updated_at.desc(), AIPrompt.id.desc())
                .first()
            )
            if prompt:
                return prompt
        return None

    def _normalize_prompt_scope(self, value: str) -> str:
        scope = (value or "GLOBAL").strip().upper()
        return scope if scope in AI_PROMPT_SCOPE_OPTIONS else "GLOBAL"

    def _normalize_knowledge_sources(self, values: list[str], scope: str) -> list[str]:
        normalized = []
        for value in values:
            item = (value or "").strip().upper()
            if item in PROCUREMENT_SCOPE_OPTIONS and item not in normalized:
                normalized.append(item)
        if normalized:
            return normalized
        if scope in PROCUREMENT_SCOPE_OPTIONS:
            return [scope]
        return list(PROCUREMENT_SCOPE_OPTIONS)

    def _normalize_output_options(self, value: dict[str, bool]) -> dict[str, bool]:
        options = deepcopy(AI_PROMPT_OUTPUT_OPTIONS)
        for key in options:
            options[key] = bool(value.get(key, options[key]))
        return options

    def _normalize_review_result(self, value: str) -> str:
        return value if value in {"approved", "needs_revision"} else "needs_revision"

    def _clamp_score(self, value: int) -> int:
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            parsed = 0
        return max(0, min(100, parsed))

    def _can_manage_all_ai(self, user: User) -> bool:
        return can_manage_ai_scope("GLOBAL", user)
