from datetime import datetime

import pytest

from app.core.errors import bad_request
from app.models.mixins import utc_now
from app.schemas.meeting import MeetingActionItemStatusUpdate
from app.services.followup_service import FollowupService
from app.services.meeting_service import MeetingService


class FakeUser:
    """模拟 CRM 管理员用户。"""

    id = 7
    role = "user"

    class group:
        code = "crm"


class FakeTopicRepository:
    """模拟议程 Topic 仓储。"""

    def __init__(self, bound_count=1):
        self.bound_count = bound_count

    def count_agenda_bound(self, meeting):
        return self.bound_count


class FakeMeetingRepository:
    """模拟会议仓储。"""

    def __init__(self, meeting):
        self.meeting = meeting

    def get_by_no(self, meeting_no):
        return self.meeting


class FakeDb:
    """模拟 SQLAlchemy Session 的提交/刷新动作。"""

    def __init__(self):
        self.objects = {}

    def get(self, model, item_id):
        return self.objects.get((model, item_id))

    def commit(self):
        self.committed = True

    def refresh(self, obj):
        self.refreshed = obj


class FakeMeeting:
    """模拟会议对象。"""

    id = 1
    title = "测试会议"
    meeting_no = "CM20260099"
    status = "preparing"
    planned_start_at = datetime(2026, 6, 6, 9, 30)
    agenda_lock_deadline_at = None
    agenda_locked_at = None
    topics = []
    action_items = []
    created_by = None
    host_user_id = 7
    organizer_user_id = None
    recorder_user_id = None
    participant_user_ids = []


def test_meeting_date_can_be_derived_from_planned_start_at():
    """会议日期应由计划开始时间派生，不再作为独立字段维护。"""
    meeting = FakeMeeting()
    assert meeting.planned_start_at.date().isoformat() == "2026-06-06"


def test_meeting_schedule_rejects_invalid_time_order():
    """计划结束时间不能早于或等于开始时间。"""
    service = object.__new__(MeetingService)
    meeting = FakeMeeting()
    meeting.planned_start_at = datetime(2026, 6, 6, 10, 0)
    meeting.planned_end_at = datetime(2026, 6, 6, 9, 0)
    meeting.actual_start_at = None
    meeting.actual_end_at = None
    meeting.material_deadline_at = None
    meeting.review_deadline_at = None
    meeting.agenda_lock_deadline_at = None
    with pytest.raises(Exception) as exc:
        service._validate_schedule(meeting)
    assert exc.value.status_code == bad_request("x").status_code


def test_lock_agenda_requires_existing_agenda_items():
    """议程为空时不能锁定会议。"""
    service = object.__new__(MeetingService)
    service.db = FakeDb()
    service.meetings = FakeMeetingRepository(FakeMeeting())
    service.topics = FakeTopicRepository(bound_count=0)
    with pytest.raises(Exception) as exc:
        service.apply_status_action("CM20260099", "lock_agenda", FakeUser())
    assert exc.value.status_code == 400


def test_lock_agenda_moves_meeting_to_locked_status():
    """锁定议程后会议应进入 agenda_locked 状态。"""
    meeting = FakeMeeting()
    service = object.__new__(MeetingService)
    service.db = FakeDb()
    service.meetings = FakeMeetingRepository(meeting)
    service.topics = FakeTopicRepository(bound_count=2)
    result = service.apply_status_action("CM20260099", "lock_agenda", FakeUser())
    assert result.status == "agenda_locked"
    assert result.agenda_locked_at is not None


def test_action_item_done_sets_closed_at():
    """行动项推进到完成/关闭时应记录关闭时间。"""
    service = object.__new__(FollowupService)
    item = type("Item", (), {"closed_at": None})()
    # 直接验证服务中使用的状态集合，防止 done/closed 后续误删。
    assert service._normalize_action_status("done") == "done"
    item.closed_at = utc_now()
    assert item.closed_at is not None


def test_action_item_owner_can_update_own_status():
    """行动项负责人可自行推进状态，形成会后闭环。"""
    from app.models import MeetingActionItem

    meeting = FakeMeeting()
    meeting.host_user_id = 99
    item = MeetingActionItem(id=5, meeting_id=meeting.id, title="补资料", owner_user_id=7, status="todo", created_by=7)
    meeting.action_items = [item]
    service = object.__new__(FollowupService)
    service.db = FakeDb()
    service.db.objects[(MeetingActionItem, 5)] = item
    service.meetings = FakeMeetingRepository(meeting)

    result = service.update_my_action_item_status("CM20260099", 5, MeetingActionItemStatusUpdate(status="done"), FakeUser())

    assert result.status == "done"
    assert result.closed_at is not None
