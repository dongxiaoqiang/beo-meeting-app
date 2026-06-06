from app.services.meeting_service import MeetingService


class FakeMeeting:
    """模拟会议对象。"""

    def __init__(self, meeting_id, status_key):
        self.id = meeting_id
        self.status_key = status_key
        self.created_by = None
        self.host_user_id = None
        self.organizer_user_id = None
        self.recorder_user_id = None
        self.participant_user_ids = []


class FakeUser:
    """模拟 CRM 用户，避免普通用户会议可见性逻辑干扰筛选测试。"""

    id = 1
    role = "user"

    class group:
        code = "crm"


class FakeMeetingRepository:
    """记录会议列表查询参数。"""

    def __init__(self):
        self.called_with = None

    def list(self, **kwargs):
        self.called_with = kwargs
        return [FakeMeeting(1, "ready"), FakeMeeting(2, "risk")]


class FakeTopicRepository:
    """会议筛选测试不关注具体 Topic，只需要返回空列表。"""

    def list_for_meeting(self, meeting, user_id, reviewer=False, full_agenda=False):
        return []


class FakeReadinessService:
    """按会议对象预置的 status_key 返回准备度。"""

    def meeting_summary(self, meeting, topics):
        return {"score": 90 if meeting.status_key == "ready" else 30, "status_key": meeting.status_key, "status_label": meeting.status_key}


def build_service():
    service = object.__new__(MeetingService)
    service.db = None
    service.meetings = FakeMeetingRepository()
    service.topics = FakeTopicRepository()
    service.readiness = FakeReadinessService()
    return service


def test_meeting_list_passes_advanced_filters_to_repository():
    """会议室、Topic 类别和采购方向应下推到仓储层过滤。"""
    service = build_service()
    service.list_meetings(
        FakeUser(),
        search="BEO",
        status="preparing",
        room="PMD 会议室",
        topic_category="决策",
        procurement_scope="TPE",
    )
    assert "location_text" not in service.meetings.called_with
    assert service.meetings.called_with["room"] == "PMD 会议室"
    assert service.meetings.called_with["topic_category"] == "决策"
    assert service.meetings.called_with["procurement_scope"] == "TPE"


def test_meeting_list_filters_by_readiness_status_after_scoring():
    """准备度状态依赖计算结果，应在服务层计算后过滤。"""
    service = build_service()
    rows = service.list_meetings(FakeUser(), readiness_status="ready")
    assert [row["meeting"].id for row in rows] == [1]


def test_meeting_list_ignores_invalid_topic_filter_values():
    """非法 Topic 筛选值应被清空，避免前端自由字符串影响查询。"""
    service = build_service()
    service.list_meetings(FakeUser(), topic_category="任意", procurement_scope="unknown")
    assert service.meetings.called_with["topic_category"] == ""
    assert service.meetings.called_with["procurement_scope"] == ""
