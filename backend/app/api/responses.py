from typing import Any

from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse


def ok(data: Any = None, message: str = "操作成功", code: str = "OK") -> dict:
    """统一成功响应。

    所有 JSON 业务接口都返回同一层结构，前端只需要在 http 拦截器里统一拆包。
    """
    return {"success": True, "code": code, "message": message, "data": data}


def fail(message: str, code: str = "ERROR", data: Any = None, status_code: int = 400) -> JSONResponse:
    """统一失败响应。"""
    payload = {"success": False, "code": code, "message": message, "data": data}
    return JSONResponse(status_code=status_code, content=jsonable_encoder(payload))
