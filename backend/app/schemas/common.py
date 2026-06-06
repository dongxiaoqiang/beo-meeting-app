from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class OrmSchema(BaseModel):
    """允许 Pydantic 直接从 SQLAlchemy ORM 对象构造响应 DTO。"""

    model_config = ConfigDict(from_attributes=True)


class HealthResponse(BaseModel):
    ok: bool
    app: str
    time: datetime


class PageOut(BaseModel):
    """通用分页响应。

    各列表接口统一返回 items/total/page/page_size，前端分页组件不需要为每个模块单独适配结构。
    """

    items: list
    total: int
    page: int
    page_size: int


class ListQueryIn(BaseModel):
    """统一列表查询请求。

    前端所有列表筛选都用 POST JSON 提交，筛选字段放在 filters 中，避免 URL 过长和跨页面泄漏查询状态。
    """

    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=10, ge=1, le=100)
    filters: dict = Field(default_factory=dict)
    sort: dict = Field(default_factory=dict)
