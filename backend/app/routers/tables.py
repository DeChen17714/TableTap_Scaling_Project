"""Table and QR code management endpoints."""

from __future__ import annotations

import base64
import uuid
from datetime import datetime, timezone
from io import BytesIO
from typing import Iterable, Sequence

import qrcode
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..dependencies import require_authenticated_restaurant
from ..models import DiningTable, Order, Restaurant
from ..schemas import (
    GeneratedTable,
    TableGenerationRequest,
    TableGenerationResponse,
    TableListResponse,
    TableRecord,
    TableSettlementResponse,
)

router = APIRouter(prefix="/api/tables", tags=["tables"])


def _build_test_url(*, restaurant_id: uuid.UUID, table_id: uuid.UUID) -> str:
    """Return the local test URL for a given table."""

    settings = get_settings()
    base_url = settings.frontend_base_url.rstrip("/")
    return f"{base_url}/menu.html?restaurant={restaurant_id}&table={table_id}"


def _build_qr_url(*, restaurant_id: uuid.UUID, table_id: uuid.UUID) -> str:
    """Return the production-style QR redirect URL."""

    settings = get_settings()
    base_url = settings.frontend_base_url.rstrip("/")
    return f"{base_url}/r/{restaurant_id}/t/{table_id}"


def _generate_qr_code_data_url(content: str) -> str:
    """Generate a PNG QR code for the provided content and return a data URL."""

    qr_encoder = qrcode.QRCode(
        version=1,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=10,
        border=4,
    )
    qr_encoder.add_data(content)
    qr_encoder.make(fit=True)
    image = qr_encoder.make_image(fill_color="black", back_color="white")

    with BytesIO() as buffer:
        image.save(buffer, format="PNG")
        encoded_png = base64.b64encode(buffer.getvalue()).decode("utf-8")
    return f"data:image/png;base64,{encoded_png}"


def _serialize_table(table: DiningTable, *, restaurant: Restaurant) -> TableRecord:
    """Convert a DiningTable ORM entity into an API payload."""

    test_url = _build_test_url(restaurant_id=restaurant.id, table_id=table.id)
    qr_url = _build_qr_url(restaurant_id=restaurant.id, table_id=table.id)
    return TableRecord(
        id=str(table.id),
        table_number=table.table_number,
        qr_code=table.qr_code,
        qr_url=qr_url,
        test_url=test_url,
    )


def _serialize_generated_table(
    table: DiningTable,
    *,
    restaurant: Restaurant,
) -> GeneratedTable:
    """Convert a newly created table into the generation response payload."""

    test_url = _build_test_url(restaurant_id=restaurant.id, table_id=table.id)
    qr_url = _build_qr_url(restaurant_id=restaurant.id, table_id=table.id)
    return GeneratedTable(
        table_id=str(table.id),
        table_number=table.table_number,
        qr_code_base64=table.qr_code,
        qr_url=qr_url,
        test_url=test_url,
    )


@router.get("", response_model=TableListResponse)
async def list_tables(
    restaurant: Restaurant = Depends(require_authenticated_restaurant),
    db: Session = Depends(get_db),
) -> TableListResponse:
    """Return all QR codes associated with the authenticated restaurant."""

    table_records: Sequence[DiningTable] = (
        db.query(DiningTable)
        .filter(DiningTable.restaurant_id == restaurant.id)
        .order_by(DiningTable.table_number.asc())
        .all()
    )
    payload = [_serialize_table(table, restaurant=restaurant) for table in table_records]
    return TableListResponse(tables=payload)


@router.post("/generate-qr", response_model=TableGenerationResponse, status_code=status.HTTP_201_CREATED)
async def generate_qr_codes(
    request: TableGenerationRequest,
    restaurant: Restaurant = Depends(require_authenticated_restaurant),
    db: Session = Depends(get_db),
) -> TableGenerationResponse:
    """Generate additional QR codes and persist them to the database."""

    if request.num_tables < 1:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="num_tables must be greater than zero",
        )

    # Determine the highest existing table number so new tables append sequentially
    highest_table_number = (
        db.query(DiningTable.table_number)
        .filter(DiningTable.restaurant_id == restaurant.id)
        .order_by(DiningTable.table_number.desc())
        .limit(1)
        .scalar()
    )
    last_table_number = highest_table_number or 0

    new_tables: list[DiningTable] = []
    for index in range(request.num_tables):
        # Continue numbering sequentially to keep physical table labels predictable
        next_table_number = last_table_number + index + 1
        table_id = uuid.uuid4()
        test_url = _build_test_url(restaurant_id=restaurant.id, table_id=table_id)
        qr_code_data_url = _generate_qr_code_data_url(test_url)

        table = DiningTable(
            id=table_id,
            restaurant_id=restaurant.id,
            table_number=next_table_number,
            qr_code=qr_code_data_url,
        )
        db.add(table)
        new_tables.append(table)

    db.commit()

    for table in new_tables:
        db.refresh(table)

    response_tables: Iterable[GeneratedTable] = (
        _serialize_generated_table(table, restaurant=restaurant) for table in new_tables
    )
    return TableGenerationResponse(tables=list(response_tables))


@router.post("/{table_id}/mark-paid", response_model=TableSettlementResponse)
async def mark_table_paid(
    table_id: uuid.UUID,
    restaurant: Restaurant = Depends(require_authenticated_restaurant),
    db: Session = Depends(get_db),
) -> TableSettlementResponse:
    """Mark all open orders for a table as paid."""

    table = (
        db.query(DiningTable)
        .filter(
            DiningTable.id == table_id,
            DiningTable.restaurant_id == restaurant.id,
        )
        .first()
    )
    if table is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table not found")

    open_orders: Sequence[Order] = (
        db.query(Order)
        .filter(
            Order.table_id == table_id,
            Order.restaurant_id == restaurant.id,
            Order.status != "paid",
        )
        .all()
    )

    updated_order_ids: list[str] = []
    for order in open_orders:
        order.status = "paid"
        # Persist timestamps in UTC while keeping the database column naive for compatibility with seed data
        order.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
        db.add(order)
        updated_order_ids.append(str(order.id))

    try:
        db.commit()
    except IntegrityError as exc:  # pragma: no cover - defensive guard
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to settle table. Ensure the orders.status check includes the 'paid' state.",
        ) from exc

    return TableSettlementResponse(
        table_id=str(table_id),
        updated_order_ids=updated_order_ids,
    )


__all__ = ["router", "list_tables", "generate_qr_codes", "mark_table_paid"]
