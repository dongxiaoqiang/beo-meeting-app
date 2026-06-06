from pydantic import BaseModel, Field, model_validator


class CopilotChatIn(BaseModel):
    """Copilot 对话请求。
    前端会带入当前页面、当前会议和 @ 引用会议，后端统一整理成可追溯的业务上下文。
    """

    message: str = Field(min_length=1, max_length=4000)
    meeting_no: str = ""
    topic_id: int | None = None
    referenced_meetings: list[str] = Field(default_factory=list)
    page_context: str = ""
    page_meeting_nos: list[str] = Field(default_factory=list)
    model: str = ""

    @model_validator(mode="before")
    @classmethod
    def accept_legacy_fields(cls, values):
        """兼容旧系统 Copilot 前端的字段名。

        旧页面发送 current_meeting_no/current_topic_id/referenced_meeting_nos；
        Vue 重构版使用 meeting_no/topic_id/referenced_meetings。这里在入参层统一映射，服务层只处理一种结构。
        """
        if not isinstance(values, dict):
            return values
        data = dict(values)
        if not data.get("meeting_no") and data.get("current_meeting_no"):
            data["meeting_no"] = data.get("current_meeting_no")
        if not data.get("topic_id") and data.get("current_topic_id"):
            data["topic_id"] = data.get("current_topic_id")
        if not data.get("referenced_meetings") and data.get("referenced_meeting_nos"):
            data["referenced_meetings"] = data.get("referenced_meeting_nos")
        return data


class CopilotMeetingRef(BaseModel):
    """Copilot @ 会议搜索结果。"""

    meeting_no: str
    title: str
    meeting_date: str
    topic_count: int


class CopilotModel(BaseModel):
    """Copilot 模型选择项。"""

    id: str
    name: str
