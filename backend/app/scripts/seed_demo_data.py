from __future__ import annotations

import random
from datetime import datetime, timedelta

from app.db.session import SessionLocal
from app.domains.constants import DEFAULT_GROUPS
from app.models import (
    Attachment,
    EmailNotificationDelivery,
    Group,
    Meeting,
    MeetingActionItem,
    MeetingLiveState,
    MeetingMinutes,
    MeetingParticipant,
    Notification,
    Topic,
    TopicDecision,
    TopicMaterialReview,
    User,
    UserActivityEvent,
)
from app.models.mixins import utc_now


DEMO_PREFIX = "DEMO-"
PASSWORD = "123456"
SCOPES = ["IDP", "TPE", "TPM", "BEP"]
TOPIC_CATEGORIES = ["提案", "决策", "同步", "风险"]
MEETING_STATUSES = ["draft", "preparing", "agenda_locked", "in_progress", "completed", "cancelled"]
ROOMS = ["采购会议室", "A1-多功能会议室", "B2-项目室", "Teams 线上会议", "供应链战情室", "成本评审室"]
METHODS = ["线下", "Teams", "混合"]
DEPTS = ["采购部", "供应链管理部", "制造工程部", "质量管理部", "财务控制部", "法务合规部", "物流计划部"]
TOPIC_NOUNS = ["原材料", "设备", "物流", "包装", "备件", "IT 服务", "供应商准入", "年度框架", "质量索赔", "成本优化"]
ACTION_STATUS = ["todo", "doing", "overdue", "done"]
MODULES = [
    ("会议列表", "/meetings", "会议列表"),
    ("我的会议", "/my/meetings", "我的会议"),
    ("议程编排", "/agenda", "议程编排"),
    ("草稿箱", "/topics/drafts", "草稿箱"),
    ("会中模式", "/meetings/DEMO/live", "会中模式"),
    ("通知中心", "/notifications", "通知中心"),
    ("权限管理", "/admin/users", "权限管理"),
]


def seed_demo_data() -> None:
    """生成 200 场演示会议及关联业务数据。

    脚本可重复执行：每次先删除 DEMO 前缀数据，再重新生成稳定但足够丰富的数据集。
    """
    random.seed(20260607)
    with SessionLocal() as db:
        Group.seed_defaults(db)
        admin = User.create_default_admin(db)
        cleanup_demo_data(db)
        groups = ensure_groups(db)
        users = ensure_demo_users(db, groups)
        meetings = create_meetings(db, admin, users)
        create_activity_events(db, users)
        db.commit()
    print(f"Demo data seeded: {len(meetings)} meetings, {len(users)} users.")


def cleanup_demo_data(db) -> None:
    """清理上一轮 DEMO 数据，避免重复执行后列表膨胀。"""
    demo_meeting_ids = [row[0] for row in db.query(Meeting.id).filter(Meeting.meeting_no.like(f"{DEMO_PREFIX}%")).all()]
    demo_topic_ids = [row[0] for row in db.query(Topic.id).filter(Topic.title.like(f"{DEMO_PREFIX}%")).all()]
    demo_user_ids = [row[0] for row in db.query(User.id).filter(User.username.like("demo_user_%")).all()]
    if demo_topic_ids:
        db.query(Attachment).filter(Attachment.topic_id.in_(demo_topic_ids)).delete(synchronize_session=False)
        db.query(TopicMaterialReview).filter(TopicMaterialReview.topic_id.in_(demo_topic_ids)).delete(synchronize_session=False)
    if demo_meeting_ids:
        db.query(EmailNotificationDelivery).filter(EmailNotificationDelivery.notification_id.in_(db.query(Notification.id).filter(Notification.target_type == "meeting", Notification.target_id.in_(demo_meeting_ids)))).delete(synchronize_session=False)
        db.query(Notification).filter(Notification.target_type == "meeting", Notification.target_id.in_(demo_meeting_ids)).delete(synchronize_session=False)
        db.query(TopicDecision).filter(TopicDecision.meeting_id.in_(demo_meeting_ids)).delete(synchronize_session=False)
        db.query(MeetingActionItem).filter(MeetingActionItem.meeting_id.in_(demo_meeting_ids)).delete(synchronize_session=False)
        db.query(MeetingMinutes).filter(MeetingMinutes.meeting_id.in_(demo_meeting_ids)).delete(synchronize_session=False)
        db.query(MeetingLiveState).filter(MeetingLiveState.meeting_id.in_(demo_meeting_ids)).delete(synchronize_session=False)
        db.query(MeetingParticipant).filter(MeetingParticipant.meeting_id.in_(demo_meeting_ids)).delete(synchronize_session=False)
        db.query(Topic).filter(Topic.meeting_id.in_(demo_meeting_ids)).delete(synchronize_session=False)
        db.query(Meeting).filter(Meeting.id.in_(demo_meeting_ids)).delete(synchronize_session=False)
    if demo_user_ids:
        db.query(UserActivityEvent).filter(UserActivityEvent.user_id.in_(demo_user_ids)).delete(synchronize_session=False)
        db.query(EmailNotificationDelivery).filter(EmailNotificationDelivery.user_id.in_(demo_user_ids)).delete(synchronize_session=False)
        db.query(Notification).filter(Notification.user_id.in_(demo_user_ids)).delete(synchronize_session=False)
        db.query(User).filter(User.id.in_(demo_user_ids)).delete(synchronize_session=False)
    db.commit()


