from pydantic import BaseModel, Field

from app.schemas.user import UserOut


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


class ProfileUpdate(BaseModel):
    """当前用户个人资料更新请求。"""

    display_name: str = Field(min_length=1, max_length=100)
    email: str = Field(default="", max_length=200)
    dept: str = Field(default="", max_length=100)


class PasswordChange(BaseModel):
    """当前用户修改密码请求。"""

    old_password: str
    new_password: str = Field(min_length=6, max_length=128)
    confirm_password: str
