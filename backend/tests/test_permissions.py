from datetime import datetime

from app.services.permissions import (
    can_edit_topic,
    can_manage_ai_scope,
    can_manage_meetings,
    can_share_topic,
    can_update_own_action_item_after_meeting,
    can_view_meeting,
    can_view_meeting_detail,
    can_view_meeting_followup,
    can_view_meeting_topic,
    can_view_topic,
    can_view_topic_attachment,
    meeting_permission_context,
)


class FakeGroup:
    def __init__(self, code):
        self.code = code


class FakeUser:
    def __init__(self, user_id=1, role="user", group=None):
        self.id = user_id
        self.role = role
        self.group = group


class FakeShare:
    def __init__(self, user_id):
        self.user_id = user_id


class FakeTopic:
    def __init__(self, created_by=1, workflow_status="draft", shares=None, meeting=None, requested_meeting=None):
        self.created_by = created_by
        self.workflow_status = workflow_status
        self.shares = shares or []
        self.meeting = meeting
        self.requested_meeting = requested_meeting

    @property
    def shared_user_ids(self):
        return {share.user_id for share in self.shares}


class FakeMeeting:
    def __init__(self, status="preparing", participant_user_ids=None, actual_end_at=None):
        self.status = status
        self.actual_end_at = actual_end_at
        self.created_by = 1
        self.host_user_id = 2
        self.organizer_user_id = None
        self.recorder_user_id = None
        self.participant_user_ids = participant_user_ids or []


def test_crm_group_can_manage_meetings_like_legacy_quasi_admin():
    assert can_manage_meetings(FakeUser(role="user", group=FakeGroup("crm"))) is True
    assert can_manage_meetings(FakeUser(role="admin")) is True
    assert can_manage_meetings(FakeUser(role="user", group=FakeGroup("tpe"))) is False


def test_crm_group_can_manage_global_ai_scope():
    """CRM 组沿用准管理员权限，可以维护全局 AI 模板。"""
    assert can_manage_ai_scope("GLOBAL", FakeUser(group=FakeGroup("crm"))) is True


def test_topic_creator_and_admin_can_manage_share():
    """Topic 授权管理沿用旧系统规则：创建人和管理员可授权查看。"""
    topic = FakeTopic(created_by=10)
    assert can_share_topic(topic, FakeUser(user_id=10)) is True
    assert can_share_topic(topic, FakeUser(user_id=99, role="admin")) is True
    assert can_share_topic(topic, FakeUser(user_id=11)) is False


def test_shared_user_can_view_but_cannot_edit_topic():
    """被授权用户只有查看权限，不应获得编辑或提交能力。"""
    topic = FakeTopic(created_by=10, workflow_status="draft", shares=[FakeShare(user_id=20)])
    shared_user = FakeUser(user_id=20)
    assert can_view_topic(topic, shared_user) is True
    assert can_edit_topic(topic, shared_user) is False


def test_participant_can_view_meeting_only_after_completed():
    """参会人会议权限在会议结束前不扩权，结束后才可查看会后内容。"""
    participant = FakeUser(user_id=30)
    assert can_view_meeting(FakeMeeting(status="preparing", participant_user_ids=[30]), participant) is False
    assert can_view_meeting(FakeMeeting(status="in_progress", participant_user_ids=[30]), participant) is False
    assert can_view_meeting(FakeMeeting(status="completed", participant_user_ids=[30]), participant) is True
    assert can_view_meeting(FakeMeeting(status="in_progress", participant_user_ids=[30], actual_end_at=datetime(2026, 6, 6, 17, 0)), participant) is True


def test_participant_topic_visibility_follows_meeting_finish_status():
    """参会人查看会议内 Topic/附件/Copilot 上下文也必须等会议完成后。"""
    participant = FakeUser(user_id=30)
    before = FakeTopic(created_by=10, workflow_status="approved", meeting=FakeMeeting(status="preparing", participant_user_ids=[30]))
    after = FakeTopic(created_by=10, workflow_status="approved", meeting=FakeMeeting(status="completed", participant_user_ids=[30]))
    assert can_view_meeting_topic(before, participant) is False
    assert can_view_topic_attachment(before, participant) is False
    assert can_view_meeting_topic(after, participant) is True
    assert can_view_topic_attachment(after, participant) is True


def test_topic_creator_can_view_own_meeting_topic_before_meeting_visible():
    """Topic 创建人会前可以查看自己的会议内 Topic 和材料，但不是整场会议权限。"""
    creator = FakeUser(user_id=10)
    topic = FakeTopic(created_by=10, workflow_status="approved", meeting=FakeMeeting(status="preparing", participant_user_ids=[]))
    assert can_view_topic(topic, creator) is True
    assert can_view_meeting_topic(topic, creator) is True
    assert can_view_topic_attachment(topic, creator) is True


def test_participant_and_topic_creator_combines_topic_permission_before_finish():
    """同一用户既是参会人又是 Topic 提报人时，不能只按参会人会前收缩规则判断。"""
    user = FakeUser(user_id=10)
    meeting = FakeMeeting(status="preparing", participant_user_ids=[10])
    topic = FakeTopic(created_by=10, workflow_status="approved", meeting=meeting)
    assert can_view_meeting(meeting, user) is False
    assert can_view_meeting_topic(topic, user) is True
    assert can_view_topic_attachment(topic, user) is True


def test_meeting_permission_context_is_single_source_for_participant_cutover():
    """会议权限矩阵应统一表达参会人会前收缩、会后开放的切换点。"""
    participant = FakeUser(user_id=30)
    before = meeting_permission_context(FakeMeeting(status="agenda_locked", participant_user_ids=[30]), participant)
    after = meeting_permission_context(FakeMeeting(status="completed", participant_user_ids=[30]), participant)
    assert before.can_view is False
    assert before.participant_after_finish is False
    assert "参会人（会后可见）" in before.role_labels
    assert after.can_view is True
    assert after.can_view_followup is True
    assert after.participant_after_finish is True


def test_detail_and_followup_do_not_open_for_participant_before_finish():
    """会议详情和会后追踪入口都不能在会前对普通参会人开放。"""
    participant = FakeUser(user_id=30)
    meeting = FakeMeeting(status="in_progress", participant_user_ids=[30])
    assert can_view_meeting_detail(meeting, participant) is False
    assert can_view_meeting_followup(meeting, participant) is False
    assert can_update_own_action_item_after_meeting(meeting, participant) is False


def test_participant_can_read_followup_and_update_own_action_after_finish():
    """会议结束后参会人获得会后查看能力，行动项负责人才能更新自己的状态。"""
    participant = FakeUser(user_id=30)
    meeting = FakeMeeting(status="completed", participant_user_ids=[30])
    assert can_view_meeting_detail(meeting, participant) is True
    assert can_view_meeting_followup(meeting, participant) is True
    assert can_update_own_action_item_after_meeting(meeting, participant) is True