def ensure_groups(db) -> dict[str, Group]:
    """确保内置用户组存在，并返回按 code 索引的字典。"""
    groups = {group.code.upper(): group for group in db.query(Group).all()}
    for code, name, is_admin in DEFAULT_GROUPS:
        groups.setdefault(code.upper(), db.query(Group).filter(Group.code == code).first())
    return groups


def ensure_demo_users(db, groups: dict[str, Group]) -> list[User]:
    """创建演示用户，覆盖管理员、组长和普通参会人。"""
    users: list[User] = []
    group_values = [groups.get(code) for code in SCOPES if groups.get(code)]
    for index in range(1, 61):
        role = "group_leader" if index % 15 == 0 else "user"
        group = group_values[index % len(group_values)] if group_values else None
        dept = DEPTS[index % len(DEPTS)]
        user = User(
            username=f"demo_user_{index:03d}",
            display_name=f"演示用户{index:03d}",
            email=f"demo_user_{index:03d}@example.com",
            dept=dept,
            role=role,
            enabled=index % 19 != 0,
            group_id=group.id if group else None,
        )
        user.set_password(PASSWORD)
        db.add(user)
        users.append(user)
    db.flush()
    return users


def create_meetings(db, admin: User, users: list[User]) -> list[Meeting]:
    """创建会议、参会人、Topic、附件、纪要、决议、行动项和通知。"""
    meetings: list[Meeting] = []
    base_time = datetime(2026, 6, 8, 9, 0)
    for index in range(1, 201):
        start = base_time + timedelta(days=index - 90, hours=(index % 5) * 2)
        duration = 45 + (index % 4) * 15
        status = MEETING_STATUSES[index % len(MEETING_STATUSES)]
        actual_start = start if status in {"in_progress", "completed"} else None
        actual_end = start + timedelta(minutes=duration + (index % 3) * 5) if status == "completed" else None
        host = users[index % len(users)]
        organizer = users[(index + 7) % len(users)]
        recorder = users[(index + 13) % len(users)]
        meeting = Meeting(
            meeting_no=f"{DEMO_PREFIX}{2026}{index:04d}",
            title=f"{DEMO_PREFIX}{SCOPES[index % 4]} {TOPIC_NOUNS[index % len(TOPIC_NOUNS)]} BEO Meeting",
            planned_start_at=start,
            planned_end_at=start + timedelta(minutes=duration),
            actual_start_at=actual_start,
            actual_end_at=actual_end,
            timezone="Asia/Shanghai",
            meeting_method=METHODS[index % len(METHODS)],
            room=ROOMS[index % len(ROOMS)],
            material_deadline_at=start - timedelta(days=2),
            review_deadline_at=start - timedelta(hours=8),
            agenda_lock_deadline_at=start - timedelta(hours=4),
            agenda_locked_at=start - timedelta(hours=3) if status in {"agenda_locked", "in_progress", "completed"} else None,
            host_dept=DEPTS[index % len(DEPTS)],
            status=status,
            created_by=admin.id,
            host_user_id=host.id,
            organizer_user_id=organizer.id,
            recorder_user_id=recorder.id,
        )
        db.add(meeting)
        db.flush()
        meetings.append(meeting)
        add_participants(db, meeting, users, index)
        topics = add_topics(db, meeting, users, index, status)
        if status in {"in_progress", "completed"}:
            db.add(MeetingLiveState(meeting_id=meeting.id, current_topic_id=topics[0].id if topics else None, running=1 if status == "in_progress" else 0, timer_started_at=start if status == "in_progress" else None, updated_by=host.id))
        if status == "completed":
            add_minutes_followup(db, meeting, topics, users, recorder)
        add_notifications(db, meeting, users, index, status)
    return meetings


