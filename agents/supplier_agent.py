import logging
from typing import Any

from database.repository import repo
from slack.events import slack_auth
from slack.slack_app import (
    CHANNEL_ADMIN_APPROVALS,
    CHANNEL_INVENTORY_ALERTS,
    CHANNEL_PURCHASE_ORDERS,
    CHANNEL_SUPPLIER_UPDATES,
    slack_service,
)

from tools.notification_tools import (
    format_adjusted_quantity_confirmation_blocks,
    format_availability_admin_notify_blocks,
    format_dispatch_action_blocks,
    format_goods_receipt_blocks,
    format_out_of_stock_alert_blocks,
)
from tools.supplier_tools import (
    process_supplier_decision,
    process_supplier_dispatch,
)

logger = logging.getLogger("smart_grocery.agents.supplier")


class SupplierAgent:
    """
    Supplier Agent:
    - Receives purchase requests.
    - Allows Wholesaler to confirm availability or Out of Stock.
    - Allows Wholesaler to confirm dispatch.
    - Sends supplier status updates to Admin.
    - If unavailable, reports Out of Stock to Admin and lists alternative suppliers.
    """

    def __init__(self):
        self.name = "Supplier Agent"

    def handle_stock_confirmation(
        self,
        po_id: str,
        is_available: bool,
        user_id: str = "U_SUPPLIER_DEMO",
        available_quantity: float | None = None,
    ) -> dict[str, Any]:
        if not slack_auth.is_authorized_supplier(user_id):
            return {
                "success": False,
                "error": "UNAUTHORIZED",
                "message": f"User {user_id} is not an authorized supplier.",
            }

        res = process_supplier_decision(
            po_id, is_available, available_quantity=available_quantity
        )
        if not res["success"]:
            return res

        po = res["po"]
        status_str = res["status"]
        adjusted_qty = res.get("adjusted_quantity")

        if status_str == "AVAILABLE":
            # Send dispatch action prompt to supplier channel
            dispatch_blocks = format_dispatch_action_blocks(po)
            slack_service.post_message(
                channel=CHANNEL_SUPPLIER_UPDATES,
                text=dispatch_blocks["text"],
                blocks=dispatch_blocks["blocks"],
            )
            slack_service.post_message(
                channel=CHANNEL_SUPPLIER_UPDATES,
                text=f"✅ Wholesaler *{po['supplier_name']}* confirmed availability for PO `{po_id}` ({po['product_name']}). Awaiting dispatch.",
            )
            # Admin Slack notification on AVAILABLE outcome
            slack_service.post_message(
                channel=CHANNEL_ADMIN_APPROVALS,
                **format_availability_admin_notify_blocks(po, True, adjusted_qty),
            )
            logger.info(f"[{self.name}] Supplier confirmed AVAILABLE for PO {po_id}")
        elif status_str == "PARTIAL_STOCK":
            # Prompt Admin to confirm the supplier-adjusted quantity
            adj_blocks = format_adjusted_quantity_confirmation_blocks(
                po, float(po["quantity"]), float(adjusted_qty)
            )
            slack_service.post_message(
                channel=CHANNEL_ADMIN_APPROVALS,
                text=adj_blocks["text"],
                blocks=adj_blocks["blocks"],
            )
            slack_service.post_message(
                channel=CHANNEL_SUPPLIER_UPDATES,
                text=f"⚠️ Wholesaler *{po['supplier_name']}* reported partial availability for PO `{po_id}` ({po['product_name']}). Adjusted qty {adjusted_qty} awaits Admin confirmation.",
            )
            logger.warning(
                f"[{self.name}] Supplier reported PARTIAL_STOCK for PO {po_id} ({adjusted_qty})."
            )
        else:
            # Report Out of Stock to Admin
            alternatives = res.get("alternatives", [])
            oos_blocks = format_out_of_stock_alert_blocks(po, alternatives)
            slack_service.post_message(
                channel=CHANNEL_INVENTORY_ALERTS,
                text=oos_blocks["text"],
                blocks=oos_blocks["blocks"],
            )
            slack_service.post_message(
                channel=CHANNEL_ADMIN_APPROVALS,
                **format_availability_admin_notify_blocks(po, False),
            )
            logger.warning(
                f"[{self.name}] Supplier reported OUT_OF_STOCK for PO {po_id}. Admin notified of {len(alternatives)} alternatives."
            )

        return res

    def handle_dispatch(
        self, po_id: str, user_id: str = "U_SUPPLIER_DEMO"
    ) -> dict[str, Any]:
        """
        Wholesaler confirms dispatch.
        Business Rule: Stock does NOT increase at dispatch time!
        """
        if not slack_auth.is_authorized_supplier(user_id):
            return {
                "success": False,
                "error": "UNAUTHORIZED",
                "message": f"User {user_id} is not an authorized supplier.",
            }

        res = process_supplier_dispatch(po_id)
        if not res["success"]:
            return res

        po = res["po"]

        # Notify Admin in supplier-updates and request physical goods receipt confirmation
        slack_service.post_message(
            channel=CHANNEL_SUPPLIER_UPDATES,
            text=f"🚚 *Consignment Dispatched:* PO `{po_id}` ({po['quantity']} {po['unit']} of {po['product_name']}) has left the wholesaler warehouse.",
        )

        receipt_blocks = format_goods_receipt_blocks(po)
        slack_service.post_message(
            channel=CHANNEL_ADMIN_APPROVALS,
            text=receipt_blocks["text"],
            blocks=receipt_blocks["blocks"],
        )

        logger.info(
            f"[{self.name}] Dispatched PO {po_id}. Goods in transit; stock unchanged."
        )
        return res

    def reassign_supplier(self, po_id: str, new_supplier_id: int) -> dict[str, Any]:
        """
        Reassigns an out-of-stock PO to an alternative supplier.
        """
        success = repo.assign_new_supplier_to_order(po_id, new_supplier_id)
        if not success:
            return {"success": False, "message": "Failed to reassign supplier."}

        po = repo.get_purchase_order(po_id)
        # Notify new supplier
        from tools.notification_tools import format_supplier_po_blocks

        payload = format_supplier_po_blocks(po)
        slack_service.post_message(
            channel=CHANNEL_PURCHASE_ORDERS,
            text=payload["text"],
            blocks=payload["blocks"],
        )
        return {
            "success": True,
            "po": po,
            "message": f"Reassigned PO {po_id} to {po['supplier_name']}.",
        }


supplier_agent = SupplierAgent()
