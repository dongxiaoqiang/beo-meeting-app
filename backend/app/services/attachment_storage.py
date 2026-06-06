import shutil
from pathlib import Path

from app.core.config import get_settings
from app.domains.attachments import attachment_bucket_for_topic, attachment_topic_dir


class AttachmentStorage:
    """附件磁盘存储服务。

    数据库只记录文件名，路径统一由这里根据 Topic 状态推导。Topic 状态变化时调用 move_topic_folder，
    可以避免旧系统中“草稿/开放提交附件上传后，审批进入会议却找不到文件”的问题。
    """

    def __init__(self):
        self.upload_root = get_settings().upload_folder

    def topic_dir(self, topic) -> Path:
        return attachment_topic_dir(self.upload_root, topic.id, attachment_bucket_for_topic(topic))

    def topic_dir_by_bucket(self, topic_id: int, bucket: str) -> Path:
        return attachment_topic_dir(self.upload_root, topic_id, bucket)

    def move_topic_folder(self, topic_id: int, old_bucket: str, new_bucket: str) -> None:
        """迁移 Topic 附件目录。

        如果源目录不存在，说明该 Topic 还没有附件，直接跳过；如果目标目录已存在，则合并文件，避免覆盖。
        """
        if old_bucket == new_bucket:
            return
        old_dir = self.topic_dir_by_bucket(topic_id, old_bucket)
        new_dir = self.topic_dir_by_bucket(topic_id, new_bucket)
        if not old_dir.exists():
            return
        new_dir.parent.mkdir(parents=True, exist_ok=True)
        if not new_dir.exists():
            shutil.move(str(old_dir), str(new_dir))
            return
        for child in old_dir.iterdir():
            shutil.move(str(child), str(new_dir / child.name))
        try:
            old_dir.rmdir()
        except OSError:
            pass
