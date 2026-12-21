import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from sqlalchemy import event
from sqlalchemy.engine import Engine

PASSWORD = "purchasing workflow password"


def organization(client: TestClient, deliveries: dict, email: str) -> tuple[str, dict[str, str]]:
    assert (
        client.post(
            "/auth/register",
            json={
                "email": email,
                "password": PASSWORD,
                "organization": email,
            },
        ).status_code
        == 202
    )
    assert (
        client.post("/auth/verify-email", json={"token": deliveries[email, "verify"]}).status_code
        == 200
    )
    result = client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert result.status_code == 200
    headers = {"Authorization": f"Bearer {result.json()['access_token']}"}
    org = client.get("/auth/me", headers=headers).json()["organizations"][0]["id"]
    return f"/organizations/{org}/purchasing", headers


def test_purchase_order_and_receipt_scope(client: TestClient, deliveries: dict) -> None:
    first, owner = organization(client, deliveries, "purchases@example.com")
    second, other = organization(client, deliveries, "purchases-other@example.com")
    vendor = client.post(f"{first}/vendors", headers=owner, json={"name": "Supplier"})
    assert vendor.status_code == 201, vendor.text
    body = {
        "number": "PO-01",
        "vendor_id": vendor.json()["id"],
        "currency": "INR",
        "order_date": "2026-01-01",
        "items": [
            {"description": "Paper", "quantity": "2", "unit_price": "15.00", "tax": "3.00"},
        ],
    }
    assert client.post(f"{second}/orders", headers=other, json=body).status_code == 404
    order = client.post(f"{first}/orders", headers=owner, json=body)
    assert order.status_code == 201, order.text
    item = order.json()["items"][0]["id"]
    assert client.get(f"{first}/orders", headers=other).status_code == 403
    text = f"item_id,reference,received_on,quantity\n{item},GR-01,2026-01-02,2\n"
    assert (
        client.post(
            f"{second}/receipts/import",
            headers=other,
            files={"file": ("receipt.csv", text, "text/csv")},
        ).status_code
        == 404
    )
    receipt = client.post(
        f"{first}/receipts/import", headers=owner, files={"file": ("receipt.csv", text, "text/csv")}
    )
    assert receipt.status_code == 201, receipt.text
    assert receipt.json()[0]["quantity"] == "2.0000"
    assert (
        client.post(
            f"{first}/receipts/import",
            headers=owner,
            files={"file": ("receipt.csv", text, "text/csv")},
        ).status_code
        == 409
    )


def test_receipt_import_rejects_oversized_body_before_form_parsing(
    client: TestClient, deliveries: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    scope, owner = organization(client, deliveries, "receipt-limit@example.com")

    parse_calls = 0
    parse_form = Request._get_form

    async def observe_form(request: Request, **kwargs):
        nonlocal parse_calls
        parse_calls += 1
        return await parse_form(request, **kwargs)

    monkeypatch.setattr(Request, "_get_form", observe_form)
    response = client.post(
        f"{scope}/receipts/import",
        headers=owner,
        files={"file": ("oversized.csv", b"x" * 200_000, "text/csv")},
    )
    assert response.status_code == 413
    assert response.json() == {"detail": "Receipt CSV exceeds 128 KB"}
    assert parse_calls == 0


def test_order_list_fetches_items_once_per_page(
    client: TestClient, deliveries: dict, database: Engine
) -> None:
    scope, owner = organization(client, deliveries, "order-list@example.com")
    vendor = client.post(f"{scope}/vendors", headers=owner, json={"name": "Supplier"})
    assert vendor.status_code == 201
    for number in ("PO-A", "PO-B"):
        order = client.post(
            f"{scope}/orders",
            headers=owner,
            json={
                "number": number,
                "vendor_id": vendor.json()["id"],
                "currency": "INR",
                "order_date": "2026-01-01",
                "items": [
                    {"description": f"{number} line one", "quantity": "1", "unit_price": "10"},
                    {"description": f"{number} line two", "quantity": "2", "unit_price": "10"},
                ],
            },
        )
        assert order.status_code == 201, order.text

    item_queries = []

    def count_item_query(conn, cursor, statement, parameters, context, executemany) -> None:
        if "FROM purchase_order_items" in statement:
            item_queries.append(statement)

    event.listen(database, "before_cursor_execute", count_item_query)
    try:
        response = client.get(f"{scope}/orders", headers=owner)
    finally:
        event.remove(database, "before_cursor_execute", count_item_query)
    assert response.status_code == 200, response.text
    assert {
        row["number"]: [item["description"] for item in row["items"]] for row in response.json()
    } == {
        "PO-A": ["PO-A line one", "PO-A line two"],
        "PO-B": ["PO-B line one", "PO-B line two"],
    }
    assert len(item_queries) == 1
