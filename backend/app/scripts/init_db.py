from datetime import datetime

from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.core.config import get_settings
from app.domains.constants import DEFAULT_PROCUREMENT_SCOPE, TOPIC_CATEGORY_OPTIONS
from app.models import Group, Meeting, Topic, User
from app.services.config_service import ConfigService


def init_database() -> None:
    """创建 PG 表并写入默认数据。

    当前阶段直接 create_all；功能稳定后再接入 Alembic 迁移版本。
    """
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        Group.seed_defaults(db)
        admin = User.create_default_admin(db)
        ConfigService(db).ensure_defaults(admin)
        seed_demo_meeting(db, admin)
    print("BEO Meeting database initialized.")
    print(f"Login: admin / {get_settings().default_admin_password}")


def seed_demo_meeting(db, admin: User) -> None:
    """写入一场演示会议，便于前端首屏验证。"""
    if db.query(Meeting).filter(Meeting.title == "本周三 BEO Meeting").first():
        return
    meeting = Meeting(
        meeting_no=Meeting.next_meeting_no(db),
        title="本周三 BEO Meeting",
        planned_start_at=datetime(2026, 5, 27, 15, 0),
        planned_end_at=datetime(2026, 5, 27, 16, 0),
        timezone="Asia/Shanghai",
        meeting_method="Teams",
        room="采购会议室",
        host_dept="采购部",
        agenda_lock_deadline_at=datetime(2026, 5, 27, 14, 30),
        status="preparing",
        created_by=admin.id,
        host_user_id=admin.id,
    )
    db.add(meeting)
    db.flush()
    for order, title in enumerate(["物业采购", "设备采购", "原材料采购"], start=1):
        db.add(
            Topic(
                meeting_id=meeting.id,
                title=title,
                category=TOPIC_CATEGORY_OPTIONS[0],
                procurement_scope=DEFAULT_PROCUREMENT_SCOPE,
                owner="采购负责人",
                present_order=order,
                status="pending",
                created_by=admin.id,
                workflow_status="approved",
            )
        )
    db.commit()


if __name__ == "__main__":
    init_database()
