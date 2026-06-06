from sqlalchemy.orm import Session

from app.models import Attachment


class AttachmentRepository:
    """附件数据访问层。

    Repository 只负责数据库读写，磁盘路径和权限判断交给 Service 层处理。
    """

    def __init__(self, db: Session):
        self.db = db

    def get(self, attachment_id: int) -> Attachment | None:
        return self.db.get(Attachment, attachment_id)

    def create(self, attachment: Attachment) -> Attachment:
        self.db.add(attachment)
        self.db.commit()
        self.db.refresh(attachment)
        return attachment

    def delete(self, attachment: Attachment) -> None:
        self.db.delete(attachment)
        self.db.commit()
