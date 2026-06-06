from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.domains.constants import FILEVIEW_DOCUMENT_EXTENSIONS, PREVIEWABLE_EXTENSIONS
from app.models.mixins import utc_now


class Attachment(Base):
    """Topic 附件。

    附件存储路径不直接写入数据库，后续统一由文件服务根据 Topic 状态计算，
    这样可以修复旧系统草稿/开放提交附件路径不一致的问题。
    """

    __tablename__ = "attachments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    topic_id: Mapped[int] = mapped_column(ForeignKey("topics.id"), index=True, nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(20), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    uploaded_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    uploaded_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    topic = relationship("Topic", back_populates="attachments")

    @property
    def effective_file_type(self) -> str:
        if self.file_type:
            return self.file_type.lower()
        for filename in (self.original_filename, self.stored_filename):
            if filename and "." in filename:
                return filename.rsplit(".", 1)[1].lower()
        return ""

    @property
    def can_preview_inline(self) -> bool:
        return self.effective_file_type in PREVIEWABLE_EXTENSIONS

    @property
    def is_image(self) -> bool:
        return self.effective_file_type in {"png", "jpg", "jpeg"}

    @property
    def is_powerpoint(self) -> bool:
        return self.effective_file_type in {"ppt", "pptx"}

    @property
    def is_fileview_document(self) -> bool:
        return self.effective_file_type in FILEVIEW_DOCUMENT_EXTENSIONS
