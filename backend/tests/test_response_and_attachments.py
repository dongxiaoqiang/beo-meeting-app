from app.api.responses import ok
from app.domains.attachments import attachment_bucket_for_topic, extension_from_filename


class DummyTopic:
    """用于验证附件路径规则的轻量对象。"""

    def __init__(self, meeting_id=None, requested_meeting_id=None):
        self.meeting_id = meeting_id
        self.requested_meeting_id = requested_meeting_id


def test_success_response_envelope():
    """所有 JSON 接口应遵守统一响应外壳。"""
    payload = ok(data={"id": 1}, message="完成")
    assert payload == {"success": True, "code": "OK", "message": "完成", "data": {"id": 1}}


def test_attachment_bucket_prefers_bound_meeting():
    """附件目录优先使用已绑定会议，未绑定时使用申请会议，开放草稿落到 draft。"""
    assert attachment_bucket_for_topic(DummyTopic(meeting_id=10, requested_meeting_id=20)) == "10"
    assert attachment_bucket_for_topic(DummyTopic(requested_meeting_id=20)) == "20"
    assert attachment_bucket_for_topic(DummyTopic()) == "draft"


def test_extension_from_filename_is_safe_lowercase():
    """文件扩展名统一小写；无扩展名时返回空字符串。"""
    assert extension_from_filename("Demo.PPTX") == "pptx"
    assert extension_from_filename("README") == ""
