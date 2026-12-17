
import logging
from pathlib import Path

import pandas as pd
from evidently import Report
from evidently.presets import DataSummaryPreset

from database.connection import SessionLocal
from database.models import Product

logger = logging.getLogger("smart_grocery.monitoring")

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REPORT_DIR = PROJECT_ROOT / "reports"


def run_inventory_quality_report():
    """Read inventory data and generate an Evidently HTML report."""

    db = SessionLocal()

    try:
        products = db.query(Product).all()

        if not products:
            print("No products found in database.")
            return

        records = [
            {
                "product_id": product.id,
                "product_name": product.name,
                "category": product.category,
                "current_stock": product.current_stock,
                "minimum_stock": product.minimum_stock,
                "reorder_quantity": product.reorder_quantity,
                "unit": product.unit,
                "is_low_stock": (
                    product.current_stock <= product.minimum_stock
                ),
            }
            for product in products
        ]

        df = pd.DataFrame(records)

    finally:
        db.close()

    print("Products loaded:", len(df))
    print("DataFrame shape:", df.shape)

    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    report = Report([
        DataSummaryPreset()
    ])

    snapshot = report.run(
        current_data=df,
        name="Smart-Grocery-Inventory-Quality"
    )

    report_path = REPORT_DIR / "inventory_data_quality.html"

    snapshot.save_html(str(report_path))

    print("\nEvidently report generated successfully!")
    print("Report location:", report_path)
    print("Total products monitored:", len(df))


if __name__ == "__main__":
    run_inventory_quality_report()
