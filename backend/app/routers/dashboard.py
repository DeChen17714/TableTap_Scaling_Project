"""Owner dashboard metrics and order management endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Iterable

from fastapi import APIRouter, Depends, HTTPException, Query, status as http_status
from sqlalchemy import func
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..dependencies import require_authenticated_restaurant
from ..models import DiningTable, MenuItem, Order, OrderItem, Restaurant
from ..schemas import (
    ActiveOrderSummary,
    DashboardStatsResponse,
    OrderLineItem,
    OrderListResponse,
    OrderStatusUpdateRequest,
    OrderStatusUpdateResponse,
    OrderSummary,
    TableOverviewEntry,
    TablesOverviewResponse,
)

router = APIRouter(tags=["dashboard"])


def _start_and_end_of_today() -> tuple[datetime, datetime]:
    """Return naive datetime bounds for the current UTC day."""

    now = datetime.utcnow()
    start_of_day = datetime(year=now.year, month=now.month, day=now.day)
    end_of_day = start_of_day + timedelta(days=1)
    return start_of_day, end_of_day


def _serialize_order_items(order_items: Iterable[OrderItem]) -> list[OrderLineItem]:
    """Transform ORM order items into response DTOs."""

    serialized_items: list[OrderLineItem] = []
    for item in order_items:
        menu_item = item.menu_item
        serialized_items.append(
            OrderLineItem(
                name=menu_item.name if menu_item else None,
                quantity=item.quantity,
                price=float(item.price),
                notes=item.notes,
            )
        )
    return serialized_items


@router.get("/api/dashboard/stats", response_model=DashboardStatsResponse)
def read_dashboard_stats(
    restaurant: Restaurant = Depends(require_authenticated_restaurant),
    db: Session = Depends(get_db),
) -> DashboardStatsResponse:
    """Return aggregated sales metrics for the active restaurant."""

    start_of_day, end_of_day = _start_and_end_of_today()

    total_sales_result = (
        db.query(func.coalesce(func.sum(Order.total), 0))
        .filter(
            Order.restaurant_id == restaurant.id,
            Order.created_at >= start_of_day,
            Order.created_at < end_of_day,
        )
        .scalar()
    )
    total_sales_value = float(total_sales_result or 0)

    orders_today = (
        db.query(func.count(Order.id))
        .filter(
            Order.restaurant_id == restaurant.id,
            Order.created_at >= start_of_day,
            Order.created_at < end_of_day,
        )
        .scalar()
    ) or 0

    pending_orders = (
        db.query(func.count(Order.id))
        .filter(
            Order.restaurant_id == restaurant.id,
            Order.status == "pending",
            Order.created_at >= start_of_day,
            Order.created_at < end_of_day,
        )
        .scalar()
    ) or 0

    ready_orders = (
        db.query(func.count(Order.id))
        .filter(
            Order.restaurant_id == restaurant.id,
            Order.status == "ready",
            Order.created_at >= start_of_day,
            Order.created_at < end_of_day,
        )
        .scalar()
    ) or 0

    average_order_value = total_sales_value / orders_today if orders_today else 0.0

    top_items_query = (
        db.query(
            MenuItem.name,
            func.coalesce(func.sum(OrderItem.quantity), 0).label("item_quantity"),
        )
        .join(OrderItem, OrderItem.menu_item_id == MenuItem.id)
        .join(Order, OrderItem.order_id == Order.id)
        .filter(
            Order.restaurant_id == restaurant.id,
            Order.created_at >= start_of_day,
            Order.created_at < end_of_day,
        )
        .group_by(MenuItem.name)
        .order_by(func.sum(OrderItem.quantity).desc())
        .limit(5)
    )

    top_items = [
        {
            "name": name,
            "quantity": int(quantity or 0),
        }
        for name, quantity in top_items_query.all()
    ]

    return DashboardStatsResponse(
        total_sales_today=round(total_sales_value, 2),
        orders_today=int(orders_today),
        average_order_value=round(average_order_value, 2),
        pending_orders=int(pending_orders),
        ready_orders=int(ready_orders),
        top_items=top_items,
    )


VALID_ORDER_STATUSES = {"pending", "preparing", "ready", "delivered", "paid"}


@router.get("/api/orders", response_model=OrderListResponse)
def list_orders(
    status_filter: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    restaurant: Restaurant = Depends(require_authenticated_restaurant),
    db: Session = Depends(get_db),
) -> OrderListResponse:
    """Return a paginated set of orders, optionally filtered by status."""

    # Build a base query with eager loading so list/detail responses share the same shape
    orders_query = (
        db.query(Order)
        .options(
            selectinload(Order.items).selectinload(OrderItem.menu_item),
            selectinload(Order.table),
        )
        .filter(Order.restaurant_id == restaurant.id)
        .order_by(Order.created_at.desc())
    )

    if status_filter:
        if status_filter not in VALID_ORDER_STATUSES:
            raise HTTPException(status_code=http_status.HTTP_400_BAD_REQUEST, detail="Invalid status filter")
        orders_query = orders_query.filter(Order.status == status_filter)
    else:
        orders_query = orders_query.filter(Order.status != "paid")

    total_count = orders_query.count()
    orders = orders_query.offset(offset).limit(limit).all()

    order_summaries: list[OrderSummary] = []
    for order in orders:
        if not order.table:
            continue
        order_summaries.append(
            OrderSummary(
                id=str(order.id),
                order_number=order.order_number,
                table_number=order.table.table_number,
                status=order.status,
                total=float(order.total or Decimal()),
                created_at=order.created_at,
                updated_at=order.updated_at,
                items=_serialize_order_items(order.items),
            )
        )

    return OrderListResponse(orders=order_summaries, total_count=total_count)


@router.put("/api/orders/{order_id}/status", response_model=OrderStatusUpdateResponse)
def update_order_status(
    order_id: uuid.UUID,
    payload: OrderStatusUpdateRequest,
    restaurant: Restaurant = Depends(require_authenticated_restaurant),
    db: Session = Depends(get_db),
) -> OrderStatusUpdateResponse:
    """Mutate the status of an order owned by the authenticated restaurant."""

    order = (
        db.query(Order)
        .filter(
            Order.id == order_id,
            Order.restaurant_id == restaurant.id,
        )
        .first()
    )

    if order is None:
        raise HTTPException(status_code=http_status.HTTP_404_NOT_FOUND, detail="Order not found")

    if order.status == "paid" and payload.status != "paid":
        raise HTTPException(
            status_code=http_status.HTTP_400_BAD_REQUEST,
            detail="Paid orders cannot transition to another status",
        )

    order.status = payload.status
    order.updated_at = datetime.utcnow()
    db.add(order)
    db.commit()
    db.refresh(order)

    return OrderStatusUpdateResponse(
        id=str(order.id),
        order_number=order.order_number,
        status=order.status,
        updated_at=order.updated_at,
    )


@router.get("/api/tables/overview", response_model=TablesOverviewResponse)
def read_table_overview(
    restaurant: Restaurant = Depends(require_authenticated_restaurant),
    db: Session = Depends(get_db),
) -> TablesOverviewResponse:
    """Provide table occupancy and active order details for the owner HUD."""

    tables = (
        db.query(DiningTable)
        .options(
            selectinload(DiningTable.orders)
            .selectinload(Order.items)
            .selectinload(OrderItem.menu_item),
        )
        .filter(DiningTable.restaurant_id == restaurant.id)
        .order_by(DiningTable.table_number.asc())
        .all()
    )

    table_entries: list[TableOverviewEntry] = []
    for table in tables:
        active_orders: list[ActiveOrderSummary] = []
        for order in sorted(table.orders, key=lambda record: record.created_at or datetime.utcnow()):
            if order.status == "paid":
                continue
            active_orders.append(
                ActiveOrderSummary(
                    order_id=str(order.id),
                    order_number=order.order_number,
                    status=order.status,
                    total=float(order.total or Decimal()),
                    created_at=order.created_at,
                    items=_serialize_order_items(order.items),
                )
            )

        table_entries.append(
            TableOverviewEntry(
                id=str(table.id),
                table_number=table.table_number,
                status="occupied" if active_orders else "available",
                active_orders=active_orders,
            )
        )

    return TablesOverviewResponse(tables=table_entries)


__all__ = [
    "router",
    "read_dashboard_stats",
    "list_orders",
    "update_order_status",
    "read_table_overview",
]