def add_participants(db, meeting: Meeting, users: list[User], seed: int) -> None:
    """为会议分配 5-10 名参会人。"""
    count = 5 + seed % 6
    selected = [users[(seed + offset * 3) % len(users)] for offset in range(count)]
    for user in {item.id: item for item in selected}.values():
        db.add(MeetingParticipant(meeting_id=meeting.id, user_id=user.id, role="attendee"))


def add_topics(db, meeting: Meeting, users: list[User], seed: int, status: str) -> list[Topic]:
    """创建每场会议 2-6 个 Topic，并补材料 Review 和附件记录。"""
    topics: list[Topic] = []
    topic_count = 2 + seed % 5
    for order in range(1, topic_count + 1):
        scope = SCOPES[(seed + order) % len(SCOPES)]
        creator = users[(seed + order * 5) % len(users)]
        topic = Topic(
            meeting_id=meeting.id if status != "draft" else None,
            requested_meeting_id=meeting.id,
            created_by=creator.id,
            title=f"{DEMO_PREFIX}{TOPIC_NOUNS[(seed + order) % len(TOPIC_NOUNS)]}专题{order}",
            category=TOPIC_CATEGORIES[(seed + order) % len(TOPIC_CATEGORIES)],
            procurement_scope=scope,
            owner=f"{scope} 负责人",
            background=f"供应商报价、交付周期和风险信息需要在本次会议中同步，批次 {seed}-{order}。",
            purpose=f"明确采购策略、审批结论和会后责任人，确保 {scope} 方向按计划推进。",
            duration_minutes=10 + (order % 4) * 5,
            actual_started_at=meeting.actual_start_at + timedelta(minutes=(order - 1) * 12) if meeting.actual_start_at else None,
            actual_finished_at=meeting.actual_start_at + timedelta(minutes=order * 12) if meeting.actual_start_at and status == "completed" else None,
            actual_duration_seconds=(12 + order) * 60 if status == "completed" else None,
            overrun_seconds=max(order - 2, 0) * 60 if status == "completed" else 0,
            present_order=order,
            status="presented" if status == "completed" else "pending",
            workflow_status="approved" if status != "draft" else "draft",
            submitted_at=meeting.created_at + timedelta(hours=order),
            reviewed_by=meeting.host_user_id,
            reviewed_at=meeting.created_at + timedelta(hours=order + 1),
            review_comment="演示数据：材料基本完整，可进入议程。" if status != "draft" else None,
        )
        db.add(topic)
        db.flush()
        topics.append(topic)
        db.add(
            Attachment(
                topic_id=topic.id,
                original_filename=f"{topic.procurement_scope}_材料_{seed}_{order}.pptx",
                stored_filename=f"demo_{meeting.meeting_no}_{topic.id}.pptx",
                file_type="pptx",
                file_size=1024 * (80 + seed + order),
                uploaded_by=creator.id,
            )
        )
        db.add(
            TopicMaterialReview(
                topic_id=topic.id,
                source="AI",
                result="passed" if (seed + order) % 4 else "warning",
                score=65 + ((seed + order) % 35),
                summary="演示数据：已检查背景、目的、附件和风险点。",
                issues="风险点需在会议中确认。" if (seed + order) % 4 == 0 else "",
                suggestions="建议明确预算口径和备选供应商。",
                reviewed_by=meeting.host_user_id,
                knowhow_snapshot=[{"scope": scope, "content": "关注价格波动、交期和替代方案。"}],
            )
        )
    return topics


