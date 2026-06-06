from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models import Group, MeetingParticipant, User
from app.schemas.meeting import MeetingActionItemCreate, MeetingActionItemStatusUpdate, MeetingCreate, MeetingLiveStateUpdate, MeetingMinutesUpsert, TopicDecisionCreate
from app.schemas.topic import TopicCreate, TopicReview, TopicSubmit
from app.services.followup_service import FollowupService
from app.services.meeting_live_service import MeetingLiveService
from app.services.meeting_service import MeetingService
from app.services.minutes_service import MinutesService
from app.services.notification_service import NotificationService
from app.services.topic_service import TopicService


def make_session():
    """创建隔离的内存数据库，跑完整业务链路但不污染本机 PG 数据。"""
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine, expire_on_commit=False)()


def make_user(db, username: str, role: str = "user", group_code: str | None = None) -> User:
    """创建测试用户，按需绑定内置组。"""
    group = db.query(Group).filter(Group.code == group_code).first() if group_code else None
    user = User(username=username, display_name=username, email=f"{username}@example.com", dept=group_code or "业务部", role=role, enabled=True, group_id=group.id if group else None)
    user.set_password("123456")
    db.add(user)
    db.flush()
    return user


def test_full_meeting_lifecycle_closes_pre_during_post_flow():
    """完整验证会前准备、会中展示、会后追踪、通知和我的会议闭环。"""
    db = make_session()
    Group.seed_defaults(db)
    admin = make_user(db, "admin", role="admin", group_code="crm")
    topic_owner = make_user(db, "topic_owner", group_code="idp")
    attendee = make_user(db, "attendee", group_code="tpe")
    action_owner = make_user(db, "action_owner", group_code="tpm")
    db.commit()

    meeting_service = MeetingService(db)
    meeting = meeting_service.create_meeting(
        MeetingCreate(
            title="端到端回归会议",
            planned_start_at=datetime(2026, 6, 8, 9, 0),
            planned_end_at=datetime(2026, 6, 8, 10, 0),
            material_deadline_at=datetime(2026, 6, 7, 18, 0),
            review_deadline_at=datetime(2026, 6, 7, 20, 0),
            agenda_lock_deadline_at=datetime(2026, 6, 8, 8, 30),
            meeting_method="Teams",
            room="采购会议室",
            status="preparing",
            host_user_id=admin.id,
            participant_user_ids=[attendee.id],
        ),
        admin,
    )
    assert meeting.meeting_no.startswith("CM")
    assert db.query(MeetingParticipant).filter_by(meeting_id=meeting.id, user_id=attendee.id).count() == 1

    topic_service = TopicService(db)
    draft = topic_service.create_draft(
        TopicCreate(
            title="供应商准入评审",
            category="提案",
            procurement_scope="IDP",
            owner="采购负责人",
            background="供应商能力变化，需要会前 Review。",
            purpose="确认是否进入采购池。",
            duration_minutes=20,
            requested_meeting_id=meeting.id,
        ),
        topic_owner,
    )
    submitted = topic_service.submit(draft.id, TopicSubmit(requested_meeting_id=meeting.id), topic_owner)
    assert submitted.workflow_status == "submitted"
    approved = topic_service.approve(submitted.id, TopicReview(meeting_id=meeting.id, review_comment="通过"), admin)
    assert approved.workflow_status == "approved"
    assert approved.meeting_id == meeting.id
    owner_limited_detail = meeting_service.get_detail(meeting.meeting_no, topic_owner)
    assert owner_limited_detail["permissions"]["can_view"] is False
    assert owner_limited_detail["permissions"]["can_view_own_topics"] is True
    assert [topic.id for topic in owner_limited_detail["topics"]] == [approved.id]
    with pytest.raises(Exception) as exc:
        meeting_service.get_detail(meeting.meeting_no, attendee)
    assert exc.value.status_code == 403

    locked = meeting_service.apply_status_action(meeting.meeting_no, "lock_agenda", admin)
    assert locked.status == "agenda_locked"

    live_service = MeetingLiveService(db)
    with pytest.raises(Exception) as exc:
        topic_service.approve(submitted.id, TopicReview(meeting_id=meeting.id, review_comment="锁定后不允许加入"), admin)
    assert exc.value.status_code == 400
    started = meeting_service.apply_status_action(meeting.meeting_no, "start_meeting", admin)
    assert started.status == "in_progress"
    live_service.update_state(meeting.meeting_no, MeetingLiveStateUpdate(action="set_topic", topic_id=approved.id), admin)
    live_service.update_state(meeting.meeting_no, MeetingLiveStateUpdate(action="start_topic", topic_id=approved.id, remaining_seconds=approved.duration_minutes * 60), admin)
    live_service.update_state(meeting.meeting_no, MeetingLiveStateUpdate(action="finish_topic", topic_id=approved.id, remaining_seconds=0), admin)

    followup = FollowupService(db)
    decision = followup.create_decision(meeting.meeting_no, TopicDecisionCreate(topic_id=approved.id, decision_type="general", content="同意进入采购池", result="approved"), admin)
    assert decision.topic_id == approved.id
    action_item = followup.create_action_item(
        meeting.meeting_no,
        MeetingActionItemCreate(topic_id=approved.id, title="补充供应商资质材料", owner="action_owner", owner_user_id=action_owner.id, due_at=datetime(2026, 6, 15), status="todo"),
        admin,
    )
    assert action_item.owner_user_id == action_owner.id
    with pytest.raises(Exception) as exc:
        followup.list_action_items(meeting.meeting_no, action_owner)
    assert exc.value.status_code == 403
    with pytest.raises(Exception) as exc:
        followup.update_my_action_item_status(meeting.meeting_no, action_item.id, MeetingActionItemStatusUpdate(status="doing"), action_owner)
    assert exc.value.status_code == 403

    MinutesService(db).upsert_minutes(meeting.meeting_no, MeetingMinutesUpsert(summary="完成评审", decisions="同意进入采购池", action_items="补充材料"), admin)
    meeting_service.apply_status_action(meeting.meeting_no, "end_meeting", admin)
    db.refresh(meeting)
    assert meeting.status == "completed"
    assert meeting.actual_end_at is not None

    attendee_detail = MeetingService(db).get_detail(meeting.meeting_no, attendee)
    assert attendee_detail["permissions"]["participant_after_finish"] is True
    assert attendee_detail["permissions"]["can_view"] is True
    assert attendee_detail["topics"][0].id == approved.id
    assert followup.list_action_items(meeting.meeting_no, attendee)[0].id == action_item.id
    with pytest.raises(Exception) as exc:
        followup.list_action_items(meeting.meeting_no, action_owner)
    assert exc.value.status_code == 403
    updated_action = followup.update_my_action_item_status(meeting.meeting_no, action_item.id, MeetingActionItemStatusUpdate(status="doing"), action_owner)
    assert updated_action.status == "doing"

    notifications = NotificationService(db).list_for_user(action_owner, limit=20)
    assert any(item.target_type == "action_item" for item in notifications)
    assert any(item.email_deliveries for item in notifications)

    my_rows = MeetingService(db).list_my_meetings(action_owner)
    assert any(row["meeting"].meeting_no == meeting.meeting_no and row["pending_action_item_count"] == 1 for row in my_rows)
