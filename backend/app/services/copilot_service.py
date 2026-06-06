from datetime import date, datetime

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import forbidden, not_found
from app.models import Attachment, Meeting, MeetingMinutes, MeetingParticipant, Topic, User
from app.schemas.copilot import CopilotChatIn
from app.services.permissions import can_view_meeting, can_view_meeting_topic, can_view_topic, can_view_topic_attachment, should_limit_meetings_to_own_approved_topics


class CopilotService:
    """BEO Copilot 应用服务。
    先复刻旧系统入口、上下文检索和问答外壳；没有配置外部模型时返回本地业务摘要，保证页面能力完整可用。
    """

    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()

    def status(self) -> dict:
        """返回 Copilot 连接状态。"""
        configured = bool(self.settings.zhishu_api_key.strip())
        return {
            "api_key_configured": configured,
            "mode": "zhishu" if configured else "local",
            "message": "智枢已配置" if configured else "未配置智枢 API Key，当前使用本地摘要模式",
        }

    def models(self) -> dict:
        """返回模型下拉框选项。"""
        default_model = self.settings.copilot_default_model or "local-summary"
        models = [{"id": "local-summary", "name": "本地业务摘要"}]
        if self.settings.zhishu_api_key.strip():
            models.insert(0, {"id": default_model, "name": default_model})
        return {"models": models, "default_model": default_model}

    def search_meetings(self, query: str, user: User) -> list[dict]:
        """按会议编号或标题搜索 @ 引用会议。"""
        q = (query or "").strip()
        meeting_query = self.db.query(Meeting)
        if q:
            pattern = f"%{q}%"
            meeting_query = meeting_query.filter(or_(Meeting.meeting_no.ilike(pattern), Meeting.title.ilike(pattern)))
        if should_limit_meetings_to_own_approved_topics(user):
            meeting_query = (
                meeting_query.outerjoin(MeetingParticipant, (MeetingParticipant.meeting_id == Meeting.id) & (MeetingParticipant.user_id == user.id))
                .filter(
                    or_(
                        Meeting.created_by == user.id,
                        Meeting.host_user_id == user.id,
                        Meeting.organizer_user_id == user.id,
                        Meeting.recorder_user_id == user.id,
                        and_(or_(Meeting.status == "completed", Meeting.actual_end_at.isnot(None)), MeetingParticipant.id.isnot(None)),
                    )
                )
                .distinct()
            )
        meetings = meeting_query.order_by(Meeting.planned_start_at.desc().nullslast(), Meeting.updated_at.desc()).limit(10).all()
        # Copilot 搜索结果也必须遵守会议整体可见权限，避免 Topic 创建人或参会人会前看到整场会议入口。
        return [self._meeting_ref(meeting) for meeting in meetings if can_view_meeting(meeting, user)]

    def meeting_context(self, meeting_no: str, user: User | None = None) -> dict:
        """按旧 Copilot 工具接口返回单场会议上下文。"""
        meeting = self.db.query(Meeting).filter(Meeting.meeting_no == meeting_no).first()
        if not meeting:
            raise not_found("会议不存在")
        if user and not self._can_view_meeting(meeting, user):
            raise not_found("会议不存在")
        return {
            "meeting_no": meeting.meeting_no,
            "title": meeting.title,
            "meeting_date": self._serialize(meeting.meeting_date),
            "location": meeting.location_text or "",
            "host": meeting.host_text or "",
            "status": meeting.status,
            "topics": [self.topic_context(topic) for topic in self._visible_topics(meeting, user)],
            "minutes": self.minutes_context(meeting.minutes),
        }

    def topic_context(self, topic: Topic) -> dict:
        """按旧 Copilot 工具接口返回 Topic 上下文。"""
        return {
            "id": topic.id,
            "title": topic.title,
            "category": topic.category or "",
            "procurement_scope": topic.procurement_scope or "",
            "owner": topic.owner or "",
            "background": topic.background or "",
            "purpose": topic.purpose or "",
            "duration_minutes": topic.duration_minutes,
            "present_order": topic.present_order,
            "status": topic.status,
            "workflow_status": topic.workflow_status,
            "attachments": [self.attachment_context(attachment) for attachment in topic.attachments],
        }

    def get_topic_context(self, topic_id: int, user: User | None = None) -> dict:
        """读取单个 Topic 的 Copilot 上下文。"""
        topic = self.db.get(Topic, topic_id)
        if not topic:
            raise not_found("Topic 不存在")
        if user and not self._can_view_topic_context(topic, user):
            raise not_found("Topic 不存在")
        return self.topic_context(topic)

    def attachment_context(self, attachment: Attachment) -> dict:
        """返回附件元数据，保持旧工具服务的字段命名。"""
        return {
            "id": attachment.id,
            "filename": attachment.original_filename,
            "file_type": attachment.effective_file_type,
            "file_size": attachment.file_size,
        }

    def attachment_text_context(self, attachment_id: int, user: User | None = None) -> dict:
        """旧系统工具接口需要附件文本；当前先稳定返回元数据，后续可接入文档抽取。"""
        attachment = self.db.get(Attachment, attachment_id)
        if not attachment:
            raise not_found("附件不存在")
        if user and not can_view_topic_attachment(attachment.topic, user):
            raise forbidden()
        payload = self.attachment_context(attachment)
        payload["text"] = ""
        payload["message"] = "当前重构版暂未启用附件全文抽取，可通过预览或下载查看原文。"
        return payload

    def minutes_by_meeting_no(self, meeting_no: str) -> dict:
        """读取会议纪要上下文。"""
        meeting = self.db.query(Meeting).filter(Meeting.meeting_no == meeting_no).first()
        if not meeting:
            raise not_found("会议不存在")
        return self.minutes_context(meeting.minutes)

    def minutes_context(self, minutes: MeetingMinutes | None) -> dict:
        """把会议纪要对象转为 Copilot 可读结构。"""
        if not minutes:
            return {"summary": "", "decisions": "", "action_items": ""}
        return {
            "summary": minutes.summary or "",
            "decisions": minutes.decisions or "",
            "action_items": minutes.action_items or "",
        }

    def chat(self, payload: CopilotChatIn, user: User) -> dict:
        """生成 Copilot 回复。
        当前实现以本地上下文摘要为主，后续接智枢时可以只替换这一层，不影响前端和审计。
        """
        message = payload.message.strip()
        meetings = self._context_meetings(payload, user)
        topic = self._context_topic(payload.topic_id, user)
        answer_lines = ["我已读取当前 BEO Meeting 上下文。"]
        if meetings:
            answer_lines.append("关联会议：")
            for meeting in meetings:
                ready_count = sum(1 for topic_item in meeting.topics if topic_item.workflow_status == "approved")
                answer_lines.append(f"- {meeting.meeting_no} {meeting.title}：{meeting.meeting_date or '-'}，{ready_count} 个已通过 Topic，状态 {meeting.status}")
        if topic:
            answer_lines.append(f"当前 Topic：{topic.title}，采购方向 {topic.procurement_scope}，流程状态 {topic.workflow_status}。")
            missing = []
            if not topic.background:
                missing.append("背景")
            if not topic.purpose:
                missing.append("目的")
            if not topic.attachments:
                missing.append("附件")
            answer_lines.append("材料缺口：" + ("、".join(missing) if missing else "暂无明显缺口"))
        answer_lines.append(f"你的问题：{message}")
        answer_lines.append("建议先核对待审批 Topic、材料 Review 和会议纪要 action items；如果需要，我可以继续按会议或 Topic 展开。")
        return {"reply": "\n".join(answer_lines), "mode": self.status()["mode"]}

    def _context_meetings(self, payload: CopilotChatIn, user: User) -> list[Meeting]:
        meeting_nos = []
        if payload.meeting_no:
            meeting_nos.append(payload.meeting_no)
        elif payload.page_context == "meeting_list":
            meeting_nos.extend(payload.page_meeting_nos[:10])
        for item in payload.referenced_meetings:
            if item and item not in meeting_nos:
                meeting_nos.append(item)
        meetings: list[Meeting] = []
        for meeting_no in meeting_nos[:6]:
            meeting = self.db.query(Meeting).filter(Meeting.meeting_no == meeting_no).first()
            if meeting and self._can_view_meeting(meeting, user):
                meetings.append(meeting)
        return meetings

    def _context_topic(self, topic_id: int | None, user: User) -> Topic | None:
        if not topic_id:
            return None
        topic = self.db.get(Topic, topic_id)
        if not topic:
            raise not_found("Topic 不存在")
        return topic if self._can_view_topic_context(topic, user) else None

    def _can_view_meeting(self, meeting: Meeting, user: User) -> bool:
        return can_view_meeting(meeting, user)

    def _meeting_ref(self, meeting: Meeting) -> dict:
        return {
            "meeting_no": meeting.meeting_no,
            "title": meeting.title,
            "meeting_date": meeting.meeting_date.isoformat() if meeting.meeting_date else "",
            "status": meeting.status,
            "topic_count": len([topic for topic in meeting.topics if topic.workflow_status == "approved"]),
        }

    def _visible_topics(self, meeting: Meeting, user: User | None = None) -> list[Topic]:
        """按旧系统权限规则筛选 Copilot 上下文中的 Topic。"""
        topics = list(meeting.topics)
        if user is None:
            return topics
        return [topic for topic in topics if can_view_meeting_topic(topic, user)]

    def _can_view_topic_context(self, topic: Topic, user: User) -> bool:
        """区分 Topic 工作台上下文和会议内上下文。

        Copilot 在会议/会中页面读取已绑定 Topic 时必须服从会议权限；在草稿编辑页读取未绑定 Topic 时保留本人工作台权限。
        """
        if topic.meeting:
            return can_view_meeting_topic(topic, user)
        return can_view_topic(topic, user)

    def _serialize(self, value):
        """序列化日期时间，保证工具接口返回普通 JSON 字符串。"""
        if isinstance(value, (datetime, date)):
            return value.isoformat()
        return value
