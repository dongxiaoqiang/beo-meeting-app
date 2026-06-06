from sqlalchemy.orm import Session

from app.core.errors import forbidden, not_found
from app.models import MeetingMinutes, User
from app.repositories.meeting_repository import MeetingRepository
from app.schemas.meeting import MeetingMinutesUpsert
from app.services.permissions import can_review_meeting
from app.services.meeting_state_machine import meeting_state_machine


class MinutesService:
    """会议纪要服务。

    一场会议最多一条纪要；主持人、CRM/admin 可以编辑，参会 Topic 可见用户可随会议详情查看。
    """

    def __init__(self, db: Session):
        self.db = db
        self.meetings = MeetingRepository(db)

    def get_minutes(self, meeting_no: str) -> MeetingMinutes | None:
        meeting = self.meetings.get_by_no(meeting_no)
        if not meeting:
            raise not_found("会议不存在")
        return meeting.minutes

    def upsert_minutes(self, meeting_no: str, payload: MeetingMinutesUpsert, user: User) -> MeetingMinutes:
        meeting = self.meetings.get_by_no(meeting_no)
        if not meeting:
            raise not_found("会议不存在")
        if not can_review_meeting(meeting, user):
            raise forbidden()
        meeting_state_machine.assert_can_edit_followup(meeting)
        minutes = meeting.minutes
        if not minutes:
            minutes = MeetingMinutes(meeting_id=meeting.id, created_by=user.id)
            self.db.add(minutes)
        minutes.summary = payload.summary.strip()
        minutes.decisions = payload.decisions.strip()
        minutes.action_items = payload.action_items.strip()
        self.db.commit()
        self.db.refresh(minutes)
        return minutes
