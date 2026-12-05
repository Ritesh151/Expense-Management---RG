from app.api.dependencies import AuthenticatedContext, get_auth_service, get_current_auth
from app.schemas.auth import UpdatePreferencesRequest, UpdateProfileRequest
from app.services.auth_service import AuthService
from fastapi import APIRouter, Depends, Request

router = APIRouter(prefix="/users", tags=["Users"])


@router.get("/me")
async def get_me(
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AuthService = Depends(get_auth_service),
) -> dict[str, object]:
    user = await service.get_profile(auth.user_doc)
    return {
        "success": True,
        "data": {"user": user.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.patch("/me")
async def update_me(
    payload: UpdateProfileRequest,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AuthService = Depends(get_auth_service),
) -> dict[str, object]:
    user = await service.update_profile(user_id=auth.user_id, payload=payload)
    return {
        "success": True,
        "data": {"user": user.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/preferences")
async def get_preferences(
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AuthService = Depends(get_auth_service),
) -> dict[str, object]:
    user = await service.get_profile(auth.user_doc)
    return {
        "success": True,
        "data": {"preferred_locale": user.preferred_locale},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.patch("/preferences")
async def update_preferences(
    payload: UpdatePreferencesRequest,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AuthService = Depends(get_auth_service),
) -> dict[str, object]:
    user = await service.update_profile(
        user_id=auth.user_id,
        payload=UpdateProfileRequest(preferred_locale=payload.preferred_locale),
    )
    return {
        "success": True,
        "data": {"preferred_locale": user.preferred_locale},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }
