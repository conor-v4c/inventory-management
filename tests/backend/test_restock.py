"""
Tests for restocking API endpoints (recommendations and restock orders).
"""
from datetime import datetime

import pytest

import main


@pytest.fixture(autouse=True)
def clear_restock_orders():
    """Restock orders are module-level in-memory state; isolate each test."""
    main.restock_orders.clear()
    yield
    main.restock_orders.clear()


class TestRestockRecommendations:
    """Test suite for GET /api/restock/recommendations."""

    def test_default_budget_is_max(self, client):
        """Without a budget, every item is recommended at full forecasted demand."""
        response = client.get("/api/restock/recommendations")
        assert response.status_code == 200

        data = response.json()
        assert data["budget"] == data["max_budget"]
        assert data["total_cost"] == pytest.approx(data["max_budget"], abs=0.01)
        assert len(data["lines"]) == len(main.demand_forecasts)
        for line in data["lines"]:
            assert line["quantity"] == line["forecasted_demand"]

    def test_zero_budget_returns_no_lines(self, client):
        """A zero budget recommends nothing."""
        response = client.get("/api/restock/recommendations?budget=0")
        assert response.status_code == 200

        data = response.json()
        assert data["lines"] == []
        assert data["total_cost"] == 0
        assert data["remaining_budget"] == 0

    def test_negative_budget_rejected(self, client):
        """Negative budgets fail validation."""
        response = client.get("/api/restock/recommendations?budget=-1")
        assert response.status_code == 422

    def test_total_never_exceeds_budget(self, client):
        """Recommendations stay within budget across a range of budgets."""
        for budget in [1, 500, 5000, 25000, 50000, 75000]:
            data = client.get(f"/api/restock/recommendations?budget={budget}").json()
            assert data["total_cost"] <= budget + 0.01
            assert data["remaining_budget"] == pytest.approx(budget - data["total_cost"], abs=0.01)

    def test_increasing_trend_prioritized(self, client):
        """Lines are ordered increasing, then stable, then decreasing."""
        data = client.get("/api/restock/recommendations").json()
        rank = {"increasing": 0, "stable": 1, "decreasing": 2}
        ranks = [rank[line["trend"]] for line in data["lines"]]
        assert ranks == sorted(ranks)

    def test_partial_last_line(self, client):
        """A budget between full lines buys a partial quantity of the next item."""
        full = client.get("/api/restock/recommendations").json()["lines"]
        first = full[0]
        # Enough for the first line plus 3 units of the second.
        budget = first["line_total"] + 3 * full[1]["unit_cost"]

        data = client.get(f"/api/restock/recommendations?budget={budget}").json()
        assert len(data["lines"]) == 2
        assert data["lines"][0]["quantity"] == first["forecasted_demand"]
        assert data["lines"][1]["quantity"] == 3

    def test_line_structure(self, client):
        """Each line has the expected fields and a correct line total."""
        data = client.get("/api/restock/recommendations").json()
        for line in data["lines"]:
            for key in ["sku", "name", "trend", "forecasted_demand", "quantity",
                        "unit_cost", "line_total", "lead_time_days"]:
                assert key in line
            assert line["line_total"] == pytest.approx(line["quantity"] * line["unit_cost"], abs=0.01)


class TestRestockOrders:
    """Test suite for /api/restock-orders."""

    def test_list_empty_initially(self, client):
        """No orders exist before one is submitted."""
        response = client.get("/api/restock-orders")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_and_list_order(self, client):
        """A submitted order is returned by the list endpoint."""
        payload = {"budget": 10000, "lines": [{"sku": "FLT-405", "quantity": 100}]}
        response = client.post("/api/restock-orders", json=payload)
        assert response.status_code == 201

        order = response.json()
        assert order["status"] == "Submitted"
        assert order["order_number"].startswith("RST-")
        assert order["total_cost"] == pytest.approx(100 * 12.80, abs=0.01)

        listed = client.get("/api/restock-orders").json()
        assert len(listed) == 1
        assert listed[0]["id"] == order["id"]

    def test_orders_listed_newest_first(self, client):
        """The list endpoint returns the most recent order first."""
        for qty in (1, 2):
            client.post("/api/restock-orders", json={"budget": 10000, "lines": [{"sku": "GSK-203", "quantity": qty}]})
        listed = client.get("/api/restock-orders").json()
        assert [o["lines"][0]["quantity"] for o in listed] == [2, 1]

    def test_prices_come_from_server(self, client):
        """Client-sent extra fields like unit_cost are ignored; server pricing is used."""
        payload = {"budget": 10000, "lines": [{"sku": "PSU-501", "quantity": 10, "unit_cost": 0.01}]}
        order = client.post("/api/restock-orders", json=payload).json()
        assert order["lines"][0]["unit_cost"] == 18.99
        assert order["total_cost"] == pytest.approx(189.90, abs=0.01)

    def test_lead_time_is_longest_line(self, client):
        """Order lead time is the max line lead time, and expected delivery follows it."""
        payload = {"budget": 100000, "lines": [
            {"sku": "FLT-405", "quantity": 1},   # 5 days
            {"sku": "MTR-304", "quantity": 1},   # 21 days
        ]}
        order = client.post("/api/restock-orders", json=payload).json()
        assert order["lead_time_days"] == 21

        created = datetime.fromisoformat(order["created_date"])
        expected = datetime.fromisoformat(order["expected_delivery"])
        assert (expected - created).days == 21

    @pytest.mark.parametrize("payload, reason", [
        ({"budget": 1000, "lines": []}, "empty"),
        ({"budget": 1000, "lines": [{"sku": "NOPE-000", "quantity": 1}]}, "unknown sku"),
        ({"budget": 1000, "lines": [{"sku": "FLT-405", "quantity": 0}]}, "zero quantity"),
        ({"budget": 1000, "lines": [{"sku": "FLT-405", "quantity": 1}, {"sku": "FLT-405", "quantity": 2}]}, "duplicate"),
        ({"budget": 10, "lines": [{"sku": "MTR-304", "quantity": 1}]}, "over budget"),
    ])
    def test_invalid_orders_rejected(self, client, payload, reason):
        """Invalid orders return 400 and are not stored."""
        response = client.post("/api/restock-orders", json=payload)
        assert response.status_code == 400, reason
        assert "detail" in response.json()
        assert client.get("/api/restock-orders").json() == []

    def test_negative_budget_rejected(self, client):
        """Negative budgets fail validation."""
        response = client.post("/api/restock-orders", json={"budget": -5, "lines": [{"sku": "FLT-405", "quantity": 1}]})
        assert response.status_code == 422
