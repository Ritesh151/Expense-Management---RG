from typing import Annotated, Literal

from app.api.dependencies import AuthenticatedContext, get_category_service, get_current_auth
from app.schemas.accounts import CategoryCreate, CategoryUpdate
from app.services.category_service import CategoryService
from fastapi import APIRouter, Depends, Query, Request, status

router = APIRouter(prefix="/categories", tags=["Categories"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_category(
    payload: CategoryCreate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: CategoryService = Depends(get_category_service),
) -> dict[str, object]:
    category = await service.create_category(user_id=auth.user_id, payload=payload)
    return {
        "success": True,
        "data": {"category": category.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("")
async def list_categories(
    request: Request,
    type: Literal["income", "expense"] | None = Query(default=None),
    include_archived: bool = Query(default=True),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: CategoryService = Depends(get_category_service),
) -> dict[str, object]:
    categories = await service.list_categories(
        user_id=auth.user_id, cat_type=type, include_archived=include_archived
    )
    return {
        "success": True,
        "data": {"categories": [c.model_dump(mode="json") for c in categories]},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/{category_id}")
async def get_category(
    category_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: CategoryService = Depends(get_category_service),
) -> dict[str, object]:
    category = await service.get_category(user_id=auth.user_id, category_id=category_id)
    return {
        "success": True,
        "data": {"category": category.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.patch("/{category_id}")
async def update_category(
    category_id: str,
    payload: CategoryUpdate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: CategoryService = Depends(get_category_service),
) -> dict[str, object]:
    category = await service.update_category(
        user_id=auth.user_id, category_id=category_id, payload=payload
    )
    return {
        "success": True,
        "data": {"category": category.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.delete("/{category_id}")
async def delete_category(
    category_id: str,
    request: Request,
    reassign_to_category_id: str | None = Query(default=None, min_length=24, max_length=24),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: CategoryService = Depends(get_category_service),
) -> dict[str, object]:
    message = await service.delete_or_reassign_category(
        user_id=auth.user_id,
        category_id=category_id,
        reassign_to_category_id=reassign_to_category_id,
    )
    return {
        "success": True,
        "data": {"message": message},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/{category_id}/transactions")
async def list_category_transactions(
    category_id: str,
    request: Request,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: CategoryService = Depends(get_category_service),
) -> dict[str, object]:
    data = await service.list_category_transactions(
        user_id=auth.user_id, category_id=category_id, page=page, page_size=page_size
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }
