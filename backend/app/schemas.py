"""Pydantic schemas for TableTap API payloads."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class OwnerProfileResponse(BaseModel):
    """Profile details returned to the owner UI."""

    id: str
    name: str
    email: EmailStr
    contact_email: EmailStr | None = None
    logo_url: str | None = None
    profile_completed: bool


class OwnerProfileUpdate(BaseModel):
    """Incoming payload when an owner updates their profile."""

    name: str = Field(min_length=1, max_length=255)
    contact_email: EmailStr
    logo_url: str | None = Field(default=None, max_length=2000)


class MenuItemResponse(BaseModel):
    """Menu item payload used across owner and customer flows."""

    id: str
    name: str
    description: str | None = None
    price: float = Field(ge=0)
    category: str
    image_url: str | None = None
    available: bool = True
    created_at: datetime | None = None
    updated_at: datetime | None = None


class MenuListResponse(BaseModel):
    """Collection wrapper returned by the owner menu endpoint."""

    menu_items: list[MenuItemResponse]


class TableRecord(BaseModel):
    """Single dining table QR payload for owner tooling."""

    id: str
    table_number: int
    qr_code: str
    qr_url: str
    test_url: str


class TableListResponse(BaseModel):
    """Wrapper for the table listing endpoint."""

    tables: list[TableRecord]


class TableGenerationRequest(BaseModel):
    """Incoming request body when creating new QR codes."""

    num_tables: int = Field(ge=1, le=50)


class GeneratedTable(BaseModel):
    """Payload for freshly generated table QR codes."""

    table_id: str
    table_number: int
    qr_code_base64: str
    qr_url: str
    test_url: str


class TableGenerationResponse(BaseModel):
    """Response returned after creating additional tables."""

    tables: list[GeneratedTable]


class TableSettlementResponse(BaseModel):
    """Response payload after marking a table's orders as paid."""

    table_id: str
    updated_order_ids: list[str]


class DashboardTopItem(BaseModel):
    """Aggregate record detailing how often an item was ordered."""

    name: str
    quantity: int = Field(ge=0)


class DashboardStatsResponse(BaseModel):
    """Summary statistics for the owner dashboard cards."""

    total_sales_today: float = Field(ge=0)
    orders_today: int = Field(ge=0)
    average_order_value: float = Field(ge=0)
    pending_orders: int = Field(ge=0)
    ready_orders: int = Field(ge=0)
    top_items: list[DashboardTopItem]


class OrderLineItem(BaseModel):
    """Lightweight representation of a line item on an order."""

    name: str | None = None
    quantity: int = Field(ge=1)
    price: float = Field(ge=0)
    notes: str | None = None


class OrderSummary(BaseModel):
    """Owner-facing summary of an order including items and timing."""

    id: str
    order_number: int
    table_number: int
    status: str
    total: float = Field(ge=0)
    created_at: datetime | None = None
    updated_at: datetime | None = None
    items: list[OrderLineItem]


class OrderListResponse(BaseModel):
    """Paginated order collection for the order management board."""

    orders: list[OrderSummary]
    total_count: int = Field(ge=0)


class OrderStatusUpdateRequest(BaseModel):
    """Payload for updating an order's status."""

    status: Literal["preparing", "ready", "delivered", "paid"]


class OrderStatusUpdateResponse(BaseModel):
    """Acknowledgement returned after mutating an order status."""

    id: str
    order_number: int
    status: str
    updated_at: datetime | None = None


class ActiveOrderSummary(BaseModel):
    """Summary of an active (unpaid) order for the table overview."""

    order_id: str
    order_number: int
    status: str
    total: float = Field(ge=0)
    created_at: datetime | None = None
    items: list[OrderLineItem]


class TableOverviewEntry(BaseModel):
    """Single table tile representation with occupancy state."""

    id: str
    table_number: int
    status: Literal["occupied", "available"]
    active_orders: list[ActiveOrderSummary]


class TablesOverviewResponse(BaseModel):
    """Collection of tables used by the table status board."""

    tables: list[TableOverviewEntry]


__all__ = [
    "DashboardStatsResponse",
    "DashboardTopItem",
    "OrderLineItem",
    "OrderListResponse",
    "OrderStatusUpdateRequest",
    "OrderStatusUpdateResponse",
    "OrderSummary",
    "ActiveOrderSummary",
    "TableOverviewEntry",
    "TablesOverviewResponse",
    "OwnerProfileResponse",
    "OwnerProfileUpdate",
    "MenuItemResponse",
    "MenuListResponse",
    "TableRecord",
    "TableListResponse",
    "TableGenerationRequest",
    "GeneratedTable",
    "TableGenerationResponse",
    "TableSettlementResponse",
]
