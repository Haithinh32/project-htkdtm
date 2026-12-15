from fastapi import APIRouter, Depends, Response

from admin.config import SESSION_COOKIE, SESSION_HOURS, admin_settings
from admin.schemas.auth import CurrentUser, LoginOut, LoginRequest
from admin.security import create_token, get_current_user
from admin.services import auth_service

router = APIRouter(prefix="/auth", tags=["Đăng nhập"])


@router.post("/login", response_model=LoginOut)
async def login(body: LoginRequest, response: Response) -> LoginOut:
    user = await auth_service.login(body.username, body.password)
    # Cookie phiên chỉ chứa tên + vai trò; token EspoCRM trả về một lần cho trình duyệt (CRM nhúng tự đăng nhập)
    response.set_cookie(SESSION_COOKIE, create_token(auth_service.to_current_user(user)),
                        max_age=SESSION_HOURS * 3600, httponly=True, samesite="strict",
                        secure=admin_settings.cookie_secure)
    return user


@router.post("/logout", status_code=204)
async def logout(response: Response) -> Response:
    response.delete_cookie(SESSION_COOKIE)
    response.status_code = 204
    return response


@router.get("/me", response_model=CurrentUser)
async def me(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    return user
