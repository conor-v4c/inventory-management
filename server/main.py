from datetime import date, datetime, timedelta
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Literal, Optional
from pydantic import BaseModel, Field
from mock_data import inventory_items, orders, demand_forecasts, backlog_items, spending_summary, monthly_spending, category_spending, recent_transactions, purchase_orders

app = FastAPI(title="Factory Inventory Management System")

# Quarter mapping for date filtering
QUARTER_MAP = {
    'Q1-2025': ['2025-01', '2025-02', '2025-03'],
    'Q2-2025': ['2025-04', '2025-05', '2025-06'],
    'Q3-2025': ['2025-07', '2025-08', '2025-09'],
    'Q4-2025': ['2025-10', '2025-11', '2025-12']
}

def filter_by_month(items: list, month: Optional[str]) -> list:
    """Filter items by month/quarter based on order_date field"""
    if not month or month == 'all':
        return items

    if month.startswith('Q'):
        # Handle quarters
        if month in QUARTER_MAP:
            months = QUARTER_MAP[month]
            return [item for item in items if any(m in item.get('order_date', '') for m in months)]
    else:
        # Direct month match
        return [item for item in items if month in item.get('order_date', '')]

    return items

def apply_filters(items: list, warehouse: Optional[str] = None, category: Optional[str] = None,
                 status: Optional[str] = None) -> list:
    """Apply common filters to a list of items"""
    filtered = items

    if warehouse and warehouse != 'all':
        filtered = [item for item in filtered if item.get('warehouse') == warehouse]

    if category and category != 'all':
        filtered = [item for item in filtered if item.get('category', '').lower() == category.lower()]

    if status and status != 'all':
        filtered = [item for item in filtered if item.get('status', '').lower() == status.lower()]

    return filtered

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Data models
class InventoryItem(BaseModel):
    id: str
    sku: str
    name: str
    category: str
    warehouse: str
    quantity_on_hand: int
    reorder_point: int
    unit_cost: float
    location: str
    last_updated: str

class Order(BaseModel):
    id: str
    order_number: str
    customer: str
    items: List[dict]
    status: str
    order_date: str
    expected_delivery: str
    total_value: float
    actual_delivery: Optional[str] = None
    warehouse: Optional[str] = None
    category: Optional[str] = None

class DemandForecast(BaseModel):
    id: str
    item_sku: str
    item_name: str
    current_demand: int
    forecasted_demand: int
    trend: str
    period: str
    unit_cost: float
    lead_time_days: int

class RestockLine(BaseModel):
    sku: str
    name: str
    trend: str
    forecasted_demand: int
    quantity: int
    unit_cost: float
    line_total: float
    lead_time_days: int

class RestockRecommendation(BaseModel):
    budget: float
    max_budget: float
    total_cost: float
    remaining_budget: float
    lines: List[RestockLine]

class RestockOrderLineRequest(BaseModel):
    sku: str
    quantity: int

class CreateRestockOrderRequest(BaseModel):
    budget: float = Field(ge=0)
    lines: List[RestockOrderLineRequest]

class RestockOrder(BaseModel):
    id: str
    order_number: str
    status: str
    budget: float
    total_cost: float
    lines: List[RestockLine]
    created_date: str
    lead_time_days: int
    expected_delivery: str

class BacklogItem(BaseModel):
    id: str
    order_id: str
    item_sku: str
    item_name: str
    quantity_needed: int
    quantity_available: int
    days_delayed: int
    priority: str
    has_purchase_order: Optional[bool] = False
    # The Dashboard keys its "Create PO" / "View PO" button off this id, so it
    # must be returned here for the button state to survive a page reload.
    purchase_order_id: Optional[str] = None

class PurchaseOrder(BaseModel):
    id: str
    backlog_item_id: str
    supplier_name: str
    quantity: int
    unit_cost: float
    expected_delivery_date: str
    status: str
    created_date: str
    notes: Optional[str] = None

class CreatePurchaseOrderRequest(BaseModel):
    backlog_item_id: str
    supplier_name: str = Field(min_length=1)
    quantity: int = Field(gt=0)
    unit_cost: float = Field(ge=0)
    expected_delivery_date: date
    notes: Optional[str] = None

# Task field names are camelCase (dueDate) to match the mock tasks the client
# already holds in useAuth, so both kinds render through the same TasksModal.
class Task(BaseModel):
    id: str
    title: str
    priority: Literal['low', 'medium', 'high']
    dueDate: str
    status: Literal['pending', 'completed']

class CreateTaskRequest(BaseModel):
    title: str = Field(min_length=1)
    priority: Literal['low', 'medium', 'high'] = 'medium'
    dueDate: date

