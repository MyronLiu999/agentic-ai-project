"""Seed-time snapshot for final-project checks; never used by the agent."""
import json

from harness.paths import state_dir
from sandbox import db

TABLES = ("distributors", "products", "margins", "orders", "requests", "reports", "pending", "charts",
          "email_packages", "delivery_receipts")
SNAPSHOT = "launch-baseline.json"


def snapshot():
    with db.connect() as conn:
        data = {table: [dict(row) for row in conn.execute(f"SELECT * FROM {table} ORDER BY rowid")]
                for table in TABLES}
    (state_dir() / SNAPSHOT).write_text(json.dumps(data, sort_keys=True), encoding="utf-8")
