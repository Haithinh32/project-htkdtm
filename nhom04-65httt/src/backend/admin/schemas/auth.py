from pydantic import BaseModel, Field

from admin.enums import UserRole


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=200)


class CurrentUser(BaseModel):
    username: str
    name: str
    role: UserRole


class EspoAuthOut(BaseModel):
    """Token đăng nhập EspoCRM để trang CRM nhúng trong cổng không phải đăng nhập lần nữa."""
    user_name: str
    token: str


class LoginOut(CurrentUser):
    espo_auth: EspoAuthOut | None = None
