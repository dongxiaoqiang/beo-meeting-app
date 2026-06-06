from pathlib import Path


def attachment_bucket_for_topic(topic) -> str:
    """计算 Topic 当前应使用的附件目录桶。

    旧系统在草稿、开放提交、已绑定会议之间使用了多套路径推导，容易导致文本抽取或下载找错目录。
    新系统统一从这里取值，并在 Topic 绑定会议或移出议程时迁移目录，保证文件和状态转换同步。
    """
    meeting_id = getattr(topic, "meeting_id", None) or getattr(topic, "requested_meeting_id", None)
    return str(meeting_id or "draft")


def attachment_topic_dir(upload_root: Path, topic_id: int, bucket: str) -> Path:
    """按统一目录规则生成 Topic 附件目录。"""
    return upload_root / str(bucket) / str(topic_id)


def extension_from_filename(filename: str) -> str:
    """提取小写扩展名，文件名不合法时返回空字符串。"""
    if not filename or "." not in filename:
        return ""
    return filename.rsplit(".", 1)[1].lower()
