from app.api.dependencies import AuthenticatedContext, get_auth_service, get_current_auth
from app.core.config import Settings, get_settings
from app.middleware.rate_limit import rate_limit_dependency
from app.schemas.auth import (
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResendVerificationRequest,
    ResetPasswordRequest,
    VerifyEmailRequest,
)
from app.services.auth_service import AuthService, AuthTokens
from fastapi import APIRouter, Depends, Request, Response, status

router = APIRouter(prefix="/auth", tags=["Authentication"])


def _client_meta(request: Request) -> tuple[str | None, str | None]:
    ip_address = request.client.host if request.client else None
    user_agent = request.headers.get("User-Agent")
    return ip_address, user_agent


def _set_auth_cookies(response: Response, tokens: AuthTokens, settings: Settings) -> None:
    response.set_cookie(
        key="access_token",
        value=tokens.access_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        domain=settings.COOKIE_DOMAIN,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    response.set_cookie(
        key="refresh_token",
        value=tokens.refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        domain=settings.COOKIE_DOMAIN,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/",
    )
    response.set_cookie(
        key="csrf_token",
        value=tokens.csrf_token,
        httponly=False,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        domain=settings.COOKIE_DOMAIN,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/",
    )


def _clear_auth_cookies(response: Response, settings: Settings) -> None:
    for cookie_name in ("access_token", "refresh_token", "csrf_token"):
        response.delete_cookie(
            key=cookie_name,
            domain=settings.COOKIE_DOMAIN,
            path="/",
        )


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(rate_limit_dependency(scope="auth_register", max_requests=10, window_seconds=60))
    ],
)
async def register(
    payload: RegisterRequest,
    request: Request,
    service: AuthService = Depends(get_auth_service),
) -> dict[str, object]:
    ip_address, user_agent = _client_meta(request)
    user, email_sent = await service.register(
        payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return {
        "success": True,
        "data": {
            "user": user.model_dump(mode="json"),
            "verification_email_sent": email_sent,
        },
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post(
    "/login",
    dependencies=[
        Depends(rate_limit_dependency(scope="auth_login", max_requests=10, window_seconds=60))
    ],
)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    service: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    ip_address, user_agent = _client_meta(request)
    user, tokens = await service.login(
        payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    _set_auth_cookies(response, tokens, settings)
    return {
        "success": True,
        "data": {"user": user.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/refresh")
async def refresh_session(
    request: Request,
    response: Response,
    service: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    ip_address, user_agent = _client_meta(request)
    raw_refresh = request.cookies.get("refresh_token")
    user, tokens = await service.refresh(
        raw_refresh,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    _set_auth_cookies(response, tokens, settings)
    return {
        "success": True,
        "data": {"user": user.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/logout")
async def logout(
    request: Request,
    response: Response,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    ip_address, user_agent = _client_meta(request)
    await service.logout(
        user_id=auth.user_id,
        session_id=auth.session_id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    _clear_auth_cookies(response, settings)
    return {
        "success": True,
        "data": {"message": "Logged out successfully"},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/logout-all")
async def logout_all(
    request: Request,
    response: Response,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    ip_address, user_agent = _client_meta(request)
    revoked_count = await service.logout_all(
        user_id=auth.user_id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    _clear_auth_cookies(response, settings)
    return {
        "success": True,
        "data": {"message": "All sessions revoked", "revoked_count": revoked_count},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/verify-email")
async def verify_email(
    payload: VerifyEmailRequest,
    request: Request,
    service: AuthService = Depends(get_auth_service),
) -> dict[str, object]:
    ip_address, user_agent = _client_meta(request)
    await service.verify_email(
        payload.token,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return {
        "success": True,
        "data": {"message": "Email verified successfully"},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post(
    "/resend-verification",
    dependencies=[
        Depends(
            rate_limit_dependency(scope="auth_resend_verify", max_requests=5, window_seconds=60)
        )
    ],
)
async def resend_verification(
    payload: ResendVerificationRequest,
    request: Request,
    service: AuthService = Depends(get_auth_service),
) -> dict[str, object]:
    ip_address, user_agent = _client_meta(request)
    sent = await service.resend_verification(
        payload.email,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return {
        "success": True,
        "data": {
            "message": (
                "If the account exists and is unverified, a verification email has been processed."
            ),
            "email_sent": sent,
        },
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post(
    "/forgot-password",
    dependencies=[
        Depends(rate_limit_dependency(scope="auth_forgot_pw", max_requests=5, window_seconds=60))
    ],
)
async def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    service: AuthService = Depends(get_auth_service),
) -> dict[str, object]:
    ip_address, user_agent = _client_meta(request)
    sent = await service.forgot_password(
        payload.email,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return {
        "success": True,
        "data": {
            "message": (
                "If an account exists for this email, "
                "password reset instructions have been processed."
            ),
            "email_sent": sent,
        },
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/reset-password")
async def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    service: AuthService = Depends(get_auth_service),
) -> dict[str, object]:
    ip_address, user_agent = _client_meta(request)
    await service.reset_password(
        payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return {
        "success": True,
        "data": {"message": "Password reset successfully"},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/change-password")
async def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    response: Response,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AuthService = Depends(get_auth_service),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    ip_address, user_agent = _client_meta(request)
    await service.change_password(
        user_doc=auth.user_doc,
        payload=payload,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    _clear_auth_cookies(response, settings)
    return {
        "success": True,
        "data": {"message": "Password changed successfully. Please sign in again."},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }
