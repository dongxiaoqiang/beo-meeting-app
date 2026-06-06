import mimetypes
import uuid
from base64 import b64encode
from pathlib import Path
from urllib.parse import quote, urlencode

from fastapi import UploadFile
from sqlalchemy.orm import Session
from werkzeug.utils import secure_filename

from app.core.config import get_settings
from app.core.errors import bad_request, forbidden, not_found
from app.core.logging import get_app_logger
from app.domains.attachments import extension_from_filename
from app.models import Attachment, User
from app.repositories.attachment_repository import AttachmentRepository
from app.repositories.topic_repository import TopicRepository
from app.services.attachment_storage import AttachmentStorage
from app.services.permissions import can_edit_topic, can_view_topic_attachment


logger = get_app_logger("file")


class FileService:
    """附件应用服务。

    负责上传、下载、预览和删除的业务规则；磁盘目录细节委托给 AttachmentStorage。
    """

    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()
        self.topics = TopicRepository(db)
        self.attachments = AttachmentRepository(db)
        self.storage = AttachmentStorage()

    async def upload_topic_attachment(self, topic_id: int, file: UploadFile, user: User) -> Attachment:
        topic = self.topics.get(topic_id)
        if not topic:
            raise not_found("Topic 不存在")
        if not can_edit_topic(topic, user):
            raise forbidden()
        self._assert_attachment_mutable(topic)
        original = secure_filename(file.filename or "")
        extension = extension_from_filename(original)
        if not original or extension not in self.settings.allowed_extensions:
            raise bad_request("附件类型不支持")
        target_dir = self.storage.topic_dir(topic)
        target_dir.mkdir(parents=True, exist_ok=True)
        stored_filename = f"{uuid.uuid4().hex}.{extension}"
        target_path = target_dir / stored_filename
        file_size = await self._write_upload(file, target_path)
        attachment = Attachment(
            topic_id=topic.id,
            original_filename=original,
            stored_filename=stored_filename,
            file_type=extension,
            file_size=file_size,
            uploaded_by=user.id,
        )
        created = self.attachments.create(attachment)
        logger.info(
            "attachment_upload attachment_id=%s topic_id=%s user_id=%s filename=%s size=%s",
            created.id,
            topic.id,
            user.id,
            created.original_filename,
            created.file_size,
        )
        return created

    def get_file(self, attachment_id: int, user: User) -> tuple[Attachment, Path, str]:
        attachment = self.attachments.get(attachment_id)
        if not attachment:
            raise not_found("附件不存在")
        # 附件一旦进入会议议程，就按会议内 Topic 权限收缩，避免 Topic 创建人通过文件 URL 旁路会议权限。
        if not can_view_topic_attachment(attachment.topic, user):
            raise forbidden()
        path = self.storage.topic_dir(attachment.topic) / attachment.stored_filename
        if not path.exists():
            raise not_found("附件文件不存在")
        media_type = mimetypes.guess_type(attachment.original_filename)[0] or "application/octet-stream"
        logger.info("attachment_access attachment_id=%s topic_id=%s user_id=%s", attachment.id, attachment.topic_id, user.id)
        return attachment, path, media_type

    def ensure_previewable(self, attachment: Attachment) -> None:
        if not attachment.can_preview_inline:
            raise bad_request("该附件类型暂不支持预览")

    def kkfileview_preview_url(self, attachment: Attachment, access_token: str) -> str:
        """生成 kkFileView 在线预览地址。

        kkFileView 从 onlinePreview 入口读取原始文件 URL；附件下载接口本身没有文件后缀，
        按集成说明补充 fullfilename，确保 Office/PDF 类型可以被正确识别。
        """
        public_base_url = self.settings.public_base_url.rstrip("/")
        kkfileview_base_url = self.settings.kkfileview_base_url.rstrip("/")
        query = urlencode({"access_token": access_token, "fullfilename": attachment.original_filename})
        origin_url = f"{public_base_url}/api/attachments/{attachment.id}/download?{query}"
        # kkFileView 文档等同使用 encodeURIComponent，Base64 中的 /、+、= 也需要完整转义。
        encoded_url = quote(b64encode(origin_url.encode("utf-8")).decode("ascii"), safe="")
        return f"{kkfileview_base_url}/onlinePreview?url={encoded_url}"

    def delete_attachment(self, attachment_id: int, user: User) -> None:
        attachment = self.attachments.get(attachment_id)
        if not attachment:
            raise not_found("附件不存在")
        if not can_edit_topic(attachment.topic, user):
            raise forbidden()
        self._assert_attachment_mutable(attachment.topic)
        path = self.storage.topic_dir(attachment.topic) / attachment.stored_filename
        if path.exists():
            path.unlink()
        self.attachments.delete(attachment)
        logger.info("attachment_delete attachment_id=%s user_id=%s", attachment_id, user.id)

    async def _write_upload(self, file: UploadFile, target_path: Path) -> int:
        """分块写入上传文件，并在超过大小限制时清理半成品。"""
        size = 0
        try:
            with target_path.open("wb") as output:
                while True:
                    chunk = await file.read(1024 * 1024)
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > self.settings.max_upload_size:
                        raise bad_request("附件超过大小限制")
                    output.write(chunk)
        except Exception:
            if target_path.exists():
                target_path.unlink()
            raise
        finally:
            await file.close()
        return size

    def _assert_attachment_mutable(self, topic) -> None:
        """附件属于 Topic 材料，会议完成后必须随 Topic 一起归档。

        会后只开放纪要、决议和行动项，不能再通过附件接口绕过页面修改会议材料。
        """
        if topic and topic.meeting and topic.meeting.status not in {"draft", "preparing", "agenda_locked", "in_progress"}:
            raise bad_request("当前会议状态不允许修改 Topic 附件")
