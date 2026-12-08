"""Seed-time snapshot for final-project checks; never used by the agent."""
import json
import hashlib
from pathlib import Path

from harness.paths import state_dir
from sandbox import db

TABLES = ("distributors", "products", "margins", "orders", "requests", "reports", "pending", "charts",
          "email_packages", "delivery_receipts")
SNAPSHOT = "launch-baseline.json"


def upload_fingerprints(root):
    root = Path(root)
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted((root / "uploads").rglob("*")) if p.is_file()}


def snapshot():
    with db.connect() as conn:
        data = {table: [dict(row) for row in conn.execute(f"SELECT * FROM {table} ORDER BY rowid")]
                for table in TABLES}
    data["_uploads"] = upload_fingerprints(state_dir())
    (state_dir() / SNAPSHOT).write_text(json.dumps(data, sort_keys=True), encoding="utf-8")