# API endpoints
@app.get("/")
def root():
    return {"message": "Factory Inventory Management System API", "version": "1.0.0"}

@app.get("/api/inventory", response_model=List[InventoryItem])
def get_inventory(
    warehouse: Optional[str] = None,
    category: Optional[str] = None
):
    """Get all inventory items with optional filtering"""
    return apply_filters(inventory_items, warehouse, category)

@app.get("/api/inventory/{item_id}", response_model=InventoryItem)
def get_inventory_item(item_id: str):
    """Get a specific inventory item"""
    item = next((item for item in inventory_items if item["id"] == item_id), None)
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    return item

@app.get("/api/orders", response_model=List[Order])
def get_orders(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get all orders with optional filtering"""
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)
    return filtered_orders

@app.get("/api/orders/{order_id}", response_model=Order)
def get_order(order_id: str):
    """Get a specific order"""
    order = next((order for order in orders if order["id"] == order_id), None)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    return order

@app.get("/api/demand", response_model=List[DemandForecast])
def get_demand_forecasts():
    """Get demand forecasts"""
    return demand_forecasts

@app.get("/api/backlog", response_model=List[BacklogItem])
def get_backlog():
    """Get backlog items with purchase order status"""
    # Add has_purchase_order flag to each backlog item
    result = []
    for item in backlog_items:
        item_dict = dict(item)
        # Check if this backlog item has a purchase order
        po = find_purchase_order_for_backlog(item["id"])
        item_dict["has_purchase_order"] = po is not None
        item_dict["purchase_order_id"] = po["id"] if po else None
        result.append(item_dict)
    return result

def find_purchase_order_for_backlog(backlog_item_id: str) -> Optional[dict]:
    """Return the purchase order raised for a backlog item, if any."""
    return next((po for po in purchase_orders if po["backlog_item_id"] == backlog_item_id), None)

@app.get("/api/purchase-orders", response_model=List[PurchaseOrder])
def get_purchase_orders():
    """Get all purchase orders."""
    return purchase_orders

@app.get("/api/backlog/{backlog_item_id}/purchase-order", response_model=PurchaseOrder)
def get_purchase_order_for_backlog(backlog_item_id: str):
    """Get the purchase order raised for a backlog item."""
    po = find_purchase_order_for_backlog(backlog_item_id)
    if not po:
        raise HTTPException(status_code=404, detail=f"No purchase order for backlog item {backlog_item_id}")
    return po

@app.post("/api/purchase-orders", response_model=PurchaseOrder, status_code=201)
def create_purchase_order(request: CreatePurchaseOrderRequest):
    """Raise a purchase order against a backlog (shortage) item."""
    if not any(b["id"] == request.backlog_item_id for b in backlog_items):
        raise HTTPException(status_code=404, detail=f"Backlog item {request.backlog_item_id} not found")
    # One PO per shortage: the Dashboard shows a single Create/View PO button per row.
    if find_purchase_order_for_backlog(request.backlog_item_id):
        raise HTTPException(status_code=409, detail=f"Backlog item {request.backlog_item_id} already has a purchase order")

    created = datetime.now().replace(microsecond=0)
    po = {
        "id": f"PO-{len(purchase_orders) + 1:04d}",
        "backlog_item_id": request.backlog_item_id,
        "supplier_name": request.supplier_name.strip(),
        "quantity": request.quantity,
        "unit_cost": request.unit_cost,
        "expected_delivery_date": request.expected_delivery_date.isoformat(),
        "status": "Pending",
        "created_date": created.isoformat(),
        "notes": request.notes,
    }
    purchase_orders.append(po)
    return po

# Tasks created through the API. In-memory only, like the rest of the mock data.
tasks: List[dict] = []
_task_seq = 0

def _find_task(task_id: str) -> dict:
    task = next((t for t in tasks if t["id"] == task_id), None)
    if not task:
        raise HTTPException(status_code=404, detail=f"Task {task_id} not found")
    return task

@app.get("/api/tasks", response_model=List[Task])
def get_tasks():
    """Get API-created tasks, newest first."""
    return tasks

@app.post("/api/tasks", response_model=Task, status_code=201)
def create_task(request: CreateTaskRequest):
    """Create a task."""
    global _task_seq
    _task_seq += 1
    # String ids prefixed "task-" so they can never collide with the client's
    # numeric mock task ids, which App.vue uses to decide where a task lives.
    task = {
        "id": f"task-{_task_seq}",
        "title": request.title.strip(),
        "priority": request.priority,
        "dueDate": request.dueDate.isoformat(),
        "status": "pending",
    }
    tasks.insert(0, task)
    return task

@app.patch("/api/tasks/{task_id}", response_model=Task)
def toggle_task(task_id: str):
    """Toggle a task between pending and completed."""
    task = _find_task(task_id)
    task["status"] = "completed" if task["status"] == "pending" else "pending"
    return task

@app.delete("/api/tasks/{task_id}", status_code=204)
def delete_task(task_id: str):
    """Delete a task."""
    tasks.remove(_find_task(task_id))

@app.get("/api/dashboard/summary")
def get_dashboard_summary(
    warehouse: Optional[str] = None,
    category: Optional[str] = None,
    status: Optional[str] = None,
    month: Optional[str] = None
):
    """Get summary statistics for dashboard with optional filtering"""
    # Filter inventory
    filtered_inventory = apply_filters(inventory_items, warehouse, category)

    # Filter orders
    filtered_orders = apply_filters(orders, warehouse, category, status)
    filtered_orders = filter_by_month(filtered_orders, month)

    total_inventory_value = sum(item["quantity_on_hand"] * item["unit_cost"] for item in filtered_inventory)
    low_stock_items = len([item for item in filtered_inventory if item["quantity_on_hand"] <= item["reorder_point"]])
    pending_orders = len([order for order in filtered_orders if order["status"] in ["Processing", "Backordered"]])
    total_backlog_items = len(backlog_items)

    return {
        "total_inventory_value": round(total_inventory_value, 2),
        "low_stock_items": low_stock_items,
        "pending_orders": pending_orders,
        "total_backlog_items": total_backlog_items,
        "total_orders_value": sum(order["total_value"] for order in filtered_orders)
    }

@app.get("/api/spending/summary")
def get_spending_summary():
    """Get spending summary statistics"""
    return spending_summary

@app.get("/api/spending/monthly")
def get_monthly_spending():
    """Get monthly spending breakdown"""
    return monthly_spending

@app.get("/api/spending/categories")
def get_category_spending():
    """Get spending by category"""
    return category_spending

@app.get("/api/spending/transactions")
def get_recent_transactions():
    """Get recent transactions"""
    return recent_transactions

@app.get("/api/reports/quarterly")
def get_quarterly_reports():
    """Get quarterly performance reports"""
    # Calculate quarterly statistics from orders
    quarters = {}

    for order in orders:
        order_date = order.get('order_date', '')
        # Determine quarter
        if '2025-01' in order_date or '2025-02' in order_date or '2025-03' in order_date:
            quarter = 'Q1-2025'
        elif '2025-04' in order_date or '2025-05' in order_date or '2025-06' in order_date:
            quarter = 'Q2-2025'
        elif '2025-07' in order_date or '2025-08' in order_date or '2025-09' in order_date:
            quarter = 'Q3-2025'
        elif '2025-10' in order_date or '2025-11' in order_date or '2025-12' in order_date:
            quarter = 'Q4-2025'
        else:
            continue

        if quarter not in quarters:
            quarters[quarter] = {
                'quarter': quarter,
                'total_orders': 0,
                'total_revenue': 0,
                'delivered_orders': 0,
                'avg_order_value': 0
            }

        quarters[quarter]['total_orders'] += 1
        quarters[quarter]['total_revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            quarters[quarter]['delivered_orders'] += 1

    # Calculate averages and fulfillment rate
    result = []
    for q, data in quarters.items():
        if data['total_orders'] > 0:
            data['avg_order_value'] = round(data['total_revenue'] / data['total_orders'], 2)
            data['fulfillment_rate'] = round((data['delivered_orders'] / data['total_orders']) * 100, 1)
        result.append(data)

    # Sort by quarter
    result.sort(key=lambda x: x['quarter'])
    return result

@app.get("/api/reports/monthly-trends")
def get_monthly_trends():
    """Get month-over-month trends"""
    months = {}

    for order in orders:
        order_date = order.get('order_date', '')
        if not order_date:
            continue

        # Extract month (format: YYYY-MM-DD)
        month = order_date[:7]  # Gets YYYY-MM

        if month not in months:
            months[month] = {
                'month': month,
                'order_count': 0,
                'revenue': 0,
                'delivered_count': 0
            }

        months[month]['order_count'] += 1
        months[month]['revenue'] += order.get('total_value', 0)
        if order.get('status') == 'Delivered':
            months[month]['delivered_count'] += 1

    # Convert to list and sort
    result = list(months.values())
    result.sort(key=lambda x: x['month'])
    return result

# ---------------------------------------------------------------------------
# Restocking
# ---------------------------------------------------------------------------

# Submitted restock orders live in memory only (lost on restart), matching the
# rest of this demo's no-database design.
restock_orders: List[dict] = []

# Rank used to order recommendations: growing demand is restocked first,
# shrinking demand last.
TREND_PRIORITY = {'increasing': 0, 'stable': 1, 'decreasing': 2}

def _round_money(value: float) -> float:
    return round(value + 1e-9, 2)

def _restock_priority(forecast: dict) -> tuple:
    """Sort key: trend rank first, then highest forecast growth % within a trend."""
    current = forecast['current_demand']
    # Guard against divide-by-zero for items with no current demand; treat any
    # forecast on a zero base as maximal growth.
    growth = (forecast['forecasted_demand'] - current) / current if current else float('inf')
    return (TREND_PRIORITY.get(forecast['trend'].lower(), len(TREND_PRIORITY)), -growth, forecast['item_sku'])

def _make_line(forecast: dict, quantity: int) -> dict:
    return {
        'sku': forecast['item_sku'],
        'name': forecast['item_name'],
        'trend': forecast['trend'],
        'forecasted_demand': forecast['forecasted_demand'],
        'quantity': quantity,
        'unit_cost': forecast['unit_cost'],
        'line_total': _round_money(quantity * forecast['unit_cost']),
        'lead_time_days': forecast['lead_time_days'],
    }

def restock_max_budget() -> float:
    """Cost of restocking every forecast item to its full forecasted demand."""
    return _round_money(sum(f['forecasted_demand'] * f['unit_cost'] for f in demand_forecasts))

def build_restock_recommendation(budget: float) -> dict:
    """Greedy budget allocation over demand forecasts.

    Walk items in priority order, buying each item's full forecasted demand while
    it fits. The first item that doesn't fully fit gets a partial quantity (as many
    whole units as the leftover budget buys), and allocation stops there, so lower
    priority items are never bought ahead of a higher priority one.
    """
    remaining = budget
    lines = []
    for forecast in sorted(demand_forecasts, key=_restock_priority):
        full_cost = forecast['forecasted_demand'] * forecast['unit_cost']
        if full_cost <= remaining + 1e-9:
            lines.append(_make_line(forecast, forecast['forecasted_demand']))
            remaining -= full_cost
            continue
        partial_qty = int((remaining + 1e-9) // forecast['unit_cost'])
        if partial_qty > 0:
            lines.append(_make_line(forecast, partial_qty))
            remaining -= partial_qty * forecast['unit_cost']
        break

    total = _round_money(sum(line['line_total'] for line in lines))
    return {
        'budget': _round_money(budget),
        'max_budget': restock_max_budget(),
        'total_cost': total,
        'remaining_budget': _round_money(budget - total),
        'lines': lines,
    }

@app.get("/api/restock/recommendations", response_model=RestockRecommendation)
def get_restock_recommendations(budget: Optional[float] = Query(default=None, ge=0)):
    """Recommend forecast items to restock within a budget (defaults to the max)."""
    return build_restock_recommendation(restock_max_budget() if budget is None else budget)

@app.get("/api/restock-orders", response_model=List[RestockOrder])
def get_restock_orders():
    """Get submitted restock orders, newest first."""
    return list(reversed(restock_orders))

@app.post("/api/restock-orders", response_model=RestockOrder, status_code=201)
def create_restock_order(request: CreateRestockOrderRequest):
    """Submit a restock order. Prices are taken from server data, never the client."""
    if not request.lines:
        raise HTTPException(status_code=400, detail="Order must contain at least one line")

    forecasts_by_sku = {f['item_sku']: f for f in demand_forecasts}
    seen = set()
    lines = []
    for line in request.lines:
        forecast = forecasts_by_sku.get(line.sku)
        if forecast is None:
            raise HTTPException(status_code=400, detail=f"Unknown SKU {line.sku}")
        if line.quantity <= 0:
            raise HTTPException(status_code=400, detail=f"Quantity for {line.sku} must be positive")
        if line.sku in seen:
            raise HTTPException(status_code=400, detail=f"Duplicate SKU {line.sku}")
        seen.add(line.sku)
        lines.append(_make_line(forecast, line.quantity))

    total = _round_money(sum(l['line_total'] for l in lines))
    if total > request.budget + 1e-9:
        raise HTTPException(status_code=400, detail=f"Order total {total} exceeds budget {request.budget}")

    created = datetime.now().replace(microsecond=0)
    # A single shipment can't arrive before its slowest item, so the order's lead
    # time is the longest lead time across its lines.
    lead_time = max(l['lead_time_days'] for l in lines)
    seq = len(restock_orders) + 1
    order = {
        'id': f"RST-{seq}",
        'order_number': f"RST-{created.year}-{seq:04d}",
        'status': 'Submitted',
        'budget': _round_money(request.budget),
        'total_cost': total,
        'lines': lines,
        'created_date': created.isoformat(),
        'lead_time_days': lead_time,
        'expected_delivery': (created + timedelta(days=lead_time)).isoformat(),
    }
    restock_orders.append(order)
    return order

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
