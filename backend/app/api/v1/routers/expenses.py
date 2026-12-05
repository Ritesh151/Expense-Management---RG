from datetime import date
from typing import Annotated, Literal

from app.api.dependencies import AuthenticatedContext, get_current_auth, get_expense_service
from app.schemas.expense import (
    ExpenseCategoryCreate,
    ExpenseCategoryUpdate,
    ExpenseCreate,
    ExpenseUpdate,
    RecurringExpenseCreate,
    RecurringExpenseUpdate,
)
from app.services.expense_service import ExpenseService
from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile, status

router = APIRouter(prefix="/expenses", tags=["Expenses"])


@router.get("/accounts")
async def list_expense_accounts(
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: ExpenseService = Depends(get_expense_service),
) -> dict[str, object]:
    accounts = await service.list_accounts(auth.user_id)
    return {
        "success": True,
        "data": {"accounts": [a.model_dump(mode="json") for a in accounts]},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/summary")
async def get_expense_summary(
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: ExpenseService = Depends(get_expense_service),
) -> dict[str, object]:
    summary = await service.get_summary(user_id=auth.user_id)
    return {
        "success": True,
        "data": summary.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/analytics")
async def get_expense_analytics(
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: ExpenseService = Depends(get_expense_service),
) -> dict[str, object]:
    analytics = await service.get_analytics(user_id=auth.user_id)
    return {
        "success": True,
        "data": analytics.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/categories")
async def list_expense_categories(
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: ExpenseService = Depends(get_expense_service),
) -> dict[str, object]:
    categories = await service.list_categories(auth.user_id)
    return {
        "success": True,
        "data": {"categories": [c.model_dump(mode="json") for c in categories]},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/categories", status_code=status.HTTP_201_CREATED)
async def create_expense_category(
    payload: ExpenseCategoryCreate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: ExpenseService = Depends(get_expense_service),
) -> dict[str, object]:
    category = await service.create_category(user_id=auth.user_id, payload=payload)
    return {
        "success": True,
        "data": {"category": category.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.patch("/categories/{category_id}")
async def update_expense_category(
    category_id: str,
    payload: ExpenseCategoryUpdate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: ExpenseService = Depends(get_expense_service),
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


@router.delete("/categories/{category_id}")
async def delete_expense_category(
    category_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: ExpenseService = Depends(get_expense_service),
) -> dict[str, object]:
    await service.delete_category(user_id=auth.user_id, category_id=category_id)
    return {
        "success": True,
        "data": {"message": "Expense category deleted"},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/recurring", status_code=status.HTTP_201_CREATED)
async def create_recurring_expense(
    payload: RecurringExpenseCreate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: ExpenseService = Depends(get_expense_service),
) -> dict[str, object]:
    recurring = await service.create_recurring(user_id=auth.user_id, payload=payload)
    return {
        "success": True,
        "data": {"recurring": recurring.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/recurring")
async def list_recurring_expenses(
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: ExpenseService = Depends(get_expense_service),
) -> dict[str, object]:
    items = await service.list_recurring(user_id=auth.user_id)
    return {
        "success": True,
        "data": {"items": [r.model_dump(mode="json") for r in items]},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.patch("/recurring/{recurring_id}")
async def update_recurring_expense(
    recurring_id: str,
    payload: RecurringExpenseUpdate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: ExpenseService = Depends(get_expense_service),
) -> dict[str, object]:
    recurring = await service.update_recurring(
        user_id=auth.user_id, recurring_id=recurring_id, payload=payload
    )
    return {
        "success": True,
        "data": {"recurring": recurring.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.delete("/recurring/{recurring_id}")
async def delete_recurring_expense(
    recurring_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: ExpenseService = Depends(get_expense_service),
) -> dict[str, object]:
    await service.delete_recurring(user_id=auth.user_id, recurring_id=recurring_id)
    return {
        "success": True,
        "data": {"message": "Recurring expense schedule cancelled"},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/recurring/{recurring_id}/occurrences/{occurrence_id}/pay")
async def pay_due_recurring_expense(
    recurring_id: str,
    occurrence_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: ExpenseService = Depends(get_expense_service),
) -> dict[str, object]:
    expense = await service.pay_due_occurrence(
        user_id=auth.user_id, recurring_id=recurring_id, occurrence_id=occurrence_id
    )
    return {
        "success": True,
        "data": {"expense": expense.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/recurring/{recurring_id}/occurrences/{occurrence_id}/skip")
async def skip_due_recurring_expense(
    recurring_id: str,
    occurrence_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: ExpenseService = Depends(get_expense_service),
) -> dict[str, object]:
    await service.skip_due_occurrence(
        user_id=auth.user_id, recurring_id=recurring_id, occurrence_id=occurrence_id
    )
    return {
        "success": True,
        "data": {"message": "Scheduled occurrence skipped"},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_expense(
    payload: ExpenseCreate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: ExpenseService = Depends(get_expense_service),
) -> dict[str, object]:
    expense = await service.create_expense(user_id=auth.user_id, payload=payload)
    return {
        "success": True,
        "data": {"expense": expense.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("")
async def list_expenses(
    request: Request,
    q: str | None = Query(default=None, max_length=100),
    category_id: str | None = Query(default=None, min_length=24, max_length=24),
    account_id: str | None = Query(default=None, min_length=24, max_length=24),
    payment_method: str | None = Query(default=None, max_length=30),
    tag: str | None = Query(default=None, max_length=24),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    min_amount_minor: int | None = Query(default=None, ge=0),
    max_amount_minor: int | None = Query(default=None, ge=0),
    sort_by: Literal["occurred_at", "amount_minor", "title", "merchant"] = Query(
        default="occurred_at"
    ),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: ExpenseService = Depends(get_expense_service),
) -> dict[str, object]:
    data = await service.list_expenses(
        user_id=auth.user_id,
        q=q,
        category_id=category_id,
        account_id=account_id,
        payment_method=payment_method,
        tag=tag,
        start_date=start_date,
        end_date=end_date,
        min_amount_minor=min_amount_minor,
        max_amount_minor=max_amount_minor,
        sort_by=sort_by,
        sort_order=sort_order,
        page=page,
        page_size=page_size,
    )
    return {
        "success": True,
        "data": data.model_dump(mode="json"),
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/{expense_id}")
async def get_expense(
    expense_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: ExpenseService = Depends(get_expense_service),
) -> dict[str, object]:
    expense = await service.get_expense(user_id=auth.user_id, expense_id=expense_id)
    return {
        "success": True,
        "data": {"expense": expense.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.patch("/{expense_id}")
async def update_expense(
    expense_id: str,
    payload: ExpenseUpdate,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: ExpenseService = Depends(get_expense_service),
) -> dict[str, object]:
    expense = await service.update_expense(
        user_id=auth.user_id, expense_id=expense_id, payload=payload
    )
    return {
        "success": True,
        "data": {"expense": expense.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.delete("/{expense_id}")
async def delete_expense(
    expense_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: ExpenseService = Depends(get_expense_service),
) -> dict[str, object]:
    await service.delete_expense(user_id=auth.user_id, expense_id=expense_id)
    return {
        "success": True,
        "data": {"message": "Expense transaction reversed and archived"},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.post("/{expense_id}/attachments", status_code=status.HTTP_201_CREATED)
async def upload_expense_attachment(
    expense_id: str,
    request: Request,
    file: UploadFile = File(...),
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: ExpenseService = Depends(get_expense_service),
) -> dict[str, object]:
    raw_bytes = await file.read()
    attachment = await service.upload_attachment(
        user_id=auth.user_id,
        expense_id=expense_id,
        filename=file.filename or "receipt",
        content_type=file.content_type,
        data=raw_bytes,
    )
    return {
        "success": True,
        "data": {"attachment": attachment.model_dump(mode="json")},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/{expense_id}/attachments")
async def list_expense_attachments(
    expense_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: ExpenseService = Depends(get_expense_service),
) -> dict[str, object]:
    attachments = await service.list_attachments(user_id=auth.user_id, expense_id=expense_id)
    return {
        "success": True,
        "data": {"attachments": [a.model_dump(mode="json") for a in attachments]},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }


@router.get("/{expense_id}/attachments/{attachment_id}/download")
async def download_expense_attachment(
    expense_id: str,
    attachment_id: str,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: ExpenseService = Depends(get_expense_service),
) -> Response:
    content, mime_type, filename = await service.download_attachment(
        user_id=auth.user_id, expense_id=expense_id, attachment_id=attachment_id
    )
    return Response(
        content=content,
        media_type=mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.delete("/{expense_id}/attachments/{attachment_id}")
async def delete_expense_attachment(
    expense_id: str,
    attachment_id: str,
    request: Request,
    auth: AuthenticatedContext = Depends(get_current_auth),
    service: ExpenseService = Depends(get_expense_service),
) -> dict[str, object]:
    await service.delete_attachment(
        user_id=auth.user_id, expense_id=expense_id, attachment_id=attachment_id
    )
    return {
        "success": True,
        "data": {"message": "Attachment deleted"},
        "meta": {"request_id": getattr(request.state, "request_id", None)},
        "error": None,
    }
