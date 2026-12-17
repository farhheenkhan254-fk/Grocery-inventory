
import json
from datetime import datetime
from pathlib import Path

import pandas as pd
from evidently import Report
from evidently.presets import DataDriftPreset

from database.connection import SessionLocal
from database.models import Product

BASE_DIR = Path(__file__).resolve().parent.parent
REPORT_DIR = BASE_DIR / "reports"
REFERENCE_FILE = REPORT_DIR / "reference_inventory.csv"

FEATURES = [
    "current_stock",
    "minimum_stock",
    "reorder_quantity",
]


def load_current_data():
    db = SessionLocal()
    try:
        products = db.query(Product).all()

        records = [
            {
                "product_id": p.id,
                "current_stock": p.current_stock,
                "minimum_stock": p.minimum_stock,
                "reorder_quantity": p.reorder_quantity,
            }
            for p in products
        ]
        return pd.DataFrame(records)
    finally:
        db.close()


def run_drift_report():
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

    current_data = load_current_data()

    if current_data.empty:
        print("No inventory data found.")
        return

    if not REFERENCE_FILE.exists():
        current_data.to_csv(REFERENCE_FILE, index=False)
        print("Reference snapshot created:", REFERENCE_FILE)
        print("Run this script again after inventory data changes.")
        return

    reference_data = pd.read_csv(REFERENCE_FILE)

    report = Report([DataDriftPreset()])
    snapshot = report.run(
        reference_data=reference_data[FEATURES],
        current_data=current_data[FEATURES],
    )

    report_path = REPORT_DIR / "inventory_data_drift.html"
    snapshot.save_html(str(report_path))

    print("Drift report generated:", report_path)
    print("Reference rows:", len(reference_data))
    print("Current rows:", len(current_data))
    print("Generated at:", datetime.now().isoformat())


if __name__ == "__main__":
    run_drift_report()
