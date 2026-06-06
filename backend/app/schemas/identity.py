from app.schemas.common import OrmSchema


class UserOptionOut(OrmSchema):
    """前端下拉框使用的启用用户选项。"""

    id: int
    username: str
    display_name: str
    email: str | None = None
    dept: str | None = None
    group_name: str | None = None
