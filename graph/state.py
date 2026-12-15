from typing import Any, TypedDict


class GroceryInventoryState(TypedDict, total=False):
    # Product Information
    product_name: str
    product_id: int | None
    category: str | None
    current_stock: float | None
    minimum_stock: float | None
    unit: str | None

    # Inventory Analysis
    stock_status: str | None  # "SUFFICIENT", "LOW_STOCK", "OUT_OF_STOCK", "NOT_FOUND"
    reorder_plan: dict[str, Any] | None
    alert_sent: bool

    # Procurement & Purchase Order
    po_id: str | None
    supplier_id: int | None
    supplier_name: str | None
    order_quantity: float | None

    # Human-in-the-loop: Admin Approval
    approval_status: str | None  # "APPROVED", "REJECTED", "PENDING"
    admin_id: str | None
    approval_timestamp: str | None

    # Supplier Interaction
    supplier_availability: str | None  # "AVAILABLE", "OUT_OF_STOCK"
    dispatch_status: str | None  # "PENDING", "DISPATCHED"
    alternative_suppliers: list[dict[str, Any]] | None

    # Receiving & Restocking
    goods_received: bool
    received_quantity: float | None
    received_by: str | None
    inventory_updated: bool
    updated_stock: float | None

    # Orchestration & Audit
    current_step: str
    workflow_complete: bool
    messages: list[str]
    audit_trail: list[dict[str, Any]]
    error: str | None
