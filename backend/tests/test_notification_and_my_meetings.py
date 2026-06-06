from app.services.meeting_service import MeetingService
from app.services.notification_service import NotificationService


class FakeNotification:
    """模拟站内通知对象。"""

    def __init__(self, user_id):
        self.user_id = user_id


class FakeDbForNotification:
    """模拟通知服务需要的最小数据库会话。"""

    def __init__(self):
        self.added = []
        self.committed = False
        self.refreshed = []

    def add(self, item):
        self.added.append(item)

    def commit(self):
        self.committed = True

    def flush(self):
        pass

    def refresh(self, item):
        self.refreshed.append(item)


class FakeEmailDelivery:
    """模拟邮件投递服务，避免批量通知单测依赖真实数据库关系。"""

    def __init__(self):
        self.created = []

    def create_for_notification(self, notification):
        self.created.append(notification)


class FakeUser:
    """模拟当前用户。"""

    id = 7


class FakeMeetingForRoles:
    """模拟我的会议角色判断所需字段。"""

    created_by = 7
    host_user_id = 7
    organizer_user_id = None
    recorder_user_id = 8
    participant_user_ids = []


def test_notify_users_deduplicates_and_excludes_actor():
    """批量通知应去重，并排除动作发起人本人。"""
    db = FakeDbForNotification()
    service = NotificationService(db)
    service.email_delivery = FakeEmailDelivery()
    notifications = service.notify_users({1, 1, 2, 7, None}, "标题", "内容", exclude_user_ids={7})
    assert [item.user_id for item in notifications] == [1, 2]
    assert [item.user_id for item in service.email_delivery.created] == [1, 2]
    assert db.committed is True


def test_notification_keyword_category_aliases_match_chinese_business_terms():
    """通知搜索应支持用户看到的中文类型词，而不是要求用户输入内部枚举。"""
    service = object.__new__(NotificationService)
    assert service._keyword_category_aliases("行动项状态") == ["followup"]
    assert service._keyword_category_aliases("Topic 审批") == ["topic"]
    assert service._keyword_category_aliases("会议提醒") == ["meeting"]
    assert service._keyword_category_aliases("无匹配关键词") == []


def test_my_meeting_roles_describe_current_user_relation():
    """我的会议角色标签应准确反映当前用户与会议的业务关系。"""
    service = object.__new__(MeetingService)
    roles = service._my_meeting_roles(FakeMeetingForRoles(), FakeUser(), my_topic_count=2, my_action_item_count=1)
    assert roles == ["主持人", "创建人", "Topic 提报人", "行动项负责人"]


def test_my_meeting_roles_include_participant_relation():
    """我的会议角色应能识别普通参会人。"""
    service = object.__new__(MeetingService)
    roles = service._my_meeting_roles(FakeMeetingForRoles(), FakeUser(), my_topic_count=0, my_action_item_count=0, is_participant=True)
    assert roles == ["主持人", "创建人", "参会人"]


class FakeQueryRows:
    """模拟 SQLAlchemy 查询链，返回 Topic 创建人。"""

    def filter(self, *args, **kwargs):
        return self

    def distinct(self):
        return self

    def all(self):
        return [(21,), (22,)]


class FakeDbForMeetingReminder:
    """模拟会议提醒相关人聚合需要的数据库查询。"""

    def query(self, *args, **kwargs):
        return FakeQueryRows()


class FakeMeetingForReminder:
    """模拟会议提醒相关字段。"""

    id = 12
    created_by = 1
    host_user_id = 2
    organizer_user_id = 3
    recorder_user_id = None
    participant_user_ids = [4, 5]


def test_meeting_reminder_collects_all_related_users():
    """会议提醒应覆盖创建人、主持/组织/参会人和 Topic 创建人。"""
    service = object.__new__(NotificationService)
    service.db = FakeDbForMeetingReminder()
    assert service._meeting_user_ids(FakeMeetingForReminder()) == {1, 2, 3, 4, 5, 21, 22}
