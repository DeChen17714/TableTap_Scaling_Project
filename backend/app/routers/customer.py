"""Endpoints serving the customer-facing TableTap experience."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Iterable, List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..models import DiningTable, MenuItem, Order, OrderItem, Restaurant
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api", tags=["customer"])


class OrderItemPayload(BaseModel):
    menu_item_id: uuid.UUID
    quantity: int = Field(gt=0)
    notes: str | None = None


class OrderPayload(BaseModel):
    restaurant_id: uuid.UUID
    table_id: uuid.UUID
    items: List[OrderItemPayload]


def _ensure_restaurant(session: Session, restaurant_id: uuid.UUID) -> Restaurant:
    restaurant = session.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Restaurant not found")
    return restaurant


@router.get("/restaurant/{restaurant_id}/menu")
def read_restaurant_menu(restaurant_id: uuid.UUID, db: Session = Depends(get_db)) -> dict[str, object]:
    restaurant = _ensure_restaurant(db, restaurant_id)

    menu_items = (
        db.query(MenuItem)
        .filter(MenuItem.restaurant_id == restaurant_id, MenuItem.available.is_(True))
        .order_by(MenuItem.category, MenuItem.name)
        .all()
    )

    categories: dict[str, dict[str, object]] = {}
    for item in menu_items:
        # Group menu items by category to keep the frontend display cohesive
        category_group = categories.setdefault(
            item.category,
            {
                "name": item.category,
                "description": f"Selection of {item.category.lower()}.",
                "items": [],
            },
        )
        category_group["items"].append(
            {
                "id": str(item.id),
                "name": item.name,
                "description": item.description,
                "price": float(item.price),
                "image_url": item.image_url,
                "available": item.available,
            }
        )

    return {
        "restaurant": {"id": str(restaurant.id), "name": restaurant.name},
        "categories": list(categories.values()),
    }


@router.get("/restaurant/{restaurant_id}/table/{table_id}")
def read_table_information(
    restaurant_id: uuid.UUID,
    table_id: uuid.UUID,
    db: Session = Depends(get_db),
) -> dict[str, object]:
    restaurant = _ensure_restaurant(db, restaurant_id)
    dining_table = db.query(DiningTable).filter(DiningTable.id == table_id, DiningTable.restaurant_id == restaurant_id).first()

    if dining_table is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Table not found")

    return {
        "restaurant": {"id": str(restaurant.id), "name": restaurant.name},
        "table": {"id": str(dining_table.id), "table_number": dining_table.table_number},
    }


@router.post("/orders", status_code=status.HTTP_201_CREATED)
def submit_order(order_payload: OrderPayload, db: Session = Depends(get_db)) -> dict[str, object]:
    restaurant = _ensure_restaurant(db, order_payload.restaurant_id)
    dining_table = db.query(DiningTable).filter(
        DiningTable.id == order_payload.table_id,
        DiningTable.restaurant_id == restaurant.id,
    ).first()

    if dining_table is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid table for restaurant")

    if not order_payload.items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Order must include items")

    # Ensure order numbers remain sequential per restaurant
    next_order_number = (
        db.query(func.max(Order.order_number))
        .filter(Order.restaurant_id == restaurant.id)
        .scalar()
        or 0
    ) + 1

    order_total = Decimal("0")
    order_items: list[OrderItem] = []
    for item_payload in order_payload.items:
        menu_item = db.query(MenuItem).filter(
            MenuItem.id == item_payload.menu_item_id,
            MenuItem.restaurant_id == restaurant.id,
        ).first()
        if menu_item is None:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid menu item")

        line_total = menu_item.price * item_payload.quantity
        order_total += line_total

        order_items.append(
            OrderItem(
                menu_item_id=menu_item.id,
                quantity=item_payload.quantity,
                price=menu_item.price,
                notes=item_payload.notes,
            )
        )

    order = Order(
        restaurant_id=restaurant.id,
        table_id=dining_table.id,
        order_number=next_order_number,
        status="pending",
        total=order_total,
        items=order_items,
    )
    db.add(order)
    db.commit()
    db.refresh(order)

    return {
        "order_id": str(order.id),
        "order_number": order.order_number,
        "status": order.status,
        "total": float(order.total),
        "estimated_time": 20,
    }

def _serialize_order_items(order: Order) -> list[dict[str, object]]:
    """Convert an order's line items into a JSON-serializable structure."""

    serialized_items: list[dict[str, object]] = []
    for line_item in order.items:
        menu_item = line_item.menu_item
        serialized_items.append(
            {
                "menu_item_id": str(line_item.menu_item_id),
                "name": menu_item.name if menu_item else None,
                "quantity": line_item.quantity,
                "price": float(line_item.price),
                "notes": line_item.notes,
            }
        )
    return serialized_items


def _serialize_table_orders(current_order: Order, sibling_orders: Iterable[Order]) -> list[dict[str, object]]:
    """Represent all open orders for a table, highlighting add-ons."""

    serialized_orders: list[dict[str, object]] = []
    for candidate in sibling_orders:
        if candidate.status == "paid" and candidate.id != current_order.id:
            continue

        serialized_orders.append(
            {
                "order_id": str(candidate.id),
                "order_number": candidate.order_number,
                "status": candidate.status,
                "is_add_on": candidate.id != current_order.id,
                "is_current": candidate.id == current_order.id,
                "created_at": candidate.created_at.isoformat() if candidate.created_at else None,
                "items": _serialize_order_items(candidate),
                "total": float(candidate.total),
            }
        )

    # Present orders chronologically so add-ons appear after the primary order
    serialized_orders.sort(key=lambda entry: entry["created_at"] or "")
    return serialized_orders


@router.get("/orders/{order_id}/status")
def read_order_status(order_id: uuid.UUID, db: Session = Depends(get_db)) -> dict[str, object]:
    order = (
        db.query(Order)
        .options(
            joinedload(Order.items).joinedload(OrderItem.menu_item),
            joinedload(Order.table),
        )
        .filter(Order.id == order_id)
        .first()
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found")

    sibling_orders = (
        db.query(Order)
        .options(joinedload(Order.items).joinedload(OrderItem.menu_item))
        .filter(Order.table_id == order.table_id)
        .order_by(Order.created_at.asc())
        .all()
    )
    # Include the current order plus any unpaid add-on orders for the same table

    table_orders = _serialize_table_orders(order, sibling_orders)

    return {
        "order_id": str(order.id),
        "order_number": order.order_number,
        "status": order.status,
        "table_number": order.table.table_number,
        "created_at": order.created_at.isoformat(),
        "updated_at": order.updated_at.isoformat(),
        "items": _serialize_order_items(order),
        "table_orders": table_orders,
    }