def add_minutes_followup(db, meeting: Meeting, topics: list[Topic], users: list[User], recorder: User) -> None:
    """为已完成会议补充纪要、决议和行动项。"""
    db.add(
        MeetingMinutes(
            meeting_id=meeting.id,
            summary="本场会议已完成议题汇报，重点确认成本、交付、风险和下一步责任人。",
            decisions="同意按会议结论推进，并要求相关负责人按截止时间反馈。",
            action_items="会后行动项已结构化拆分到系统中跟踪。",
            created_by=recorder.id,
        )
    )
    for topic in topics[:3]:
        db.add(
            TopicDecision(
                meeting_id=meeting.id,
                topic_id=topic.id,
                decision_type="general",
                content=f"{topic.title}：按当前方案推进，保留备选供应商方案。",
                result="recorded",
                created_by=recorder.id,
            )
        )
    for offset, topic in enumerate(topics[:4], start=1):
        owner = users[(meeting.id + offset * 4) % len(users)]
        status = ACTION_STATUS[(meeting.id + offset) % len(ACTION_STATUS)]
        due_at = (meeting.actual_end_at or meeting.planned_end_at or utc_now()) + timedelta(days=offset * 2)
        db.add(
            MeetingActionItem(
                meeting_id=meeting.id,
                topic_id=topic.id,
                title=f"{topic.title} 会后推进事项",
                description="补充报价依据、风险处置方案和最终执行时间表。",
                owner=owner.display_name,
                owner_user_id=owner.id,
                due_at=due_at,
                status=status,
                closed_at=due_at - timedelta(hours=2) if status == "done" else None,
                created_by=recorder.id,
            )
        )


def add_notifications(db, meeting: Meeting, users: list[User], seed: int, status: str) -> None:
    """生成会议提醒和行动项提醒通知。"""
    recipients = [users[(seed + offset) % len(users)] for offset in range(3)]
    for user in recipients:
        notification = Notification(
            user_id=user.id,
            title=f"{meeting.title} 状态更新",
            content=f"会议 {meeting.meeting_no} 当前状态为 {status}，请关注相关 Topic 与行动项。",
            category="meeting",
            target_type="meeting",
            target_id=meeting.id,
            target_label=meeting.meeting_no,
            link=f"/meetings/{meeting.meeting_no}",
            read_at=utc_now() if seed % 3 else None,
        )
        db.add(notification)
        db.flush()
        db.add(
            EmailNotificationDelivery(
                notification_id=notification.id,
                user_id=user.id,
                recipient=user.email,
                subject=notification.title,
                body=notification.content,
                status="skipped",
                error_message="演示数据不发送真实邮件。",
            )
        )


def create_activity_events(db, users: list[User]) -> None:
    """生成近 30 天功能点击事件，用于活跃统计趋势图和模块热度。"""
    now = utc_now()
    for day_offset in range(30):
        day = now - timedelta(days=day_offset)
        daily_clicks = 20 + (day_offset % 8) * 6
        for index in range(daily_clicks):
            user = users[(day_offset * 7 + index) % len(users)]
            module, route, feature = MODULES[(index + day_offset) % len(MODULES)]
            db.add(
                UserActivityEvent(
                    user_id=user.id,
                    username_snapshot=user.username,
                    display_name_snapshot=user.display_name,
                    role_snapshot=user.role,
                    event_type="feature_click",
                    feature_key=f"demo:{module}:{index % 5}",
                    feature_name=feature,
                    module=module,
                    route_path=route,
                    target_type="demo",
                    target_id=str(index),
                    ip_address="127.0.0.1",
                    user_agent="demo-seed",
                    metadata_json={"source": "demo"},
                    created_at=day.replace(hour=8 + index % 10, minute=index % 60, second=0, microsecond=0),
                )
            )


if __name__ == "__main__":
    seed_demo_data()
