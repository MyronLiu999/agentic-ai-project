"""Code-computed report text and source labels; uploaded quantities stay separate from orders."""

import csv
import io

from sandbox import files, sales
from sandbox.report_validation import upload_units


def uploaded_units(request):
    """Return the complete CSV total and per-SKU sums when its columns are recognized."""
    if not request.get("file_name"):
        return None, {}
    total = None
    try:
        text = files.read_upload(request["id"], request["file_name"], limit=1_000_001)
        if len(text) > 1_000_000:
            return None, {}
        total = upload_units(text)
        if total is None:
            return None, {}
        rows = list(csv.reader(io.StringIO(text), csv.Sniffer().sniff(text[:4096], delimiters=",;\t|")))
        columns = [c.strip().lower() for c in rows[0]]
        sku = next(columns.index(c) for c in ("sku", "product", "product_sku", "artikel") if c in columns)
        units = next(columns.index(c) for c in ("units", "units_sold", "qty", "quantity", "menge") if c in columns)
        products = {}
        for row in rows[1:]:
            if row and any(row):
                key = row[sku].strip()
                products[key] = products.get(key, 0) + int(row[units].strip())
        return total, products
    except (OSError, csv.Error, IndexError, StopIteration, ValueError):
        return total, {}


def summary(figures):
    lines = [f"Database figures for {figures['period']}:",
             f"Database revenue: {figures['total_revenue']:,.2f}",
             f"Database order units: {figures['total_units']:,}"]
    if "previous_total_revenue" in figures:
        previous = figures.get("previous_period") or sales.previous_period(figures["period"])
        change = round(figures["total_revenue"] - figures["previous_total_revenue"], 2)
        lines += [f"Previous database revenue ({previous}): {figures['previous_total_revenue']:,.2f}",
                  f"Database revenue change ({figures['period']} minus {previous}): {change:+,.2f}"]
    total = figures.get("file_total_units")
    lines += [f"Uploaded CSV total units: {total:,}" if total is not None else
              "Uploaded CSV total units: unavailable; the raw file does not contain a complete recognized units column.",
              "Uploaded CSV quantities and database orders are separate sources; they are not added together."]
    return "\n".join(lines)


def prepare_report(request, args):
    from agent import tools
    if (not isinstance(args, dict) or not {"kind", "figures", "body"} <= args.keys()
            or tools._report_problems(args)):
        return args
    figures = tools.computed_figures(request, args["kind"], args["figures"])
    figures.pop("file_total_units", None)
    total, products = uploaded_units(request)
    if total is not None:
        figures["file_total_units"] = total
    body = summary(figures)
    if products:
        data = sales.distributor_sales(request["distributor_id"], figures["period"])
        database = {row["sku"]: row["units"] for row in data["by_product"]}
        skus = sorted(set(products) | set(database))
        lines = []
        for sku in skus[:20]:
            uploaded = f"{products[sku]:,} units" if sku in products else "not provided"
            lines.append(f"{sku[:80]}: CSV {uploaded}; database orders {database.get(sku, 0):,} units")
        if len(skus) > 20:
            lines.append(f"Showing 20 of {len(skus)} SKUs; the totals above cover all rows.")
        body += "\n\nUnits by SKU:\n" + "\n".join(lines)
    return {**args, "figures": figures, "body": body}


def email_body(request, figures):
    facts = dict(figures)
    facts.pop("file_total_units", None)
    total, _ = uploaded_units(request)
    if total is not None:
        facts["file_total_units"] = total
    return "Hello,\n\n" + summary(facts) + "\n\nThe sales analytics team"


def chart_title(request, title, labels, values):
    """Identify matching series from actual values, never from the model's claimed title."""
    matches = []
    for period in (request["period"], sales.previous_period(request["period"])):
        data = sales.distributor_sales(request["distributor_id"], period)
        for metric, label in (("units", "Database order units"), ("revenue", "Database revenue")):
            lookup = {key: row[metric] for row in data["by_product"] for key in (row["sku"], row["name"])}
            if labels and all(k in lookup and abs(float(v) - lookup[k]) < .001 for k, v in zip(labels, values)):
                matches.append(f"{label} ({period})")
    _, products = uploaded_units(request)
    if labels and all(k in products and float(v) == products[k] for k, v in zip(labels, values)):
        matches.append("Uploaded CSV units")
    return " / ".join(matches) if matches else f"Unverified source: {title}"[:120]
