from datetime import datetime

from app.schemas.common import OrmSchema


class GroupOut(OrmSchema):
    """用户组输出结构。"""

    id: int
    code: str
    name: str
    is_admin_group: bool
    member_count: int | None = None


class UserOut(OrmSchema):
    """用户输出结构，供管理端和登录态接口复用。"""

    id: int
    username: str
    display_name: str
    email: str | None = None
    dept: str | None = None
    role: str
    enabled: bool
    group: GroupOut | None = None
    created_at: datetime
