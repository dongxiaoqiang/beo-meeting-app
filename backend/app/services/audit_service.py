from typing import Any

from fastapi import Request
from sqlalchemy.orm import Session

from app.core.logging import get_app_logger
from app.models import AuditLog, User
from app.services.permissions import can_manage_meetings


logger = get_app_logger("audit")


class AuditService:
    """数据库审计服务。

    应用日志记录系统运行状态；审计表记录“谁在什么时候对哪个业务对象做了什么”，用于后续追责和统计。
    """

    def __init__(self, db: Session):
        self.db = db

    def record(
        self,
        *,
        user: User | None,
        action: str,
        target_type: str | None = None,
        target_id: int | None = None,
        target_label: str | None = None,
        metadata: dict[str, Any] | None = None,
        request: Request | None = None,
    ) -> None:
        """写入审计日志。

        审计失败不应阻断主业务流程，因此这里捕获异常并写入应用日志。
        """
        try:
            row = AuditLog(
                user_id=user.id if user else None,
                username_snapshot=user.username if user else None,
                display_name_snapshot=user.display_name if user else None,
                role_snapshot=user.role if user else None,
                action=action,
                target_type=target_type,
                target_id=target_id,
                target_label=target_label,
                request_method=request.method if request else None,
                request_path=str(request.url.path) if request else None,
                ip_address=request.client.host if request and request.client else None,
                user_agent=request.headers.get("user-agent")[:255] if request and request.headers.get("user-agent") else None,
                metadata_json=metadata or {},
            )
            self.db.add(row)
            self.db.commit()
        except Exception as exc:
            self.db.rollback()
            logger.exception("audit_record_failed action=%s target_type=%s target_id=%s error=%s", action, target_type, target_id, exc)

    def list_logs(
        self,
        *,
        user: User,
        page: int = 1,
        page_size: int = 10,
        action: str = "",
        target_type: str = "",
        keyword: str = "",
        user_id: int | None = None,
        username: str = "",
        display_name: str = "",
        target_label: str = "",
        request_method: str = "",
        request_path: str = "",
        ip_address: str = "",
        created_start=None,
        created_end=None,
    ) -> dict:
        """查询审计日志。

        当前阶段仅 CRM/admin 可查看全量审计日志，避免普通用户看到他人业务活动。
        """
        if not can_manage_meetings(user):
            from app.core.errors import forbidden

            raise forbidden()
        page = max(page, 1)
        page_size = min(max(page_size, 1), 100)
        query = self.db.query(AuditLog)
        if user_id:
            query = query.filter(AuditLog.user_id == user_id)
        if action:
            query = query.filter(AuditLog.action == action)
        if target_type:
            query = query.filter(AuditLog.target_type == target_type)
        if keyword:
            pattern = f"%{keyword}%"
            query = query.filter(
                (AuditLog.username_snapshot.ilike(pattern))
                | (AuditLog.display_name_snapshot.ilike(pattern))
                | (AuditLog.target_label.ilike(pattern))
            )
        # 操作记录查询按字段拆分，避免一个 keyword 混合用户、对象和路径导致结果不可解释。
        if username:
            query = query.filter(AuditLog.username_snapshot.ilike(f"%{username}%"))
        if display_name:
            query = query.filter(AuditLog.display_name_snapshot.ilike(f"%{display_name}%"))
        if target_label:
            query = query.filter(AuditLog.target_label.ilike(f"%{target_label}%"))
        if request_method:
            query = query.filter(AuditLog.request_method == request_method)
        if request_path:
            query = query.filter(AuditLog.request_path.ilike(f"%{request_path}%"))
        if ip_address:
            query = query.filter(AuditLog.ip_address.ilike(f"%{ip_address}%"))
        if created_start:
            query = query.filter(AuditLog.created_at >= created_start)
        if created_end:
            query = query.filter(AuditLog.created_at < created_end)
        total = query.count()
        items = (
            query.order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return {"items": items, "total": total, "page": page, "page_size": page_size}
