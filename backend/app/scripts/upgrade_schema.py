from sqlalchemy import inspect, text

from app.db.base import Base
from app.db.session import engine
from app.models import *  # noqa: F401,F403


def upgrade_schema() -> None:
    """幂等升级数据库结构。

    当前项目还未正式引入 Alembic 版本目录，因此这里先用轻量脚本补齐新增字段和新表。
    该脚本可以在本机 PG 上重复执行，不会清空已有业务数据。
    """
    Base.metadata.create_all(bind=engine)
    inspector = inspect(engine)
    meeting_columns = {column["name"] for column in inspector.get_columns("meetings")}
    statements = []
    column_sql = {
        "planned_start_at": "ALTER TABLE meetings ADD COLUMN planned_start_at TIMESTAMP NULL",
        "planned_end_at": "ALTER TABLE meetings ADD COLUMN planned_end_at TIMESTAMP NULL",
        "actual_start_at": "ALTER TABLE meetings ADD COLUMN actual_start_at TIMESTAMP NULL",
        "actual_end_at": "ALTER TABLE meetings ADD COLUMN actual_end_at TIMESTAMP NULL",
        "timezone": "ALTER TABLE meetings ADD COLUMN timezone VARCHAR(64) NOT NULL DEFAULT 'Asia/Shanghai'",
        "meeting_method": "ALTER TABLE meetings ADD COLUMN meeting_method VARCHAR(50) NULL",
        "room": "ALTER TABLE meetings ADD COLUMN room VARCHAR(200) NULL",
        "material_deadline_at": "ALTER TABLE meetings ADD COLUMN material_deadline_at TIMESTAMP NULL",
        "review_deadline_at": "ALTER TABLE meetings ADD COLUMN review_deadline_at TIMESTAMP NULL",
        "agenda_lock_deadline_at": "ALTER TABLE meetings ADD COLUMN agenda_lock_deadline_at TIMESTAMP NULL",
        "agenda_locked_at": "ALTER TABLE meetings ADD COLUMN agenda_locked_at TIMESTAMP NULL",
        "host_dept": "ALTER TABLE meetings ADD COLUMN host_dept VARCHAR(100) NULL",
        "organizer_user_id": "ALTER TABLE meetings ADD COLUMN organizer_user_id INTEGER NULL",
        "recorder_user_id": "ALTER TABLE meetings ADD COLUMN recorder_user_id INTEGER NULL",
    }
    for column_name, ddl in column_sql.items():
        if column_name not in meeting_columns:
            statements.append(ddl)
    with engine.begin() as connection:
        for statement in statements:
            connection.execute(text(statement))
        # 旧字段收口：先从历史字段回填到结构化字段，再删除冗余列。
        meeting_columns = {column["name"] for column in inspect(connection).get_columns("meetings")}
        if "meeting_date" in meeting_columns and "planned_start_at" in meeting_columns:
            connection.execute(text("UPDATE meetings SET planned_start_at = meeting_date::timestamp WHERE planned_start_at IS NULL AND meeting_date IS NOT NULL"))
        if "agenda_lock_at" in meeting_columns and "agenda_lock_deadline_at" in meeting_columns:
            connection.execute(text("UPDATE meetings SET agenda_lock_deadline_at = agenda_lock_at WHERE agenda_lock_deadline_at IS NULL AND agenda_lock_at IS NOT NULL"))
            connection.execute(text("UPDATE meetings SET agenda_locked_at = agenda_lock_at WHERE agenda_locked_at IS NULL AND agenda_lock_at IS NOT NULL AND status IN ('agenda_locked', 'in_progress', 'completed')"))
        if "host" in meeting_columns and "host_dept" in meeting_columns:
            connection.execute(text("UPDATE meetings SET host_dept = host WHERE (host_dept IS NULL OR host_dept = '') AND host IS NOT NULL"))
        if "location" in meeting_columns:
            # 历史 location 只用于兜底回填 room；新系统地点展示由 room + meeting_method 派生。
            connection.execute(text("UPDATE meetings SET room = location WHERE (room IS NULL OR room = '') AND location IS NOT NULL"))
        drop_columns = ["meeting_date", "location", "host", "agenda_lock_at", "online_url"]
        for column_name in drop_columns:
            refreshed_columns = {column["name"] for column in inspect(connection).get_columns("meetings")}
            if column_name in refreshed_columns:
                connection.execute(text(f"ALTER TABLE meetings DROP COLUMN {column_name}"))
        _migrate_system_times_to_china_timezone(connection)
    user_columns = {column["name"] for column in inspector.get_columns("users")}
    user_statements = []
    user_column_sql = {
        "email": "ALTER TABLE users ADD COLUMN email VARCHAR(200) NULL",
        "dept": "ALTER TABLE users ADD COLUMN dept VARCHAR(100) NULL",
    }
    for column_name, ddl in user_column_sql.items():
        if column_name not in user_columns:
            user_statements.append(ddl)
    with engine.begin() as connection:
        for statement in user_statements:
            connection.execute(text(statement))
        # 真实用户量约 2w，用户选择器按姓名、账号、邮箱模糊搜索；pg_trgm 能明显改善 ILIKE '%关键字%' 查询。
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_users_display_name_trgm ON users USING gin (display_name gin_trgm_ops)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_users_username_trgm ON users USING gin (username gin_trgm_ops)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_users_email_trgm ON users USING gin (email gin_trgm_ops)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_users_dept_trgm ON users USING gin (dept gin_trgm_ops)"))
        # 高频列表和闭环查询索引：会议时间线、拆字段筛选、审批池、我的行动项、通知中心和审计日志。
        connection.execute(text("DROP INDEX IF EXISTS ix_meetings_status_date"))
        connection.execute(text("DROP INDEX IF EXISTS ix_meetings_location"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_meetings_status_planned_start ON meetings (status, planned_start_at DESC)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_meetings_planned_start ON meetings (planned_start_at)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_meetings_actual_end ON meetings (actual_end_at)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_meetings_created_at ON meetings (created_at DESC)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_meetings_room_trgm ON meetings USING gin (room gin_trgm_ops)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_meetings_host_dept_trgm ON meetings USING gin (host_dept gin_trgm_ops)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_meetings_title_trgm ON meetings USING gin (title gin_trgm_ops)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_topics_title_trgm ON topics USING gin (title gin_trgm_ops)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_topics_owner_trgm ON topics USING gin (owner gin_trgm_ops)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_topics_submitted_at ON topics (submitted_at)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_topics_workflow_requested ON topics (workflow_status, requested_meeting_id)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_topics_meeting_order ON topics (meeting_id, present_order)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_topics_created_workflow ON topics (created_by, workflow_status)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_action_items_owner_status_due ON meeting_action_items (owner_user_id, status, due_at)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_notifications_title_trgm ON notifications USING gin (title gin_trgm_ops)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_notifications_content_trgm ON notifications USING gin (content gin_trgm_ops)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_notifications_target_label_trgm ON notifications USING gin (target_label gin_trgm_ops)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_notifications_user_read_created ON notifications (user_id, read_at, created_at DESC)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_audit_logs_target_label_trgm ON audit_logs USING gin (target_label gin_trgm_ops)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_audit_logs_request_path_trgm ON audit_logs USING gin (request_path gin_trgm_ops)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_audit_logs_ip_address ON audit_logs (ip_address)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_audit_logs_created_user ON audit_logs (created_at DESC, user_id)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_activity_events_created_user ON user_activity_events (created_at DESC, user_id)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_activity_events_user_type_created ON user_activity_events (user_id, event_type, created_at DESC)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_activity_events_module_created ON user_activity_events (module, created_at DESC)"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_activity_events_feature_key ON user_activity_events (feature_key)"))
    topic_columns = {column["name"] for column in inspector.get_columns("topics")}
    topic_statements = []
    topic_column_sql = {
        "actual_started_at": "ALTER TABLE topics ADD COLUMN actual_started_at TIMESTAMP NULL",
        "actual_finished_at": "ALTER TABLE topics ADD COLUMN actual_finished_at TIMESTAMP NULL",
        "actual_duration_seconds": "ALTER TABLE topics ADD COLUMN actual_duration_seconds INTEGER NULL",
        "overrun_seconds": "ALTER TABLE topics ADD COLUMN overrun_seconds INTEGER NOT NULL DEFAULT 0",
    }
    for column_name, ddl in topic_column_sql.items():
        if column_name not in topic_columns:
            topic_statements.append(ddl)
    with engine.begin() as connection:
        for statement in topic_statements:
            connection.execute(text(statement))
        # Topic 状态统一使用 presented；done/closed 是旧数据或行动项语义，接口层仍兼容但库内收口。
        connection.execute(text("UPDATE topics SET status = 'presented' WHERE status IN ('done', 'closed')"))
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_topics_actual_finished ON topics (actual_finished_at)"))
    # 参会人关系表由 create_all 创建；这里额外补一个唯一索引，兼容已有库先建表后补约束的场景。
    inspector = inspect(engine)
    if "meeting_participants" in inspector.get_table_names():
        participant_indexes = {index["name"] for index in inspector.get_indexes("meeting_participants")}
        if "ix_meeting_participants_meeting_user" not in participant_indexes:
            with engine.begin() as connection:
                connection.execute(
                    text(
                        "CREATE UNIQUE INDEX IF NOT EXISTS ix_meeting_participants_meeting_user "
                        "ON meeting_participants (meeting_id, user_id)"
                    )
                )
    print("BEO Meeting schema upgraded.")


