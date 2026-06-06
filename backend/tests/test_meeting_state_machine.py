from datetime import datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models import Group, User
from app.schemas.meeting import MeetingCreate, MeetingLiveStateUpdate, MeetingMinutesUpsert
from app.schemas.topic import TopicCreate, TopicReview, TopicSubmit
from app.services.meeting_live_service import MeetingLiveService
from app.services.meeting_service import MeetingService
from app.services.minutes_service import MinutesService
from app.services.topic_service import TopicService


def make_session():
    """创建隔离数据库，专门验证会议状态机流转。"""
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine, expire_on_commit=False)()


def make_admin(db) -> User:
    """创建具备会议管理权限的测试管理员。"""
    Group.seed_defaults(db)
    user = User(username="admin", display_name="管理员", role="admin", enabled=True)
    user.set_password("123456")
    db.add(user)
    db.commit()
    return user


def make_meeting(db, admin: User):
    """创建带一个初始 Topic 的准备中会议。"""
    return MeetingService(db).create_meeting(
        MeetingCreate(
            title="状态机会议",
            planned_start_at=datetime(2026, 6, 9, 9, 0),
            planned_end_at=datetime(2026, 6, 9, 10, 0),
            material_deadline_at=datetime(2026, 6, 8, 18, 0),
            review_deadline_at=datetime(2026, 6, 8, 20, 0),
            agenda_lock_deadline_at=datetime(2026, 6, 9, 8, 30),
            meeting_method="Teams",
            room="采购会议室",
            host_user_id=admin.id,
            topics=[{"title": "初始议题", "category": "提案", "procurement_scope": "IDP", "owner": "采购负责人", "duration_minutes": 15}],
        ),
        admin,
    )


def test_meeting_state_machine_blocks_illegal_jumps():
    """会议不能跳过锁定直接开始，也不能从完成状态回退。"""
    db = make_session()
    admin = make_admin(db)
    meeting = make_meeting(db, admin)
    service = MeetingService(db)

    with pytest.raises(Exception) as exc:
        service.apply_status_action(meeting.meeting_no, "start_meeting", admin)
    assert exc.value.status_code == 400

    service.apply_status_action(meeting.meeting_no, "lock_agenda", admin)
    service.apply_status_action(meeting.meeting_no, "start_meeting", admin)
    service.apply_status_action(meeting.meeting_no, "end_meeting", admin)

    with pytest.raises(Exception) as exc:
        service.apply_status_action(meeting.meeting_no, "unlock_agenda", admin)
    assert exc.value.status_code == 400


def test_minutes_and_live_follow_meeting_state():
    """纪要和会中计时只能在正确会议阶段操作。"""
    db = make_session()
    admin = make_admin(db)
    meeting = make_meeting(db, admin)

    with pytest.raises(Exception) as exc:
        MinutesService(db).upsert_minutes(meeting.meeting_no, MeetingMinutesUpsert(summary="提前写纪要"), admin)
    assert exc.value.status_code == 400

    live = MeetingLiveService(db)
    with pytest.raises(Exception) as exc:
        live.update_state(meeting.meeting_no, MeetingLiveStateUpdate(action="set_topic", topic_id=meeting.topics[0].id), admin)
    assert exc.value.status_code == 400


def test_live_finish_records_actual_topic_duration():
    """完成 Topic 时停止倒计时，并记录真实汇报用时和超时秒数。"""
    db = make_session()
    admin = make_admin(db)
    meeting = make_meeting(db, admin)
    service = MeetingService(db)
    service.apply_status_action(meeting.meeting_no, "lock_agenda", admin)
    service.apply_status_action(meeting.meeting_no, "start_meeting", admin)

    topic = meeting.topics[0]
    live = MeetingLiveService(db)
    live.update_state(meeting.meeting_no, MeetingLiveStateUpdate(action="set_topic", topic_id=topic.id), admin)
    live.update_state(meeting.meeting_no, MeetingLiveStateUpdate(action="start_topic", topic_id=topic.id, remaining_seconds=topic.duration_minutes * 60), admin)
    meeting.live_state.timer_paused_remaining_seconds = -30
    db.commit()
    live.update_state(meeting.meeting_no, MeetingLiveStateUpdate(action="finish_topic", topic_id=topic.id), admin)

    db.refresh(topic)
    assert topic.status == "presented"
    assert topic.actual_started_at is not None
    assert topic.actual_finished_at is not None
    assert topic.actual_duration_seconds == topic.duration_minutes * 60 + 30
    assert topic.overrun_seconds == 30
    assert meeting.live_state.running == 0


def test_live_finish_requires_started_topic():
    """没有开始当前 Topic 计时就不能直接完成汇报，避免生成异常超长耗时。"""
    db = make_session()
    admin = make_admin(db)
    meeting = make_meeting(db, admin)
    service = MeetingService(db)
    service.apply_status_action(meeting.meeting_no, "lock_agenda", admin)
    service.apply_status_action(meeting.meeting_no, "start_meeting", admin)

    topic = meeting.topics[0]
    live = MeetingLiveService(db)
    live.update_state(meeting.meeting_no, MeetingLiveStateUpdate(action="set_topic", topic_id=topic.id), admin)

    with pytest.raises(Exception) as exc:
        live.update_state(meeting.meeting_no, MeetingLiveStateUpdate(action="finish_topic", topic_id=topic.id), admin)
    assert exc.value.status_code == 400


def test_topic_can_only_enter_preparing_meeting():
    """Topic 可提交到准备中会议，但议程锁定后不能再审批进入。"""
    db = make_session()
    admin = make_admin(db)
    owner = User(username="owner", display_name="提报人", role="user", enabled=True)
    owner.set_password("123456")
    db.add(owner)
    db.commit()
    meeting = make_meeting(db, admin)
    topic_service = TopicService(db)
    topic = topic_service.create_draft(
        TopicCreate(title="待审批议题", category="提案", procurement_scope="IDP", owner="采购", requested_meeting_id=meeting.id),
        owner,
    )
    topic_service.submit(topic.id, TopicSubmit(requested_meeting_id=meeting.id), owner)
    MeetingService(db).apply_status_action(meeting.meeting_no, "lock_agenda", admin)

    with pytest.raises(Exception) as exc:
        topic_service.approve(topic.id, TopicReview(meeting_id=meeting.id, review_comment="通过"), admin)
    assert exc.value.status_code == 400
