"""Integration tests for QR table management endpoints."""

from __future__ import annotations

from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.auth import create_access_token
from app.models import DiningTable, Order, Restaurant

DEMO_RESTAURANT_ID = UUID("18082fa3-b792-43b5-ade9-e6dd8d62590d")
DEMO_TABLE_ID = UUID("64dc492d-72b2-4585-8574-17202872c8fd")
DEMO_ORDER_ID = UUID("59e867fa-34f9-4a4c-8bfd-549c7f0561ec")


def _auth_header(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def owner_token(db_session) -> str:
    restaurant = db_session.get(Restaurant, DEMO_RESTAURANT_ID)
    assert restaurant is not None, "Demo restaurant must exist in seed data"
    return create_access_token(restaurant.id, restaurant.name)


def test_list_tables_returns_seeded_entries(
    test_client: TestClient,
    owner_token: str,
) -> None:
    response = test_client.get("/api/tables", headers=_auth_header(owner_token))
    assert response.status_code == 200

    payload = response.json()
    tables = payload.get("tables", [])
    assert isinstance(tables, list)
    assert tables, "Expected at least one table entry for the demo restaurant"

    record = tables[0]
    assert {"id", "table_number", "qr_code", "qr_url", "test_url"}.issubset(record.keys())
    assert record["qr_code"].startswith("data:image/png;base64,")


def test_generate_qr_codes_creates_incremental_tables(
    test_client: TestClient,
    db_session,
    owner_token: str,
) -> None:
    initial_max_number = (
        db_session.query(DiningTable.table_number)
        .filter(DiningTable.restaurant_id == DEMO_RESTAURANT_ID)
        .order_by(DiningTable.table_number.desc())
        .limit(1)
        .scalar()
        or 0
    )

    response = test_client.post(
        "/api/tables/generate-qr",
        json={"num_tables": 2},
        headers=_auth_header(owner_token),
    )
    assert response.status_code == 201

    payload = response.json()
    generated = payload.get("tables", [])
    assert len(generated) == 2

    expected_numbers = [initial_max_number + 1, initial_max_number + 2]
    actual_numbers = [entry["table_number"] for entry in generated]
    assert actual_numbers == expected_numbers

    for entry in generated:
        assert entry["qr_code_base64"].startswith("data:image/png;base64,")
        assert entry["test_url"].endswith(entry["table_id"])

    generated_ids = [UUID(entry["table_id"]) for entry in generated]
    try:
        persisted_numbers = [
            table.table_number
            for table in db_session.query(DiningTable)
            .filter(DiningTable.id.in_(generated_ids))
            .all()
        ]
        assert sorted(persisted_numbers) == expected_numbers
    finally:
        (
            db_session.query(DiningTable)
            .filter(DiningTable.id.in_(generated_ids))
            .delete(synchronize_session=False)
        )
        db_session.commit()


def test_mark_table_paid_updates_open_orders(
    test_client: TestClient,
    db_session,
    owner_token: str,
) -> None:
    db_session.execute(
        text(
            "ALTER TABLE orders DROP CONSTRAINT IF EXISTS orders_status_check"
        )
    )
    db_session.execute(
        text(
            "ALTER TABLE orders ADD CONSTRAINT orders_status_check CHECK (status IN ('pending', 'preparing', 'ready', 'delivered', 'paid'))"
        )
    )
    db_session.commit()

    order = db_session.get(Order, DEMO_ORDER_ID)
    assert order is not None

    original_status = order.status
    order.status = "delivered"
    db_session.add(order)
    db_session.commit()

    try:
        response = test_client.post(
            f"/api/tables/{DEMO_TABLE_ID}/mark-paid",
            headers=_auth_header(owner_token),
        )
        assert response.status_code == 200

        payload = response.json()
        assert str(DEMO_ORDER_ID) in payload.get("updated_order_ids", [])

        db_session.refresh(order)
        assert order.status == "paid"
    finally:
        order.status = original_status
        db_session.add(order)
        db_session.commit()
