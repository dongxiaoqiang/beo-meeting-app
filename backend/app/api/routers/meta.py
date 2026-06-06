from fastapi import APIRouter

from app.api.responses import ok
from app.core.config import get_settings
from app.core.time_utils import app_now
from app.domains.constants import (
    MEETING_STATUS_LABELS,
    PROCUREMENT_SCOPE_OPTIONS,
    TOPIC_CATEGORY_OPTIONS,
    TOPIC_STATUS_LABELS,
    WORKFLOW_STATUS_LABELS,
)
from app.schemas.common import HealthResponse


router = APIRouter(prefix="/meta", tags=["meta"])


@router.get("/health")
def health():
    """健康检查接口。"""
    return ok(data=HealthResponse(ok=True, app=get_settings().app_name, time=app_now()))


@router.get("/options")
def options():
    """前端下拉框使用的静态选项，避免各页面重复硬编码。"""
    return ok(
        data={
            "meeting_status_labels": MEETING_STATUS_LABELS,
            "topic_status_labels": TOPIC_STATUS_LABELS,
            "workflow_status_labels": WORKFLOW_STATUS_LABELS,
            "topic_category_options": TOPIC_CATEGORY_OPTIONS,
            "procurement_scope_options": PROCUREMENT_SCOPE_OPTIONS,
        }
    )
