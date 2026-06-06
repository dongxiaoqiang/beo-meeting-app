from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import current_user
from app.api.responses import ok
from app.db.session import get_db
from app.models import User
from app.repositories.user_repository import UserRepository
from app.schemas.identity import UserOptionOut


router = APIRouter(prefix="/users", tags=["users"])


@router.get("/options")
def user_options(
    q: str = Query(default="", description="按显示名称、登录账号、邮箱模糊搜索"),
    limit: int = Query(default=30, ge=1, le=100),
    ids: str = Query(default="", description="需要额外回显的已选用户 ID，逗号分隔"),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    """启用用户下拉选项。

    会议行动项、参会人、Topic 授权等业务表单需要选择真实用户；接口按关键字远程检索，避免 2w 用户全量下发。
    """
    users = UserRepository(db).list_enabled_users(search=q, limit=limit, include_ids=_parse_ids(ids))
    data = [
        UserOptionOut(
            id=item.id,
            username=item.username,
            display_name=item.display_name,
            email=item.email,
            dept=item.dept,
            group_name=item.group.name if item.group else None,
        )
        for item in users
    ]
    return ok(data=data)


def _parse_ids(value: str) -> set[int]:
    """解析前端传入的已选用户 ID，非法片段直接忽略。"""
    ids: set[int] = set()
    for item in (value or "").split(","):
        item = item.strip()
        if not item:
            continue
        try:
            ids.add(int(item))
        except ValueError:
            continue
    return ids
