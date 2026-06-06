import pytest

from app.services.topic_service import TopicService


class FakeGroup:
    """模拟用户组。"""

    def __init__(self, code):
        self.code = code


class FakeUser:
    """模拟当前用户。"""

    def __init__(self, user_id=1, role="user", group=None):
        self.id = user_id
        self.role = role
        self.group = group


class FakeTopicRepository:
    """记录审批中心查询条件的轻量仓储。"""

    def __init__(self, hosted=None, all_items=None):
        self.hosted = hosted or []
        self.all_items = all_items or []
        self.called_with_host_user_id = None

    def list_submitted(self, host_user_id=None):
        self.called_with_host_user_id = host_user_id
        return self.all_items if host_user_id is None else self.hosted


def build_service(repository):
    service = TopicService(db=None)
    service.topics = repository
    return service


def test_crm_can_list_all_submitted_topics():
    """CRM/admin 审批中心可以查看全部待审批 Topic。"""
    repository = FakeTopicRepository(all_items=["topic"])
    result = build_service(repository).list_approvals(FakeUser(group=FakeGroup("crm")))
    assert result == ["topic"]
    assert repository.called_with_host_user_id is None


def test_host_user_only_lists_own_meeting_submitted_topics():
    """普通主持人只能查看自己主持会议下的待审批 Topic。"""
    repository = FakeTopicRepository(hosted=["hosted-topic"])
    result = build_service(repository).list_approvals(FakeUser(user_id=42))
    assert result == ["hosted-topic"]
    assert repository.called_with_host_user_id == 42


def test_user_without_hosted_approval_queue_is_forbidden():
    """没有待审批权限的普通用户不能进入审批中心。"""
    repository = FakeTopicRepository()
    with pytest.raises(Exception) as exc:
        build_service(repository).list_approvals(FakeUser(user_id=42))
    assert exc.value.status_code == 403
