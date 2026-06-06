import json

from fastapi import APIRouter, Depends, Header, Query, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.api.responses import ok
from app.core.config import get_settings
from app.core.errors import unauthorized
from app.db.session import get_db
from app.models import User
from app.schemas.copilot import CopilotChatIn
from app.services.audit_service import AuditService
from app.services.copilot_service import CopilotService


router = APIRouter(prefix="/copilot", tags=["copilot"])


@router.get("/status")
def copilot_status(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """读取 Copilot 连接状态。"""
    return ok(data=CopilotService(db).status())


@router.get("/models")
def copilot_models(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """读取 Copilot 模型列表。"""
    return ok(data=CopilotService(db).models())


@router.get("/context/search")
def search_context(q: str = Query(default=""), db: Session = Depends(get_db), user: User = Depends(current_user)):
    """搜索可 @ 引用的会议。"""
    return ok(data={"results": CopilotService(db).search_meetings(q, user)})


@router.post("/chat")
def copilot_chat(payload: CopilotChatIn, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """发送 Copilot 对话消息。"""
    result = CopilotService(db).chat(payload, user)
    AuditService(db).record(
        user=user,
        action="copilot_chat",
        target_type="copilot",
        target_label=payload.meeting_no or payload.page_context or "global",
        metadata={"mode": result["mode"], "referenced_meetings": payload.referenced_meetings},
        request=request,
    )
    return ok(data=result)


legacy_router = APIRouter(prefix="/copilot", tags=["copilot-legacy"])


@legacy_router.get("/status")
def legacy_copilot_status(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """旧系统 Copilot 状态接口，返回未包裹 JSON 以兼容旧脚本。"""
    result = CopilotService(db).status()
    return {
        "base_url": get_settings().zhishu_base_url,
        "api_key_configured": result["api_key_configured"],
        "tool_server_configured": bool(get_settings().tool_server_token),
        "tool_ids": [item.strip() for item in get_settings().copilot_tool_ids.split(",") if item.strip()],
        "default_model": get_settings().copilot_default_model or "local-summary",
        "mode": result["mode"],
    }


@legacy_router.get("/models")
def legacy_copilot_models(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """旧系统 Copilot 模型接口，保持 models/default_model 字段。"""
    return CopilotService(db).models()


@legacy_router.get("/context/search")
def legacy_search_context(q: str = Query(default=""), db: Session = Depends(get_db), user: User = Depends(current_user)):
    """旧系统 @ 会议搜索接口。"""
    return {"results": CopilotService(db).search_meetings(q, user)}


@legacy_router.post("/chat")
def legacy_copilot_chat(payload: CopilotChatIn, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """旧系统非流式聊天接口，返回 answer 字段。"""
    result = CopilotService(db).chat(payload, user)
    AuditService(db).record(
        user=user,
        action="copilot_chat",
        target_type="copilot",
        target_label=payload.meeting_no or payload.page_context or "global",
        metadata={"mode": result["mode"], "legacy": True, "referenced_meetings": payload.referenced_meetings},
        request=request,
    )
    return {"answer": result["reply"], "model": payload.model or "local-summary", "mode": result["mode"]}


@legacy_router.post("/chat/stream")
def legacy_copilot_chat_stream(payload: CopilotChatIn, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """旧系统流式聊天接口。

    本地摘要模式一次性输出兼容 SSE 的 data 块；后续接入智枢流式接口时可只替换服务层生成器。
    """
    result = legacy_copilot_chat(payload, request, db, user)

    def generate():
        chunk = {"choices": [{"delta": {"content": result["answer"]}}]}
        yield f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(generate(), media_type="text/event-stream")


@legacy_router.get("/tools/openapi.json")
def legacy_tools_openapi(authorization: str = Header(default="")):
    """旧 Copilot 工具 OpenAPI 描述。"""
    require_tool_token(authorization)
    base_url = get_settings().public_base_url.rstrip("/")
    return {
        "openapi": "3.0.3",
        "info": {
            "title": "BEO Meeting Tool Server",
            "version": "1.0.0",
            "description": "Read BEO meetings, topics, minutes, and attachment metadata for Copilot context.",
        },
        "servers": [{"url": base_url}],
        "security": [{"ToolBearer": []}],
        "components": {"securitySchemes": {"ToolBearer": {"type": "http", "scheme": "bearer"}}},
        "paths": {
            "/copilot/tools/meetings/search": {"get": {"operationId": "search_beo_meetings", "summary": "Search BEO meetings"}},
            "/copilot/tools/meetings/{meeting_no}": {"get": {"operationId": "get_beo_meeting", "summary": "Get one BEO meeting"}},
            "/copilot/tools/topics/{topic_id}": {"get": {"operationId": "get_beo_topic", "summary": "Get one BEO topic"}},
            "/copilot/tools/attachments/{attachment_id}/content": {"get": {"operationId": "get_beo_attachment_content", "summary": "Get attachment metadata and extracted text"}},
            "/copilot/tools/meetings/{meeting_no}/minutes": {"get": {"operationId": "get_beo_meeting_minutes", "summary": "Get meeting minutes"}},
        },
    }


@legacy_router.get("/tools/meetings/search")
def legacy_tool_search_meetings(q: str = Query(default=""), authorization: str = Header(default=""), db: Session = Depends(get_db)):
    """工具服务：搜索会议。"""
    require_tool_token(authorization)
    system_user = system_tool_user(db)
    return {"results": CopilotService(db).search_meetings(q, system_user)}


@legacy_router.get("/tools/meetings/{meeting_no}")
def legacy_tool_get_meeting(meeting_no: str, authorization: str = Header(default=""), db: Session = Depends(get_db)):
    """工具服务：读取会议上下文。"""
    require_tool_token(authorization)
    return CopilotService(db).meeting_context(meeting_no, system_tool_user(db))


@legacy_router.get("/tools/topics/{topic_id}")
def legacy_tool_get_topic(topic_id: int, authorization: str = Header(default=""), db: Session = Depends(get_db)):
    """工具服务：读取 Topic 上下文。"""
    require_tool_token(authorization)
    return CopilotService(db).get_topic_context(topic_id, system_tool_user(db))


@legacy_router.get("/tools/attachments/{attachment_id}/content")
def legacy_tool_get_attachment_content(attachment_id: int, authorization: str = Header(default=""), db: Session = Depends(get_db)):
    """工具服务：读取附件上下文。"""
    require_tool_token(authorization)
    return CopilotService(db).attachment_text_context(attachment_id, system_tool_user(db))


@legacy_router.get("/tools/meetings/{meeting_no}/minutes")
def legacy_tool_get_minutes(meeting_no: str, authorization: str = Header(default=""), db: Session = Depends(get_db)):
    """工具服务：读取会议纪要。"""
    require_tool_token(authorization)
    return CopilotService(db).minutes_by_meeting_no(meeting_no)


def require_tool_token(authorization: str) -> None:
    """校验旧工具服务 Bearer Token。"""
    expected = get_settings().tool_server_token
    if not expected or authorization != f"Bearer {expected}":
        raise unauthorized("工具服务 Token 无效")


def system_tool_user(db: Session) -> User:
    """为工具搜索构造系统视角用户，默认使用第一个管理员。"""
    user = db.query(User).filter(User.role == "admin").first()
    if user:
        return user
    return db.query(User).first()
