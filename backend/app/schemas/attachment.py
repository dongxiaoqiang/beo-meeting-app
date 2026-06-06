from datetime import datetime

from app.schemas.common import OrmSchema


class AttachmentOut(OrmSchema):
    """附件响应 DTO。

    只暴露页面需要展示和操作的字段，真实磁盘路径始终留在后端服务层，避免前端依赖存储细节。
    """

    id: int
    topic_id: int
    original_filename: str
    stored_filename: str
    file_type: str
    file_size: int
    uploaded_by: int | None
    uploaded_at: datetime
    can_preview_inline: bool
    effective_file_type: str
