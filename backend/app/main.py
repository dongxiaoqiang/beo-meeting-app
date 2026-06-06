import time
import uuid

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.api.responses import fail
from app.api.routers import admin, agenda, ai, attachments, auth, copilot, meetings, meta, notifications, topics, users
from app.core.config import get_settings
from app.core.logging import get_app_logger, setup_logging


def create_app() -> FastAPI:
    """创建 FastAPI 应用。

    工厂函数集中注册中间件、异常处理和路由，后续测试或部署可以复用同一入口。
    """
    settings = get_settings()
    setup_logging(settings)
    app = FastAPI(title=settings.app_name, version="0.3.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)
    register_request_logging(app)
    app.include_router(meta.router, prefix="/api")
    app.include_router(auth.router, prefix="/api")
    app.include_router(meetings.router, prefix="/api")
    app.include_router(topics.router, prefix="/api")
    app.include_router(agenda.router, prefix="/api")
    app.include_router(notifications.router, prefix="/api")
    app.include_router(users.router, prefix="/api")
    app.include_router(attachments.router, prefix="/api")
    app.include_router(admin.router, prefix="/api")
    app.include_router(ai.router, prefix="/api")
    app.include_router(copilot.router, prefix="/api")
    app.include_router(copilot.legacy_router)
    return app


def register_request_logging(app: FastAPI) -> None:
    """注册请求级日志。

    每个请求生成 request_id，并记录开始、结束、耗时和状态码，方便排查前后端交互问题。
    """
    logger = get_app_logger("request")

    @app.middleware("http")
    async def request_log_middleware(request: Request, call_next):
        request_id = uuid.uuid4().hex[:12]
        start = time.perf_counter()
        client_host = request.client.host if request.client else "-"
        logger.info("request_start request_id=%s method=%s path=%s client=%s", request_id, request.method, request.url.path, client_host)
        try:
            response = await call_next(request)
        except Exception:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            logger.exception("request_error request_id=%s method=%s path=%s duration_ms=%s", request_id, request.method, request.url.path, duration_ms)
            raise
        duration_ms = round((time.perf_counter() - start) * 1000, 2)
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "request_end request_id=%s method=%s path=%s status=%s duration_ms=%s",
            request_id,
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        return response


def register_exception_handlers(app: FastAPI) -> None:
    """注册统一异常响应。

    FastAPI 默认的 detail 字段会造成前端分支处理，这里统一转换成 success/code/message/data。
    """
    logger = get_app_logger("error")

    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        detail = exc.detail
        message = detail.get("message", "请求失败") if isinstance(detail, dict) else str(detail)
        data = detail if isinstance(detail, dict) else None
        logger.warning("http_error method=%s path=%s status=%s message=%s", request.method, request.url.path, exc.status_code, message)
        return fail(message=message, code=f"HTTP_{exc.status_code}", data=data, status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        logger.warning("validation_error method=%s path=%s errors=%s", request.method, request.url.path, exc.errors())
        return fail(message="请求参数校验失败", code="VALIDATION_ERROR", data=exc.errors(), status_code=422)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        logger.exception("unhandled_error method=%s path=%s error=%s", request.method, request.url.path, exc)
        return fail(message="系统异常，请联系管理员", code="INTERNAL_ERROR", status_code=500)


app = create_app()
