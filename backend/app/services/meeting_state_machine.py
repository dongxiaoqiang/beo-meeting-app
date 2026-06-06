from datetime import datetime

from app.core.errors import bad_request
from app.models import Meeting, Topic
from app.models.mixins import utc_now


class MeetingStateMachine:
    """会议状态机。

    会议状态只能通过业务动作推进；普通编辑、纪要保存、会中计时都不能绕过这里直接写 status。
    这样前端按钮、后端接口和后续批处理任务可以共享同一套状态约束。
    """

    ACTION_TARGETS = {
        "prepare": "preparing",
        "lock_agenda": "agenda_locked",
        "unlock_agenda": "preparing",
        "start_meeting": "in_progress",
        "end_meeting": "completed",
        "cancel_meeting": "cancelled",
    }

    ALLOWED_ACTIONS = {
        "draft": {"prepare", "lock_agenda", "cancel_meeting"},
        "preparing": {"lock_agenda", "cancel_meeting"},
        "agenda_locked": {"unlock_agenda", "start_meeting", "cancel_meeting"},
        "in_progress": {"end_meeting"},
        "completed": set(),
        "cancelled": set(),
    }

    BASIC_EDITABLE_STATUSES = {"draft", "preparing", "agenda_locked"}
    STRUCTURE_EDITABLE_STATUSES = {"draft", "preparing"}
    AGENDA_EDITABLE_STATUSES = {"draft", "preparing"}
    TOPIC_SUBMITTABLE_STATUSES = {"draft", "preparing"}
    TOPIC_APPROVABLE_STATUSES = {"preparing"}
    LIVE_MUTABLE_STATUSES = {"in_progress"}
    FOLLOWUP_EDITABLE_STATUSES = {"in_progress", "completed"}

    def transition(self, meeting: Meeting, action: str, *, agenda_topic_count: int = 0, now: datetime | None = None) -> str:
        """执行会议状态流转，并返回流转后的状态。"""
        current = meeting.status or "draft"
        if action not in self.ACTION_TARGETS:
            raise bad_request("未知会议动作")
        if action not in self.ALLOWED_ACTIONS.get(current, set()):
            raise bad_request(f"当前状态「{current}」不能执行该动作")

        now = now or utc_now()
        if action == "lock_agenda":
            if agenda_topic_count <= 0:
                raise bad_request("议程为空，不能锁定")
            meeting.agenda_locked_at = meeting.agenda_locked_at or now
        elif action == "start_meeting":
            if agenda_topic_count <= 0:
                raise bad_request("议程为空，不能开始会议")
            meeting.actual_start_at = meeting.actual_start_at or now
        elif action == "end_meeting":
            meeting.actual_end_at = now
        elif action == "unlock_agenda":
            # 解锁只回退状态，不清空实际锁定时间，便于审计和会前准备检查追溯。
            pass

        meeting.status = self.ACTION_TARGETS[action]
        return meeting.status

    def assert_can_edit_basic(self, meeting: Meeting) -> None:
        """校验会议基础信息是否允许编辑。"""
        if meeting.status not in self.BASIC_EDITABLE_STATUSES:
            raise bad_request("当前会议状态不允许编辑基础信息")

    def assert_can_edit_structure(self, meeting: Meeting) -> None:
        """校验会议结构字段是否允许编辑，例如议程、初始 Topic、主持账号。"""
        if meeting.status not in self.STRUCTURE_EDITABLE_STATUSES:
            raise bad_request("当前会议状态不允许编辑会议结构")

    def assert_can_edit_agenda(self, meeting: Meeting) -> None:
        """校验议程是否允许拖拽、加入或移出 Topic。"""
        if meeting.status not in self.AGENDA_EDITABLE_STATUSES:
            raise bad_request("会议状态不允许编辑议程")

    def assert_can_submit_topic(self, meeting: Meeting) -> None:
        """校验 Topic 是否可指定该会议提交。"""
        if meeting.status not in self.TOPIC_SUBMITTABLE_STATUSES:
            raise bad_request("目标会议当前不接受 Topic 提交")

    def assert_can_approve_topic(self, meeting: Meeting) -> None:
        """校验 Topic 是否可审批进入该会议议程。"""
        if meeting.status not in self.TOPIC_APPROVABLE_STATUSES:
            raise bad_request("目标会议当前不允许审批新的 Topic")

    def assert_can_update_live(self, meeting: Meeting) -> None:
        """校验会中 Topic 和计时器是否允许操作。"""
        if meeting.status not in self.LIVE_MUTABLE_STATUSES:
            raise bad_request("会议未开始或已结束，不能操作会中状态")

    def assert_can_edit_followup(self, meeting: Meeting) -> None:
        """校验纪要、决议、行动项是否允许维护。"""
        if meeting.status not in self.FOLLOWUP_EDITABLE_STATUSES:
            raise bad_request("会议尚未开始，不能维护纪要和会后事项")

    def assert_topic_live_mutation(self, meeting: Meeting, topic: Topic) -> None:
        """校验会中操作的 Topic 归属和会议状态。"""
        self.assert_can_update_live(meeting)
        if topic.meeting_id != meeting.id:
            raise bad_request("Topic 不属于当前会议")


meeting_state_machine = MeetingStateMachine()
