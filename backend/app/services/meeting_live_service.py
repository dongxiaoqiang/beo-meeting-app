from datetime import datetime

from sqlalchemy.orm import Session

from app.core.time_utils import app_now
from app.core.errors import bad_request, forbidden, not_found
from app.models import MeetingLiveState, Topic, User
from app.repositories.meeting_repository import MeetingRepository
from app.schemas.meeting import MeetingLiveStateUpdate
from app.services.permissions import can_review_meeting, can_view_meeting_detail
from app.services.meeting_state_machine import meeting_state_machine


def utc_now() -> datetime:
    """生成与数据库 DateTime 字段兼容的系统业务时区 naive 时间。"""
    return app_now()


class MeetingLiveService:
    """会中状态服务。

    前端倒计时只能代表本机状态；会中页面需要多人一致，所以这里集中维护当前 Topic 和计时器。
    """

    def __init__(self, db: Session):
        self.db = db
        self.meetings = MeetingRepository(db)

    def get_state(self, meeting_no: str, user: User) -> MeetingLiveState:
        meeting = self.meetings.get_by_no(meeting_no)
        if not meeting:
            raise not_found("会议不存在")
        if not can_view_meeting_detail(meeting, user):
            raise forbidden()
        state = self._ensure_state(meeting.id)
        self._refresh_running_timer(state)
        return state

    def update_state(self, meeting_no: str, payload: MeetingLiveStateUpdate, user: User) -> MeetingLiveState:
        meeting = self.meetings.get_by_no(meeting_no)
        if not meeting:
            raise not_found("会议不存在")
        if not can_review_meeting(meeting, user):
            raise forbidden()
        state = self._ensure_state(meeting.id)
        now = utc_now()
        if payload.action in {"pause_topic", "finish_topic", "skip_topic"}:
            self._refresh_running_timer(state, now)
        if payload.action == "set_topic":
            meeting_state_machine.assert_can_update_live(meeting)
            topic = self._meeting_topic(meeting.id, payload.topic_id)
            state.current_topic_id = topic.id
            state.running = 0
            state.timer_started_at = None
            state.timer_paused_remaining_seconds = topic.duration_minutes * 60
        elif payload.action == "start_topic":
            meeting_state_machine.assert_can_update_live(meeting)
            topic = self._meeting_topic(meeting.id, payload.topic_id or state.current_topic_id)
            state.current_topic_id = topic.id
            topic.status = "presenting"
            topic.actual_started_at = topic.actual_started_at or now
            topic.actual_finished_at = None
            topic.actual_duration_seconds = None
            topic.overrun_seconds = 0
            state.running = 1
            state.timer_started_at = now
            state.timer_paused_remaining_seconds = payload.remaining_seconds or state.timer_paused_remaining_seconds or topic.duration_minutes * 60
        elif payload.action == "pause_topic":
            meeting_state_machine.assert_can_update_live(meeting)
            current_remaining = state.timer_paused_remaining_seconds
            state.running = 0
            state.timer_started_at = None
            state.timer_paused_remaining_seconds = current_remaining if current_remaining is not None else payload.remaining_seconds or 0
        elif payload.action == "finish_topic":
            meeting_state_machine.assert_can_update_live(meeting)
            topic = self._meeting_topic(meeting.id, payload.topic_id or state.current_topic_id)
            if state.current_topic_id != topic.id or not state.running or not state.timer_started_at or topic.status != "presenting":
                raise bad_request("请先开始当前 Topic 后再完成汇报")
            self._finish_topic_timing(topic, state.timer_paused_remaining_seconds, now)
            topic.status = "presented"
            state.current_topic_id = topic.id
            state.running = 0
            state.timer_started_at = None
            state.timer_paused_remaining_seconds = 0
        elif payload.action == "skip_topic":
            meeting_state_machine.assert_can_update_live(meeting)
            topic = self._meeting_topic(meeting.id, payload.topic_id or state.current_topic_id)
            topic.status = "skipped"
            state.current_topic_id = topic.id
            state.running = 0
            state.timer_started_at = None
        state.updated_by = user.id
        state.updated_at = now
        self._refresh_running_timer(state, now)
        self.db.commit()
        self.db.refresh(state)
        return state

    def _ensure_state(self, meeting_id: int) -> MeetingLiveState:
        state = self.db.get(MeetingLiveState, meeting_id)
        if state:
            return state
        state = MeetingLiveState(meeting_id=meeting_id, running=0)
        self.db.add(state)
        self.db.flush()
        return state

    def _refresh_running_timer(self, state: MeetingLiveState, now: datetime | None = None) -> None:
        """按服务端时间扣减倒计时剩余秒数。

        会中页可能被多人打开，不能只依赖某一个浏览器本地的 setInterval。
        """
        if not state.running or not state.timer_started_at:
            return
        now = now or utc_now()
        base_remaining = state.timer_paused_remaining_seconds or 0
        elapsed_seconds = max(0, int((now - state.timer_started_at).total_seconds()))
        remaining = base_remaining - elapsed_seconds
        state.timer_paused_remaining_seconds = remaining
        # 会中展示需要持续显示“已超时多久”，所以到 0 后不自动停表，由主持人手动暂停/完成。
        state.timer_started_at = now

    def _meeting_topic(self, meeting_id: int, topic_id: int | None) -> Topic:
        if not topic_id:
            raise bad_request("请选择当前 Topic")
        topic = self.db.get(Topic, topic_id)
        if not topic or topic.meeting_id != meeting_id:
            raise bad_request("Topic 不属于当前会议")
        return topic

    def _finish_topic_timing(self, topic: Topic, remaining_seconds: int | None, now: datetime) -> None:
        """落库 Topic 实际汇报耗时。

        会中倒计时只是提醒工具；完成 Topic 后不再继续计时，而是沉淀真实汇报开始、结束、耗时和超时秒数。
        """
        planned_seconds = max(1, topic.duration_minutes or 1) * 60
        remaining = remaining_seconds if remaining_seconds is not None else 0
        actual_seconds = max(0, planned_seconds - remaining)
        if remaining < 0:
            actual_seconds = planned_seconds + abs(remaining)
        topic.actual_started_at = topic.actual_started_at or now
        topic.actual_finished_at = now
        topic.actual_duration_seconds = actual_seconds
        topic.overrun_seconds = max(0, actual_seconds - planned_seconds)
