from datetime import datetime

from app.api.routers.agenda import _agenda_page


class FakeMeeting:
    """构造议程入口分页测试需要的最小会议对象。"""

    id = 1
    meeting_no = "CM20260001"
    title = "本周三 BEO Meeting"
    planned_start_at = datetime(2026, 6, 10, 19, 30)
    planned_end_at = datetime(2026, 6, 10, 20, 0)
    actual_start_at = None
    actual_end_at = None
    timezone = "Asia/Shanghai"
    meeting_method = "线下"
    room = "采购会议室"
    material_deadline_at = None
    review_deadline_at = None
    agenda_lock_deadline_at = None
    agenda_locked_at = None
    agenda_lock_at = None
    host_dept = "采购部"
    location_text = "采购会议室 / 线下"
    host_text = "采购部"
    location = "采购会议室 / 线下"
    host = "采购部"
    status = "preparing"
    created_by = 1
    host_user_id = 1
    organizer_user_id = None
    recorder_user_id = None
    participant_user_ids = []
    participant_users = []
    created_at = datetime(2026, 6, 5, 19, 0)
    updated_at = datetime(2026, 6, 6, 8, 0)

    @property
    def meeting_date(self):
        """会议日期由计划开始时间派生。"""
        return self.planned_start_at.date()


def test_agenda_page_uses_unified_page_shape():
    """议程入口应返回 items/total/page/page_size，前端分页组件才能统一处理。"""
    result = _agenda_page([{"meeting": FakeMeeting(), "bound_count": 2, "pool_count": 3}], page=1, page_size=20)
    assert result["total"] == 1
    assert result["page"] == 1
    assert result["page_size"] == 20
    assert result["items"][0].bound_count == 2
    assert result["items"][0].pool_count == 3
    assert result["items"][0].meeting.meeting_no == "CM20260001"
