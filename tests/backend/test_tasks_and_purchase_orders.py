"""
Tests for the tasks and purchase order API endpoints.
"""
import pytest

import main


@pytest.fixture(autouse=True)
def clear_state():
    """Tasks and purchase orders are module-level in-memory state; isolate each test."""
    main.tasks.clear()
    main.purchase_orders.clear()
    yield
    main.tasks.clear()
    main.purchase_orders.clear()


def _po_payload(**overrides):
    payload = {
        "backlog_item_id": main.backlog_items[0]["id"],
        "supplier_name": "Apex Components",
        "quantity": 350,
        "unit_cost": 12.5,
        "expected_delivery_date": "2026-01-15",
        "notes": "Expedite",
    }
    payload.update(overrides)
    return payload


class TestTasks:
    """Test suite for /api/tasks."""

    def test_list_starts_empty(self, client):
        response = client.get("/api/tasks")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_task(self, client):
        response = client.post("/api/tasks", json={"title": "  Count stock  ", "priority": "high", "dueDate": "2026-01-10"})
        assert response.status_code == 201
        task = response.json()
        assert task["title"] == "Count stock"
        assert task["priority"] == "high"
        assert task["dueDate"] == "2026-01-10"
        assert task["status"] == "pending"
        # Must not collide with the client's numeric mock task ids
        assert task["id"].startswith("task-")

    def test_list_is_newest_first(self, client):
        first = client.post("/api/tasks", json={"title": "First", "dueDate": "2026-01-10"}).json()
        second = client.post("/api/tasks", json={"title": "Second", "dueDate": "2026-01-11"}).json()
        ids = [t["id"] for t in client.get("/api/tasks").json()]
        assert ids == [second["id"], first["id"]]

    def test_priority_defaults_to_medium(self, client):
        task = client.post("/api/tasks", json={"title": "x", "dueDate": "2026-01-10"}).json()
        assert task["priority"] == "medium"

    @pytest.mark.parametrize("body", [
        {"title": "", "dueDate": "2026-01-10"},
        {"title": "x", "dueDate": "not-a-date"},
        {"title": "x", "dueDate": "2026-01-10", "priority": "urgent"},
        {"dueDate": "2026-01-10"},
    ])
    def test_create_rejects_invalid_input(self, client, body):
        assert client.post("/api/tasks", json=body).status_code == 422

    def test_toggle_task(self, client):
        task = client.post("/api/tasks", json={"title": "x", "dueDate": "2026-01-10"}).json()
        response = client.patch(f"/api/tasks/{task['id']}")
        assert response.status_code == 200
        assert response.json()["status"] == "completed"
        assert client.patch(f"/api/tasks/{task['id']}").json()["status"] == "pending"

    def test_delete_task(self, client):
        task = client.post("/api/tasks", json={"title": "x", "dueDate": "2026-01-10"}).json()
        assert client.delete(f"/api/tasks/{task['id']}").status_code == 204
        assert client.get("/api/tasks").json() == []

    def test_unknown_task_returns_404(self, client):
        assert client.patch("/api/tasks/task-999").status_code == 404
        assert client.delete("/api/tasks/task-999").status_code == 404


class TestPurchaseOrders:
    """Test suite for purchase order endpoints."""

    def test_create_purchase_order(self, client):
        response = client.post("/api/purchase-orders", json=_po_payload())
        assert response.status_code == 201
        po = response.json()
        assert po["id"] == "PO-0001"
        assert po["status"] == "Pending"
        assert po["supplier_name"] == "Apex Components"
        assert po["expected_delivery_date"] == "2026-01-15"
        assert po["notes"] == "Expedite"

    def test_backlog_reports_purchase_order(self, client):
        backlog_id = main.backlog_items[0]["id"]
        before = next(b for b in client.get("/api/backlog").json() if b["id"] == backlog_id)
        assert before["has_purchase_order"] is False
        assert before["purchase_order_id"] is None

        po = client.post("/api/purchase-orders", json=_po_payload()).json()

        after = next(b for b in client.get("/api/backlog").json() if b["id"] == backlog_id)
        assert after["has_purchase_order"] is True
        assert after["purchase_order_id"] == po["id"]

    def test_get_purchase_order_for_backlog(self, client):
        po = client.post("/api/purchase-orders", json=_po_payload()).json()
        response = client.get(f"/api/backlog/{po['backlog_item_id']}/purchase-order")
        assert response.status_code == 200
        assert response.json() == po

    def test_get_purchase_order_for_backlog_without_one_returns_404(self, client):
        backlog_id = main.backlog_items[0]["id"]
        assert client.get(f"/api/backlog/{backlog_id}/purchase-order").status_code == 404

    def test_list_purchase_orders(self, client):
        client.post("/api/purchase-orders", json=_po_payload())
        assert len(client.get("/api/purchase-orders").json()) == 1

    def test_unknown_backlog_item_returns_404(self, client):
        response = client.post("/api/purchase-orders", json=_po_payload(backlog_item_id="nope"))
        assert response.status_code == 404

    def test_second_purchase_order_for_same_item_returns_409(self, client):
        client.post("/api/purchase-orders", json=_po_payload())
        assert client.post("/api/purchase-orders", json=_po_payload()).status_code == 409

    @pytest.mark.parametrize("override", [
        {"quantity": 0},
        {"unit_cost": -1},
        {"supplier_name": ""},
        {"expected_delivery_date": "15/01/2026"},
    ])
    def test_create_rejects_invalid_input(self, client, override):
        assert client.post("/api/purchase-orders", json=_po_payload(**override)).status_code == 422
