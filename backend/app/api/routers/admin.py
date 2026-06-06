from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.api.responses import ok
from app.db.session import get_db
from app.models import User
from app.schemas.common import ListQueryIn
from app.schemas.admin import (
    ActivityEventIn,
    AuditLogOut,
    AuditLogPage,
    GroupCreate,
    GroupUpdate,
    MeetingReadinessConfigIn,
    PasswordReset,
    SystemConfigOut,
    TopicCompletenessRuleIn,
    UserCreate,
    UserPage,
    UserUpdate,
)
from app.schemas.user import GroupOut, UserOut
from app.services.admin_service import AdminService
from app.services.audit_service import AuditService
from app.services.config_service import ConfigService


router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/dashboard")
def admin_dashboard(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """管理首页聚合数据。"""
    result = AdminService(db).dashboard(user)
    data = {
        "meeting_count": result["meeting_count"],
        "topic_count": result["topic_count"],
        "pending_count": result["pending_count"],
        "user_count": result["user_count"],
        "operations": result["operations"],
        "activity": result["activity"],
        "recent_logs": [AuditLogOut.model_validate(item) for item in result["recent_logs"]],
    }
    return ok(data=data)


@router.get("/activity")
def admin_activity(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """活跃统计。"""
    return ok(data=AdminService(db).activity_summary(user))


@router.post("/activity/events")
def record_activity_event(payload: ActivityEventIn, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """记录前端功能点击活跃事件。"""
    event = AdminService(db).record_activity_event(user, payload, request=request)
    return ok(data={"id": event.id}, message="活跃事件已记录")


@router.post("/users/query")
def query_users(payload: ListQueryIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """JSON 查询用户列表，按账号、姓名、邮箱、部门、角色、用户组和状态拆分筛选。"""
    filters = payload.filters or {}
    result = AdminService(db).list_users(
        user,
        page=payload.page,
        page_size=payload.page_size,
        username=_text(filters.get("username")),
        display_name=_text(filters.get("display_name")),
        email=_text(filters.get("email")),
        dept=_text(filters.get("dept")),
        role=_text(filters.get("role")),
        group_id=_int_or_none(filters.get("group_id")),
        enabled=_bool_or_none(filters.get("enabled")),
    )
    return ok(
        data=UserPage(
            items=[UserOut.model_validate(item) for item in result["items"]],
            total=result["total"],
            page=result["page"],
            page_size=result["page_size"],
        )
    )


@router.post("/users")
def create_user(payload: UserCreate, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """创建用户。"""
    created = AdminService(db).create_user(payload, user)
    AuditService(db).record(
        user=user,
        action="create_user",
        target_type="user",
        target_id=created.id,
        target_label=created.username,
        metadata={"role": created.role, "group_id": created.group_id},
        request=request,
    )
    return ok(data=UserOut.model_validate(created), message="用户已创建")


@router.put("/users/{user_id}")
def update_user(user_id: int, payload: UserUpdate, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """更新用户。"""
    updated = AdminService(db).update_user(user_id, payload, user)
    AuditService(db).record(
        user=user,
        action="update_user",
        target_type="user",
        target_id=updated.id,
        target_label=updated.username,
        metadata={"role": updated.role, "enabled": updated.enabled, "group_id": updated.group_id},
        request=request,
    )
    return ok(data=UserOut.model_validate(updated), message="用户已更新")


@router.post("/users/{user_id}/password")
def reset_password(user_id: int, payload: PasswordReset, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """重置用户密码。"""
    updated = AdminService(db).reset_password(user_id, payload, user)
    AuditService(db).record(
        user=user,
        action="reset_user_password",
        target_type="user",
        target_id=updated.id,
        target_label=updated.username,
        request=request,
    )
    return ok(data=UserOut.model_validate(updated), message="密码已重置")


@router.delete("/users/{user_id}")
def delete_user(user_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """删除没有业务记录的用户。"""
    result = AdminService(db).delete_user(user_id, user)
    AuditService(db).record(
        user=user,
        action="delete_user",
        target_type="user",
        target_id=result["id"],
        target_label=result["username"],
        metadata={"role": result["role"], "group_id": result["group_id"]},
        request=request,
    )
    return ok(data=result, message="用户已删除")


@router.get("/groups")
def list_groups(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """查询用户组。"""
    groups = AdminService(db).list_groups(user)
    return ok(data=[GroupOut.model_validate(group) for group in groups])


@router.get("/config")
def get_system_config(db: Session = Depends(get_db), user: User = Depends(current_user)):
    """读取系统配置。"""
    data = ConfigService(db).system_config(user)
    return ok(data=SystemConfigOut(**data))


@router.put("/config/meeting-readiness")
def update_meeting_readiness_config(
    payload: MeetingReadinessConfigIn,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """更新会议准备度配置。"""
    config = ConfigService(db).save_meeting_readiness_config(payload.model_dump(), user)
    AuditService(db).record(
        user=user,
        action="update_config",
        target_type="config",
        target_label="meeting_readiness",
        metadata=config,
        request=request,
    )
    return ok(data=config, message="会议准备度配置已保存")


@router.put("/config/topic-completeness/{scope}")
def update_topic_completeness_config(
    scope: str,
    payload: TopicCompletenessRuleIn,
    request: Request,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """更新指定采购方向的 Topic 完善度规则。"""
    config = ConfigService(db).save_topic_completeness_config(scope, payload.model_dump(), user)
    AuditService(db).record(
        user=user,
        action="update_config",
        target_type="config",
        target_label="topic_completeness",
        metadata={"scope": scope, "rule": config["rules"].get(scope)},
        request=request,
    )
    return ok(data=config, message="Topic 完善度配置已保存")


@router.post("/groups")
def create_group(payload: GroupCreate, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """创建用户组。"""
    group = AdminService(db).create_group(payload, user)
    AuditService(db).record(
        user=user,
        action="create_group",
        target_type="group",
        target_id=group.id,
        target_label=group.code,
        metadata={"name": group.name, "is_admin_group": group.is_admin_group},
        request=request,
    )
    return ok(data=GroupOut.model_validate(group), message="用户组已创建")


@router.put("/groups/{group_id}")
def update_group(group_id: int, payload: GroupUpdate, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """更新用户组。"""
    group = AdminService(db).update_group(group_id, payload, user)
    AuditService(db).record(
        user=user,
        action="update_group",
        target_type="group",
        target_id=group.id,
        target_label=group.code,
        metadata={"name": group.name, "is_admin_group": group.is_admin_group},
        request=request,
    )
    return ok(data=GroupOut.model_validate(group), message="用户组已更新")


@router.delete("/groups/{group_id}")
def delete_group(group_id: int, request: Request, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """删除自定义用户组。"""
    result = AdminService(db).delete_group(group_id, user)
    AuditService(db).record(
        user=user,
        action="delete_group",
        target_type="group",
        target_id=result["id"],
        target_label=result["name"],
        metadata={"code": result["code"], "member_count": result["member_count"]},
        request=request,
    )
    return ok(data=result, message="用户组已删除")


@router.post("/audit-logs/query")
def query_audit_logs(payload: ListQueryIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    """JSON ?????????????????????????"""
    filters = payload.filters or {}
    result = AuditService(db).list_logs(
        user=user,
        page=payload.page,
        page_size=payload.page_size,
        action=_text(filters.get("action")),
        target_type=_text(filters.get("target_type")),
        user_id=_int_or_none(filters.get("user_id")),
        username=_text(filters.get("username")),
        display_name=_text(filters.get("display_name")),
        target_label=_text(filters.get("target_label")),
        request_method=_text(filters.get("request_method")),
        request_path=_text(filters.get("request_path")),
        ip_address=_text(filters.get("ip_address")),
        created_start=_datetime_start_or_none(_text(filters.get("created_start"))),
        created_end=_datetime_exclusive_end_or_none(_text(filters.get("created_end"))),
    )
    data = AuditLogPage(
        items=[AuditLogOut.model_validate(item) for item in result["items"]],
        total=result["total"],
        page=result["page"],
        page_size=result["page_size"],
    )
    return ok(data=data)


def _text(value) -> str:
    """???? JSON ?????"""
    return str(value or "").strip()


def _int_or_none(value):
    """?????????? None??????? int?"""
    if value in (None, ""):
        return None
    return int(value)


def _bool_or_none(value):
    """??????????????????"""
    if value in (None, ""):
        return None
    if isinstance(value, bool):
        return value
    return str(value).lower() in {"true", "1", "yes", "enabled"}


def _datetime_start_or_none(value: str):
    if not value:
        return None
    from datetime import datetime, time

    return datetime.combine(datetime.strptime(value, "%Y-%m-%d").date(), time.min)


def _datetime_exclusive_end_or_none(value: str):
    if not value:
        return None
    from datetime import datetime, time, timedelta

    return datetime.combine(datetime.strptime(value, "%Y-%m-%d").date() + timedelta(days=1), time.min)
