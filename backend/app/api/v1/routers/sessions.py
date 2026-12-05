from app.api.dependencies import AuthenticatedContext, get_auth_service, get_current_auth
from app.services.auth_service import AuthService
from fastapi import APIRouter, Depends, Request

router = APIRouter(prefix="/sessions", tags=["Sessions"])


@router.get("")
async def list_sessions(
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AuthService = Depends(get_auth_service),
) -> dict[str, object]:
    sessions = await service.list_sessions(
        user_id=auth.user_id,
        current_session_id=auth.session_id,
    )
    return {
        "success": True,
        "data": {"sessions": [s.model_dump(mode="json") for s in sessions]},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.delete("/{session_id}")
async def revoke_session(
    session_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: AuthService = Depends(get_auth_service),
) -> dict[str, object]:
    ip_address = request.client.host if request.client else None
    user_agent = request.headers.get("User-Agent")
    await service.revoke_session(
        user_id=auth.user_id,
        session_id=session_id,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    return {
        "success": True,
        "data": {"message": "Session revoked"},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }
