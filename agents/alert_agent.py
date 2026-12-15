import logging
from typing import Any

from services.email_service import email_service
from slack.slack_app import CHANNEL_INVENTORY_ALERTS, slack_service
from tools.notification_tools import format_low_stock_alert_blocks

logger = logging.getLogger("smart_grocery.agents.alert")


class AlertAgent:
    """
    Alert Agent:
    - Sends Slack notifications to Admin in #inventory-alerts.
    - Includes product name, current stock, minimum stock, and suggested reorder quantity.
    """

    def __init__(self):
        self.name = "Alert Agent"

    def send_low_stock_alert(
        self, product: dict[str, Any], reorder_plan: dict[str, Any]
    ) -> dict[str, Any]:
        payload = format_low_stock_alert_blocks(product, reorder_plan)
        res = slack_service.post_message(
            channel=CHANNEL_INVENTORY_ALERTS,
            text=payload["text"],
            blocks=payload["blocks"],
        )
        email_sent = email_service.notify_low_stock_to_admin(product, reorder_plan)
        logger.info(
            f"[{self.name}] Sent low stock alert for {product.get('name') or product.get('product_name')} to #{CHANNEL_INVENTORY_ALERTS}"
        )
        return {
            "success": True,
            "email_sent": email_sent,
            "channel": CHANNEL_INVENTORY_ALERTS,
            "message": payload["text"],
            "blocks": payload["blocks"],
        }


alert_agent = AlertAgent()
