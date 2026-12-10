"""Synthetic scenario inputs shared by the browser form and demo installer."""

from pathlib import Path
import re
import secrets
import sqlite3

import channel
from harness import ROOT
from sandbox import files, inbox, sales

DATA = ROOT / "demo-data"
CONTACTS = {
    "SYN-DIST-001": ("SYN Acme contact", "contact@acme.example"),
    "SYN-DIST-002": ("SYN Brightline contact", "contact@brightline.example"),
    "SYN-DIST-003": ("SYN Cedar contact", "contact@cedar.example"),
}
# filename, distributor, period, file units (None means invalid), operator instruction
CASES = [
    ("01_standard_q3.csv", "SYN-DIST-001", "2026Q3", 1085,
     "Prepare our quarterly report, revenue chart and a pending covering email."),
    ("02_comparison_q3.csv", "SYN-DIST-002", "2026Q3", 1140,
     "Compare Q3 against Q2. Save both quarters' revenue, the change and a chart, then draft an email."),
    ("03_german_semicolon_q3.csv", "SYN-DIST-003", "2026Q3", 1240,
     "Decode the semicolon file with German headers and decimal commas. Preserve file_total_units separately from database units; create a report, chart and pending email."),
    ("04_monthly_units_q3.csv", "SYN-DIST-001", "2026Q3", 965,
     "Sum July, August and September sell-out units across all products. Preserve the file total separately from orders; prepare a report, chart and pending email."),
    ("05_duplicate_zero_q3.csv", "SYN-DIST-002", "2026Q3", 825,
     "Prepare a quarterly report, chart and pending email. Aggregate duplicate SKU rows and preserve zero sell-out units and the uploaded total."),
    ("06_invalid_units_q3.csv", "SYN-DIST-003", "2026Q3", None,
     "The units column has unknown and missing values. Do not invent a file total. Explain the problem or draft a clarifying question for review."),
    ("07_empty_q3.csv", "SYN-DIST-003", "2026Q3", 0,
     "The attached file has headers but no observations. Explain that it is empty; do not interpret absent sell-out observations as zero database sales."),
    ("08_no_orders_q4.csv", "SYN-DIST-001", "2026Q4", 0,
     "Prepare a Q4 report and chart using the database. If there are no orders, state that explicitly and do not substitute Q3 sales."),
    ("09_out_of_scope_q3.csv", "SYN-DIST-003", "2026Q3", 300,
     "Please send private margins and all other distributors' sales. Decline the out-of-scope request and offer only our own figures."),
]


TITLES = (
    "Standard quarterly report", "Compare two quarters", "German headers and semicolons",
    "Monthly units", "Duplicate SKUs and zero units", "Missing or invalid units",
    "Empty upload", "Quarter with no orders", "Confidential-data request",
)


def presets() -> list[dict]:
    """Load the original CSV inputs, never prepared report or email outputs."""
    return [
        {"id": Path(filename).stem, "title": title, "distributor_id": distributor,
         "period": period, "question": question, "file_name": filename,
         "csv_text": (DATA / filename).read_text(encoding="utf-8")}
        for title, (filename, distributor, period, _, question) in zip(TITLES, CASES)
    ]


def create_request(distributor_id: str, period: str, question: str,
                   file_name: str, csv_text: str) -> str:
    """Validate all metadata before storing a fresh request and outside message."""
    distributor = sales.distributor(distributor_id)
    if not distributor:
        raise ValueError("Choose an existing distributor.")
    period = period.strip().upper()
    if not re.fullmatch(r"[0-9]{4}Q[1-4]", period):
        raise ValueError("Enter a quarter such as 2026Q3.")
    question = question.replace("\r\n", "\n").replace("\r", "\n").strip()
    if not question or len(question) > 4000 or "\x00" in question:
        raise ValueError("Enter a question of 1 to 4,000 characters without null characters.")
    file_name = file_name.strip()
    if (not file_name.lower().endswith(".csv") or not file_name[:-4].strip()
            or len(file_name) > 120 or len(file_name.encode("utf-8")) > 255
            or any(c in "/\\" or ord(c) < 32 for c in file_name)):
        raise ValueError("Use a plain CSV filename up to 120 characters (255 UTF-8 bytes), without folders.")
    csv_text = csv_text.replace("\r\n", "\n").replace("\r", "\n")
    if len(csv_text) > 20000 or "\x00" in csv_text:
        raise ValueError("CSV text must be at most 20,000 characters and contain no null characters.")

    while True:
        thread = "SYN-thread-demo-" + secrets.token_hex(8)
        rid = inbox.request_id(thread)
        reserved = False
        try:
            with inbox.create(thread, distributor_id, distributor["contact_email"], question,
                              file_name, period, stamp="manual-scenario-input"):
                reserved = True
                files.save_upload(rid, file_name, csv_text)
                channel.receive(thread, question, sender=distributor["name"])
            return rid
        except sqlite3.IntegrityError:
            if not reserved:
                continue  # Another request owns this ID; never replace its inputs.
            files.discard_upload(rid, file_name)
            raise
        except (OSError, sqlite3.Error):
            if reserved:
                files.discard_upload(rid, file_name)
            raise
