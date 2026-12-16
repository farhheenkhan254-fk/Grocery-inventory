
import os
from pathlib import Path

from sqlalchemy import create_engine, inspect, MetaData, select, func
from sqlalchemy.engine import make_url

from database.models import Base

BASE_DIR = Path(__file__).resolve().parent
SQLITE_PATH = BASE_DIR / "smart_grocery.db"

TABLE_ORDER = [
    "suppliers",
    "products",
    "purchase_orders",
    "approvals",
    "supplier_responses",
    "goods_receipts",
    "audit_logs",
]


def get_mysql_url():
    raw_url = os.environ.get("DATABASE_URL")

    if not raw_url:
        raise RuntimeError("DATABASE_URL environment variable is missing.")

    if raw_url.startswith("mysql://"):
        raw_url = raw_url.replace("mysql://", "mysql+pymysql://", 1)

    url = make_url(raw_url)

    if url.drivername != "mysql+pymysql":
        raise RuntimeError("Expected a mysql+pymysql database URL.")

    return url


def main():
    if not SQLITE_PATH.exists():
        raise FileNotFoundError(f"SQLite database not found: {SQLITE_PATH}")

    sqlite_engine = create_engine(
        f"sqlite:///{SQLITE_PATH.as_posix()}",
        connect_args={"check_same_thread": False},
    )

    mysql_engine = create_engine(
        get_mysql_url(),
        pool_pre_ping=True,
        connect_args={"connect_timeout": 15},
    )

    try:
        sqlite_inspector = inspect(sqlite_engine)
        mysql_inspector = inspect(mysql_engine)

        source_tables = set(sqlite_inspector.get_table_names())
        target_tables = mysql_inspector.get_table_names()

        missing_tables = set(TABLE_ORDER) - source_tables
        if missing_tables:
            raise RuntimeError(
                f"SQLite is missing expected tables: {sorted(missing_tables)}"
            )

        if target_tables:
            raise RuntimeError(
                "Migration stopped: Railway database is not empty. "
                f"Found tables: {target_tables}"
            )

        print("Creating Railway MySQL tables...")
        Base.metadata.create_all(bind=mysql_engine)

        source_metadata = MetaData()
        source_metadata.reflect(bind=sqlite_engine)

        print("\nCopying records:")

        with sqlite_engine.connect() as source_conn:
            with mysql_engine.begin() as target_conn:
                for table_name in TABLE_ORDER:
                    source_table = source_metadata.tables[table_name]
                    target_table = Base.metadata.tables[table_name]

                    rows = source_conn.execute(
                        select(source_table)
                    ).mappings().all()

                    if rows:
                        target_conn.execute(
                            target_table.insert(),
                            [dict(row) for row in rows],
                        )

                    print(f"{table_name}: {len(rows)} records copied")

        print("\nVerifying record counts:")

        success = True

        with sqlite_engine.connect() as source_conn:
            with mysql_engine.connect() as target_conn:
                for table_name in TABLE_ORDER:
                    source_table = source_metadata.tables[table_name]
                    target_table = Base.metadata.tables[table_name]

                    source_count = source_conn.execute(
                        select(func.count()).select_from(source_table)
                    ).scalar_one()

                    target_count = target_conn.execute(
                        select(func.count()).select_from(target_table)
                    ).scalar_one()

                    print(
                        f"{table_name}: SQLite={source_count}, "
                        f"MySQL={target_count}"
                    )

                    if source_count != target_count:
                        success = False

        if not success:
            raise RuntimeError("Verification failed: record counts do not match.")

        print("\nMIGRATION COMPLETED AND VERIFIED SUCCESSFULLY.")

    finally:
        sqlite_engine.dispose()
        mysql_engine.dispose()


if __name__ == "__main__":
    main()
