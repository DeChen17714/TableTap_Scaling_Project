"""Integration tests for customer-facing endpoints."""

from __future__ import annotations

from uuid import UUID

from fastapi.testclient import TestClient

from app.models import Order, OrderItem

SEED_RESTAURANT_ID = UUID("18082fa3-b792-43b5-ade9-e6dd8d62590d")
SEED_TABLE_ID = UUID("64dc492d-72b2-4585-8574-17202872c8fd")
SEED_ORDER_ID = UUID("59e867fa-34f9-4a4c-8bfd-549c7f0561ec")
SEED_MENU_ITEM_IDS = [
    UUID("264091f5-65ca-4a21-87fe-b03ebb64c9f5"),
    UUID("5906b319-bfbe-4e08-8b77-eb208523f6ee"),
]


def test_read_menu_returns_demo_categories(test_client: TestClient) -> None:
    response = test_client.get(f"/api/restaurant/{SEED_RESTAURANT_ID}/menu")
    assert response.status_code == 200

    payload = response.json()
    assert payload["restaurant"]["id"] == str(SEED_RESTAURANT_ID)
    assert len(payload.get("categories", [])) >= 1


def test_read_table_information(test_client: TestClient) -> None:
    response = test_client.get(
        f"/api/restaurant/{SEED_RESTAURANT_ID}/table/{SEED_TABLE_ID}"
    )
    assert response.status_code == 200

    payload = response.json()
    assert payload["table"]["table_number"] == 1


def test_read_order_status(test_client: TestClient) -> None:
    response = test_client.get(f"/api/orders/{SEED_ORDER_ID}/status")
    assert response.status_code == 200

    payload = response.json()
    assert payload["order_id"] == str(SEED_ORDER_ID)
    assert payload["status"] in {"pending", "preparing", "ready", "delivered", "paid"}

    items = payload.get("items", [])
    assert isinstance(items, list)
    assert items, "Expected at least one line item in order status payload"
    first_item = items[0]
    assert {"menu_item_id", "name", "quantity", "price"}.issubset(first_item.keys())

    table_orders = payload.get("table_orders", [])
    assert isinstance(table_orders, list)
    assert table_orders, "Expected current order to appear in table_orders"
    assert any(order["is_current"] for order in table_orders)


def test_submit_order_inserts_record(test_client: TestClient, db_session) -> None:
    order_request = {
        "restaurant_id": str(SEED_RESTAURANT_ID),
        "table_id": str(SEED_TABLE_ID),
        "items": [
            {"menu_item_id": str(SEED_MENU_ITEM_IDS[0]), "quantity": 2},
            {"menu_item_id": str(SEED_MENU_ITEM_IDS[1]), "quantity": 1},
        ],
    }

    response = test_client.post("/api/orders", json=order_request)
    assert response.status_code == 201

    payload = response.json()
    new_order_id = UUID(payload["order_id"])
    try:
        order = db_session.get(Order, new_order_id)
        assert order is not None
        assert order.table_id == SEED_TABLE_ID
        expected_total = sum(item.price * item.quantity for item in order.items)
        assert order.total == expected_total
    finally:
        db_session.query(OrderItem).filter(OrderItem.order_id == new_order_id).delete()
        db_session.query(Order).filter(Order.id == new_order_id).delete()
        db_session.commit()
