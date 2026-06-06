from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Header, Query, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.api.responses import ok
from app.db.session import get_db
from app.models import User
from app.schemas.attachment import AttachmentOut
from app.services.audit_service import AuditService
from app.services.file_service import FileService


router = APIRouter(tags=["attachments"])


def resolve_access_token(authorization: str, access_token: str) -> str:
    """解析用于 kkFileView 回源下载的原始 token。

    页面内 API 请求通常带 Authorization 头；iframe/new window 预览则只能依赖查询参数。
    生成给 kkFileView 的下载 URL 时优先复用请求头中的 Bearer token，避免前端漏传 query 后预览失效。
    """
    prefix = "Bearer "
    return authorization[len(prefix):].strip() if authorization.startswith(prefix) else access_token.strip()


@router.post("/topics/{topic_id}/attachments")
async def upload_topic_attachment(
    topic_id: int,
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """上传 Topic 附件。"""
    attachment = await FileService(db).upload_topic_attachment(topic_id, file, user)
    AuditService(db).record(
        user=user,
        action="upload_attachment",
        target_type="attachment",
        target_id=attachment.id,
        target_label=attachment.original_filename,
        metadata={"topic_id": topic_id, "file_size": attachment.file_size},
        request=request,
    )
    return ok(data=AttachmentOut.model_validate(attachment), message="附件已上传")


@router.get("/attachments/{attachment_id}/download")
def download_attachment(attachment_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """下载附件。"""
    attachment, path, media_type = FileService(db).get_file(attachment_id, user)
    headers = {"Content-Disposition": f"attachment; filename*=UTF-8''{quote(attachment.original_filename)}"}
    return FileResponse(path, media_type=media_type, headers=headers)


@router.get("/attachments/{attachment_id}/preview-url")
def preview_attachment_url(
    attachment_id: int,
    access_token: str = Query(default=""),
    authorization: str = Header(default=""),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """返回 kkFileView 预览地址。

    前端 iframe 直接加载 kkFileView；权限仍先经过本接口校验，kkFileView 再用下载 URL 获取文件。
    """
    service = FileService(db)
    attachment, _, _ = service.get_file(attachment_id, user)
    service.ensure_previewable(attachment)
    return ok(data={"preview_url": service.kkfileview_preview_url(attachment, resolve_access_token(authorization, access_token))})


@router.get("/attachments/{attachment_id}/preview")
def preview_attachment(
    attachment_id: int,
    access_token: str = Query(default=""),
    authorization: str = Header(default=""),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """兼容旧预览入口，直接重定向到 kkFileView。"""
    service = FileService(db)
    attachment, _, _ = service.get_file(attachment_id, user)
    service.ensure_previewable(attachment)
    return RedirectResponse(service.kkfileview_preview_url(attachment, resolve_access_token(authorization, access_token)))


@router.delete("/attachments/{attachment_id}")
def delete_attachment(attachment_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """删除附件。"""
    FileService(db).delete_attachment(attachment_id, user)
    AuditService(db).record(
        user=user,
        action="delete_attachment",
        target_type="attachment",
        target_id=attachment_id,
        request=request,
    )
    return ok(message="附件已删除")
