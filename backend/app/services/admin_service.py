from datetime import datetime, time, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.errors import bad_request, forbidden, not_found
from app.core.time_utils import app_now
from app.models import Attachment, AuditLog, Group, Meeting, MeetingActionItem, MeetingMinutes, Topic, TopicMaterialReview, TopicShare, User, UserActivityEvent
from app.schemas.admin import GroupCreate, GroupUpdate, PasswordReset, UserCreate, UserUpdate
from app.services.permissions import can_manage_meetings, can_manage_user, can_manage_users, is_admin


VALID_ROLES = {"admin", "group_leader", "user"}
DEFAULT_GROUP_CODES = {"crm", "tpe", "tpm", "bep", "idp"}
class AdminService:
    """用户与用户组管理服务。

    这里只保留管理规则，审计记录由路由层在动作完成后统一写入。
    """

    def __init__(self, db: Session):
        self.db = db

    def list_users(
        self,
        operator: User,
        keyword: str = "",
        page: int = 1,
        page_size: int = 10,
        username: str = "",
        display_name: str = "",
        email: str = "",
        dept: str = "",
        role: str = "",
        group_id: int | None = None,
        enabled: bool | None = None,
    ) -> dict:
        if not can_manage_users(operator):
            raise forbidden()
        query = self.db.query(User).outerjoin(Group)
        if not is_admin(operator):
            # 组长沿用旧系统规则：只能看到本组非管理员成员。
            query = query.filter(User.group_id == operator.group_id, User.role != "admin")
        if keyword:
            pattern = f"%{keyword}%"
            query = query.filter(
                (User.username.ilike(pattern))
                | (User.display_name.ilike(pattern))
                | (User.email.ilike(pattern))
                | (User.dept.ilike(pattern))
                | (Group.name.ilike(pattern))
            )
        # 权限管理页面向 2w 用户量，专项查询时拆分账号、姓名、邮箱、部门等字段，便于走索引和减少误命中。
        if username:
            query = query.filter(User.username.ilike(f"%{username}%"))
        if display_name:
            query = query.filter(User.display_name.ilike(f"%{display_name}%"))
        if email:
            query = query.filter(User.email.ilike(f"%{email}%"))
        if dept:
            query = query.filter(User.dept.ilike(f"%{dept}%"))
        if role:
            query = query.filter(User.role == role)
        if group_id:
            query = query.filter(User.group_id == group_id)
        if enabled is not None:
            query = query.filter(User.enabled == enabled)
        total = query.count()
        safe_page = max(int(page or 1), 1)
        safe_page_size = min(max(int(page_size or 10), 1), 100)
        # 真实用户量较大，管理页按页读取，避免一次性渲染 2w 行内联表单。
        items = query.order_by(User.role.asc(), User.username.asc()).offset((safe_page - 1) * safe_page_size).limit(safe_page_size).all()
        return {"items": items, "total": total, "page": safe_page, "page_size": safe_page_size}

    def create_user(self, payload: UserCreate, operator: User) -> User:
        if not can_manage_users(operator):
            raise forbidden()
        username = payload.username.strip()
        if self.db.query(User).filter(User.username == username).first():
            raise bad_request("用户名已存在")
        role = self._normalize_role(payload.role)
        group_id = payload.group_id
        enabled = payload.enabled
        if not is_admin(operator):
            # 组长创建用户时固定为本组普通成员，避免前端伪造角色或跨组参数。
            role = "user"
            group_id = operator.group_id
            enabled = True
        group = self._optional_group(group_id)
        self._validate_role_group(role, group)
        user = User(
            username=username,
            display_name=payload.display_name.strip() or username,
            email=payload.email.strip(),
            dept=payload.dept.strip(),
            role=role,
            enabled=enabled,
            group_id=group.id if group else None,
        )
        user.set_password(payload.password)
        self.db.add(user)
        self.db.commit()
        self.db.refresh(user)
        return user

    def update_user(self, user_id: int, payload: UserUpdate, operator: User) -> User:
        if not can_manage_users(operator):
            raise forbidden()
        user = self.db.get(User, user_id)
        if not user:
            raise not_found("用户不存在")
        if not can_manage_user(user, operator):
            raise forbidden()
        original_role = user.role
        user.display_name = payload.display_name.strip() or user.username
        user.email = payload.email.strip()
        user.dept = payload.dept.strip()
        if is_admin(operator):
            role = self._normalize_role(payload.role)
            group = self._optional_group(payload.group_id)
            self._validate_role_group(role, group)
            user.role = role
            user.enabled = payload.enabled
            user.group_id = group.id if group else None
        else:
            # 组长只能维护本组普通用户的启停和显示名，不能提权或跨组。
            user.role = "user"
            user.enabled = payload.enabled
            if payload.group_id and payload.group_id == operator.group_id:
                user.group_id = payload.group_id
        if user.id == operator.id:
            user.role = original_role
            user.enabled = True
        self.db.commit()
        self.db.refresh(user)
        return user

    def reset_password(self, user_id: int, payload: PasswordReset, operator: User) -> User:
        if not can_manage_users(operator):
            raise forbidden()
        user = self.db.get(User, user_id)
        if not user:
            raise not_found("用户不存在")
        if not can_manage_user(user, operator):
            raise forbidden()
        user.set_password(payload.password)
        self.db.commit()
        self.db.refresh(user)
        return user

    def delete_user(self, user_id: int, operator: User) -> dict:
        """删除无业务数据的用户。

        旧系统只允许管理员删除，并且一旦用户参与过会议、Topic、附件、纪要或授权关系，就必须先禁用/转移数据。
        """
        if not is_admin(operator):
            raise forbidden()
        user = self.db.get(User, user_id)
        if not user:
            raise not_found("用户不存在")
        if user.id == operator.id:
            raise bad_request("不能删除当前登录账号")
        if self._user_has_business_records(user):
            raise bad_request("该用户已有会议、Topic、附件或授权等业务数据，请先禁用账号或转移数据")
        result = {"id": user.id, "username": user.username, "role": user.role, "group_id": user.group_id}
        self.db.delete(user)
        self.db.commit()
        return result

    def list_groups(self, operator: User) -> list[Group]:
        if not can_manage_users(operator):
            raise forbidden()
        query = self.db.query(Group)
        if not is_admin(operator):
            query = query.filter(Group.id == operator.group_id)
        groups = query.order_by(Group.is_admin_group.desc(), Group.name.asc()).all()
        group_ids = [group.id for group in groups]
        counts = dict(self.db.query(User.group_id, func.count(User.id)).filter(User.group_id.in_(group_ids)).group_by(User.group_id).all()) if group_ids else {}
        for group in groups:
            # 分页用户列表无法在前端准确统计组人数，直接由数据库聚合返回。
            group.member_count = counts.get(group.id, 0)
        return groups

    def create_group(self, payload: GroupCreate, operator: User) -> Group:
        if not is_admin(operator):
            raise forbidden()
        name = payload.name.strip()
        if not name:
            raise bad_request("用户组名称不能为空")
        if self.db.query(Group).filter(Group.name == name).first():
            raise bad_request("用户组名称已存在")
        code = payload.code.strip().lower() or self._next_custom_group_code()
        if self.db.query(Group).filter(Group.code == code).first():
            raise bad_request("用户组编码已存在")
        # 旧系统新增的用户组一律是自定义普通组，管理员组只来自内置 CRM。
        group = Group(code=code, name=name, is_admin_group=False)
        self.db.add(group)
        self.db.commit()
        self.db.refresh(group)
        return group

    def update_group(self, group_id: int, payload: GroupUpdate, operator: User) -> Group:
        if not is_admin(operator):
            raise forbidden()
        group = self.db.get(Group, group_id)
        if not group:
            raise not_found("用户组不存在")
        if not self._is_custom_group(group):
            raise bad_request("默认用户组不能修改名称")
        if self.db.query(Group).filter(Group.name == payload.name.strip(), Group.id != group.id).first():
            raise bad_request("用户组名称已存在")
        group.name = payload.name.strip()
        group.is_admin_group = False
        self.db.commit()
        self.db.refresh(group)
        return group

    def delete_group(self, group_id: int, operator: User) -> dict:
        """删除自定义用户组，并把组内成员移为未分组。"""
        if not is_admin(operator):
            raise forbidden()
        group = self.db.get(Group, group_id)
        if not group:
            raise not_found("用户组不存在")
        if not self._is_custom_group(group):
            raise bad_request("默认用户组不能删除")
        member_count = self.db.query(User).filter(User.group_id == group.id).update({"group_id": None})
        result = {"id": group.id, "name": group.name, "code": group.code, "member_count": member_count}
        self.db.delete(group)
        self.db.commit()
        return result

    def dashboard(self, operator: User) -> dict:
        """管理首页聚合数据。"""
        if not can_manage_meetings(operator):
            raise forbidden()
        activity = self.activity_summary(operator)
        recent_logs = self.db.query(AuditLog).order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(8).all()
        return {
            "meeting_count": self.db.query(Meeting).count(),
            "topic_count": self.db.query(Topic).count(),
            "pending_count": self.db.query(Topic).filter(Topic.workflow_status == "submitted").count(),
            "user_count": self.db.query(User).count(),
            "operations": self._operations_snapshot(),
            "activity": activity,
            "recent_logs": recent_logs,
        }

    def _operations_snapshot(self) -> dict:
        """管理首页业务运营快照，用于发现会前、审批和会后追踪风险。"""
        now = app_now()
        upcoming_end = now + timedelta(days=7)
        return {
            "upcoming_meetings": self.db.query(Meeting).filter(Meeting.status.in_(["draft", "preparing", "agenda_locked"]), Meeting.planned_start_at >= now, Meeting.planned_start_at <= upcoming_end).count(),
            "meetings_without_time": self.db.query(Meeting).filter(Meeting.status.in_(["draft", "preparing"]), (Meeting.planned_start_at.is_(None)) | (Meeting.planned_end_at.is_(None))).count(),
            "approval_backlog": self.db.query(Topic).filter(Topic.workflow_status == "submitted").count(),
            "open_action_items": self.db.query(MeetingActionItem).filter(MeetingActionItem.status.in_(["todo", "doing", "overdue"])).count(),
            "overdue_action_items": self.db.query(MeetingActionItem).filter(MeetingActionItem.status.in_(["todo", "doing", "overdue"]), MeetingActionItem.due_at.isnot(None), MeetingActionItem.due_at < now).count(),
        }

    def activity_summary(self, operator: User) -> dict:
        """按功能点击事件生成活跃统计。"""
        if not can_manage_meetings(operator):
            raise forbidden()
        now_local = app_now()
        today_start = self._local_day_start(now_local)
        today_end = today_start + timedelta(days=1)
        month_start = datetime(now_local.year, now_local.month, 1)
        next_month_year = now_local.year + (1 if now_local.month == 12 else 0)
        next_month = 1 if now_local.month == 12 else now_local.month + 1
        month_end = datetime(next_month_year, next_month, 1)
        daily = self._daily_trends(now_local.date(), days=14)
        thirty_days_since = now_local - timedelta(days=30)
        seven_days_since = now_local - timedelta(days=7)
        return {
            "dau": self._active_user_count(today_start, today_end),
            "mau": self._active_user_count(month_start, month_end),
            "total_active_users": self._total_active_user_count(),
            "today_operations": self._operation_count(today_start, today_end),
            "month_operations": self._operation_count(month_start, month_end),
            "total_operations": self._operation_count(),
            "last_7_days_operations": self._operation_count(seven_days_since),
            "last_7_days_active_users": self._active_user_count(seven_days_since, now_local),
            "daily_trends": daily,
            "trend_totals": self._trend_totals(daily),
            "top_users": self._top_active_users(thirty_days_since),
            "top_modules": self._top_modules(thirty_days_since),
            "top_features": self._top_features(thirty_days_since),
            "top_routes": self._top_routes(thirty_days_since),
            "role_distribution": self._role_distribution(thirty_days_since),
            "hourly_distribution": self._hourly_distribution(now_local.date()),
        }

    def record_activity_event(self, operator: User, payload, request=None) -> UserActivityEvent:
        """记录一次前端功能点击事件。"""
        event = UserActivityEvent(
            user_id=operator.id,
            username_snapshot=operator.username,
            display_name_snapshot=operator.display_name,
            role_snapshot=operator.role,
            event_type=(payload.event_type or "feature_click").strip() or "feature_click",
            feature_key=payload.feature_key.strip() or None,
            feature_name=payload.feature_name.strip() or None,
            module=payload.module.strip() or self._module_from_route(payload.route_path),
            route_path=payload.route_path.strip() or None,
            target_type=payload.target_type.strip() or None,
            target_id=payload.target_id.strip() or None,
            ip_address=request.client.host if request and request.client else None,
            user_agent=(request.headers.get("user-agent")[:255] if request else None),
            metadata_json=payload.metadata or None,
        )
        self.db.add(event)
        self.db.commit()
        self.db.refresh(event)
        return event

    def _optional_group(self, group_id: int | None) -> Group | None:
        if not group_id:
            return None
        group = self.db.get(Group, group_id)
        if not group:
            raise bad_request("用户组不存在")
        return group

    def _normalize_role(self, role: str) -> str:
        normalized = (role or "user").strip()
        if normalized not in VALID_ROLES:
            raise bad_request("用户角色不合法")
        return normalized

    def _validate_role_group(self, role: str, group: Group | None) -> None:
        """校验角色与用户组组合，复刻旧系统 admin/组长限制。"""
        if role == "group_leader" and not group:
            raise bad_request("组长必须指定所属用户组")
        if role == "admin" and group and not group.is_admin_group:
            raise bad_request("管理员只能归属管理员组或不归属用户组")

    def _is_custom_group(self, group: Group) -> bool:
        return group.code.startswith("custom-") and not group.is_admin_group and group.code not in DEFAULT_GROUP_CODES

    def _next_custom_group_code(self) -> str:
        max_id = self.db.query(func.max(Group.id)).scalar() or 0
        candidate = max_id + 1
        while self.db.query(Group).filter(Group.code == f"custom-{candidate}").first():
            candidate += 1
        return f"custom-{candidate}"

    def _user_has_business_records(self, user: User) -> bool:
        checks = [
            self.db.query(Meeting.id).filter((Meeting.created_by == user.id) | (Meeting.host_user_id == user.id)).first(),
            self.db.query(Topic.id).filter((Topic.created_by == user.id) | (Topic.reviewed_by == user.id)).first(),
            self.db.query(Attachment.id).filter(Attachment.uploaded_by == user.id).first(),
            self.db.query(MeetingMinutes.id).filter(MeetingMinutes.created_by == user.id).first(),
            self.db.query(TopicMaterialReview.id).filter(TopicMaterialReview.reviewed_by == user.id).first(),
            self.db.query(TopicShare.topic_id).filter((TopicShare.user_id == user.id) | (TopicShare.granted_by == user.id)).first(),
        ]
        return any(checks)

    def _active_query(self):
        return self.db.query(UserActivityEvent).filter(UserActivityEvent.user_id.isnot(None), UserActivityEvent.event_type == "feature_click")

    def _active_user_count(self, start: datetime, end: datetime) -> int:
        return (
            self.db.query(func.count(func.distinct(UserActivityEvent.user_id)))
            .filter(
                UserActivityEvent.user_id.isnot(None),
                UserActivityEvent.event_type == "feature_click",
                UserActivityEvent.created_at >= start,
                UserActivityEvent.created_at < end,
            )
            .scalar()
            or 0
        )

    def _total_active_user_count(self) -> int:
        return (
            self.db.query(func.count(func.distinct(UserActivityEvent.user_id)))
            .filter(UserActivityEvent.user_id.isnot(None), UserActivityEvent.event_type == "feature_click")
            .scalar()
            or 0
        )

    def _operation_count(self, start: datetime | None = None, end: datetime | None = None) -> int:
        query = self._active_query()
        if start is not None:
            query = query.filter(UserActivityEvent.created_at >= start)
        if end is not None:
            query = query.filter(UserActivityEvent.created_at < end)
        return query.count()

    def _daily_trends(self, end_date, days: int = 14) -> list[dict]:
        rows = []
        for offset in range(days - 1, -1, -1):
            day = end_date - timedelta(days=offset)
            start = datetime.combine(day, time.min)
            end = start + timedelta(days=1)
            rows.append({"date": day, "active_users": self._active_user_count(start, end), "operations": self._operation_count(start, end)})
        max_active = max([row["active_users"] for row in rows] + [1])
        max_operations = max([row["operations"] for row in rows] + [1])
        for index, row in enumerate(rows):
            row["active_percent"] = int(row["active_users"] / max_active * 100)
            row["operation_percent"] = int(row["operations"] / max_operations * 100)
            row["line_x"] = int(index / (days - 1) * 100) if days > 1 else 50
            row["line_y"] = 100 - row["active_percent"]
            row["max_active"] = max_active
            row["max_operations"] = max_operations
        return rows

    def _trend_totals(self, rows: list[dict]) -> dict:
        peak = max(rows, key=lambda row: (row["operations"], row["active_users"]), default=None)
        return {
            "active_users": sum(row["active_users"] for row in rows),
            "operations": sum(row["operations"] for row in rows),
            "peak_date": peak["date"] if peak else None,
        }

    def _top_active_users(self, since_local: datetime) -> list[dict]:
        since = since_local
        rows = (
            self.db.query(
                UserActivityEvent.user_id,
                func.max(UserActivityEvent.username_snapshot).label("username_snapshot"),
                func.max(UserActivityEvent.display_name_snapshot).label("display_name_snapshot"),
                func.max(UserActivityEvent.role_snapshot).label("role_snapshot"),
                func.count(UserActivityEvent.id).label("operation_count"),
                func.max(UserActivityEvent.created_at).label("last_active"),
            )
            .filter(UserActivityEvent.user_id.isnot(None), UserActivityEvent.event_type == "feature_click", UserActivityEvent.created_at >= since)
            .group_by(UserActivityEvent.user_id)
            .order_by(func.count(UserActivityEvent.id).desc(), func.max(UserActivityEvent.created_at).desc())
            .limit(10)
            .all()
        )
        return [
            {
                "user_id": row.user_id,
                "username_snapshot": row.username_snapshot,
                "display_name_snapshot": row.display_name_snapshot,
                "role_snapshot": row.role_snapshot,
                "operation_count": row.operation_count,
                "last_active": row.last_active,
            }
            for row in rows
        ]

    def _top_modules(self, since_local: datetime) -> list[dict]:
        """统计近 30 天高频模块，帮助判断用户实际使用热点。"""
        since = since_local
        rows = (
            self.db.query(
                UserActivityEvent.module,
                func.count(UserActivityEvent.id).label("click_count"),
                func.count(func.distinct(UserActivityEvent.user_id)).label("active_users"),
            )
            .filter(UserActivityEvent.event_type == "feature_click", UserActivityEvent.created_at >= since)
            .group_by(UserActivityEvent.module)
            .order_by(func.count(UserActivityEvent.id).desc())
            .limit(8)
            .all()
        )
        return [
            {
                "module": row.module or "未识别模块",
                "click_count": row.click_count,
                "active_users": row.active_users,
            }
            for row in rows
        ]

    def _top_features(self, since_local: datetime) -> list[dict]:
        """统计近 30 天高频功能，区分同一模块下不同入口。"""
        since = since_local
        rows = (
            self.db.query(
                UserActivityEvent.feature_key,
                func.max(UserActivityEvent.feature_name).label("feature_name"),
                func.max(UserActivityEvent.module).label("module"),
                func.count(UserActivityEvent.id).label("click_count"),
                func.count(func.distinct(UserActivityEvent.user_id)).label("active_users"),
            )
            .filter(UserActivityEvent.event_type == "feature_click", UserActivityEvent.created_at >= since)
            .group_by(UserActivityEvent.feature_key)
            .order_by(func.count(UserActivityEvent.id).desc())
            .limit(10)
            .all()
        )
        return [
            {
                "feature_key": row.feature_key or "unknown",
                "feature_name": row.feature_name or row.feature_key or "未识别功能",
                "module": row.module or "未识别模块",
                "click_count": row.click_count,
                "active_users": row.active_users,
            }
            for row in rows
        ]

    def _top_routes(self, since_local: datetime) -> list[dict]:
        """统计近 30 天高频页面，帮助识别真实访问路径。"""
        since = since_local
        rows = (
            self.db.query(
                UserActivityEvent.route_path,
                func.count(UserActivityEvent.id).label("click_count"),
                func.count(func.distinct(UserActivityEvent.user_id)).label("active_users"),
            )
            .filter(UserActivityEvent.event_type == "feature_click", UserActivityEvent.created_at >= since)
            .group_by(UserActivityEvent.route_path)
            .order_by(func.count(UserActivityEvent.id).desc())
            .limit(8)
            .all()
        )
        return [
            {
                "route_path": row.route_path or "未知页面",
                "click_count": row.click_count,
                "active_users": row.active_users,
            }
            for row in rows
        ]

    def _role_distribution(self, since_local: datetime) -> list[dict]:
        """统计近 30 天不同角色的使用占比。"""
        since = since_local
        rows = (
            self.db.query(
                UserActivityEvent.role_snapshot,
                func.count(UserActivityEvent.id).label("click_count"),
                func.count(func.distinct(UserActivityEvent.user_id)).label("active_users"),
            )
            .filter(UserActivityEvent.event_type == "feature_click", UserActivityEvent.created_at >= since)
            .group_by(UserActivityEvent.role_snapshot)
            .order_by(func.count(UserActivityEvent.id).desc())
            .all()
        )
        return [
            {
                "role": row.role_snapshot or "unknown",
                "click_count": row.click_count,
                "active_users": row.active_users,
            }
            for row in rows
        ]

    def _hourly_distribution(self, day) -> list[dict]:
        """统计当天 24 小时点击分布，所有小时补零，前端可直接画热力条。"""
        start = datetime.combine(day, time.min)
        end = start + timedelta(days=1)
        events = (
            self.db.query(UserActivityEvent.created_at)
            .filter(UserActivityEvent.event_type == "feature_click", UserActivityEvent.created_at >= start, UserActivityEvent.created_at < end)
            .all()
        )
        counts: dict[int, int] = {}
        for row in events:
            # created_at 已按系统业务时区保存，直接归入本地小时。
            local_hour = row.created_at.hour
            counts[local_hour] = counts.get(local_hour, 0) + 1
        return [{"hour": hour, "click_count": counts.get(hour, 0)} for hour in range(24)]

    def _module_from_route(self, route_path: str) -> str:
        """从路由兜底推断模块名称。"""
        path = route_path or ""
        if path.startswith("/meetings"):
            return "会议"
        if path.startswith("/my/meetings"):
            return "我的会议"
        if path.startswith("/agenda"):
            return "议程"
        if path.startswith("/topics"):
            return "Topic"
        if path.startswith("/ai-workshop"):
            return "AI 工坊"
        if path.startswith("/admin"):
            return "系统管理"
        if path.startswith("/notifications"):
            return "通知"
        return "其他"

    def _local_day_start(self, value: datetime) -> datetime:
        """返回系统业务时区语义下的当天开始时间。"""
        return datetime.combine(value.date(), time.min)
