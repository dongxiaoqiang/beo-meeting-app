from fastapi import HTTPException, status


def unauthorized(message: str = "未登录或登录已过期") -> HTTPException:
    """构造统一的 401 业务异常。"""
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=message)


def forbidden(message: str = "无权执行该操作") -> HTTPException:
    """构造统一的 403 业务异常。"""
    return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=message)


def not_found(message: str = "资源不存在") -> HTTPException:
    """构造统一的 404 业务异常。"""
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=message)


def bad_request(message: str) -> HTTPException:
    """构造统一的 400 业务异常。"""
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)