def _migrate_system_times_to_china_timezone(connection) -> None:
    """把旧 UTC naive 系统时间迁移为中国时区 naive 时间。

    计划会议时间、材料截止、Review 截止、议程锁定截止、行动项截止等由用户填写的业务时间不平移；
    这里只迁移系统生成或系统动作产生的时间，且通过 app_configs 标记保证幂等。
    """
    migrated = connection.execute(
        text("SELECT 1 FROM app_configs WHERE key = 'system_time_timezone_migrated_to_asia_shanghai'")
    ).first()
    if migrated:
        return
    interval = "INTERVAL '8 hours'"
    table_columns = {
        "meetings": ["created_at", "updated_at", "actual_start_at", "actual_end_at", "agenda_locked_at"],
        "meeting_participants": ["created_at"],
        "meeting_minutes": ["created_at", "updated_at"],
        "meeting_live_states": ["timer_started_at", "updated_at"],
        "topic_decisions": ["created_at"],
        "meeting_action_items": ["created_at", "updated_at", "closed_at"],
        "topics": ["created_at", "updated_at", "submitted_at", "reviewed_at", "actual_started_at", "actual_finished_at"],
        "topic_shares": ["created_at"],
        "topic_material_reviews": ["created_at"],
        "attachments": ["uploaded_at"],
        "notifications": ["created_at", "read_at"],
        "email_notification_deliveries": ["created_at", "updated_at", "sent_at"],
        "audit_logs": ["created_at"],
        "user_activity_events": ["created_at"],
        "users": ["created_at"],
        "groups": ["created_at"],
        "app_configs": ["updated_at"],
        "ai_prompts": ["created_at", "updated_at"],
        "ai_knowhow": ["created_at", "updated_at"],
    }
    inspector = inspect(connection)
    existing_tables = set(inspector.get_table_names())
    for table_name, column_names in table_columns.items():
        if table_name not in existing_tables:
            continue
        existing_columns = {column["name"] for column in inspector.get_columns(table_name)}
        assignments = [
            f"{column_name} = CASE WHEN {column_name} IS NULL THEN NULL ELSE {column_name} + {interval} END"
            for column_name in column_names
            if column_name in existing_columns
        ]
        if assignments:
            connection.execute(text(f"UPDATE {table_name} SET {', '.join(assignments)}"))
    connection.execute(
        text(
            """
            INSERT INTO app_configs (key, value, updated_at)
            VALUES ('system_time_timezone_migrated_to_asia_shanghai', '{"timezone":"Asia/Shanghai"}', NOW() AT TIME ZONE 'Asia/Shanghai')
            ON CONFLICT (key) DO NOTHING
            """
        )
    )


if __name__ == "__main__":
    upgrade_schema()
