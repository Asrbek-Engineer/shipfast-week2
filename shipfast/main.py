"""T10: the pipeline.

    python -m shipfast.main --data data --out out --api-url http://localhost:8000 --api-key dev-key [--dsn ...]
"""
from __future__ import annotations

import argparse
import csv
import json
import pathlib
import sys

import pandas as pd

from .api import ApiClient
from .cleaning import CLEAN_COLUMNS, clean_shipments, load_reference, read_shipments
from .events import delivery_metrics, read_events
from .load import load_shipments
from .report import REPORT_COLUMNS, carrier_report


def is_empty(value) -> bool:
    return value is None or (not isinstance(value, str) and pd.isna(value))


def fmt_datetime(value) -> str:
    return "" if is_empty(value) else pd.Timestamp(value).strftime("%Y-%m-%d %H:%M:%S")


def fmt_date(value) -> str:
    return "" if is_empty(value) else value.strftime("%Y-%m-%d")


def fmt_number(value, decimals: int) -> str:
    return "" if is_empty(value) else f"{float(value):.{decimals}f}"


def fmt_bool(value) -> str:
    return "" if is_empty(value) else ("true" if value else "false")


def fmt_text(value) -> str:
    return "" if is_empty(value) else str(value)


def write_csv(path: pathlib.Path, header: list[str], rows: list[list]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--api-url", required=True)
    ap.add_argument("--api-key", required=True)
    ap.add_argument("--dsn", help="optional: also load the clean shipments into PostgreSQL")
    a = ap.parse_args(argv)

    data_dir = pathlib.Path(a.data)
    out_dir = pathlib.Path(a.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. reference data + shipments
    carriers, cities = load_reference(data_dir)
    raw = read_shipments(data_dir / "shipments.csv")
    clean, rejects = clean_shipments(raw, carriers, cities)

    # 2. events + delivery metrics
    events, event_stats = read_events(data_dir / "events")
    metrics = delivery_metrics(clean, events)

    # 3-4. API: rates for the report, then all customers
    client = ApiClient(a.api_url, a.api_key)
    report = carrier_report(clean, metrics, carriers, client.get_rate)
    customers = client.get_all_customers()

    # 5. optional load
    if a.dsn:
        load_shipments(clean, a.dsn)

    write_csv(out_dir / "clean_shipments.csv", CLEAN_COLUMNS, [
        [r["shipment_id"], fmt_text(r["customer_phone"]), r["carrier_code"], r["origin_city"], r["dest_city"],
         fmt_datetime(r["created_at"]), fmt_date(r["promised_date"]), fmt_number(r["weight_kg"], 3),
         fmt_number(r["cost"], 2), r["currency"], r["status"], fmt_datetime(r["updated_at"])]
        for r in clean.to_dict("records")
    ])
    write_csv(out_dir / "rejects.csv", ["row", "shipment_id", "reason"],
              [[r["row"], r["shipment_id"], r["reason"]] for r in rejects.to_dict("records")])
    write_csv(out_dir / "delivery_metrics.csv", ["shipment_id", "delivered_at", "transit_hours", "on_time"], [
        [r["shipment_id"], fmt_datetime(r["delivered_at"]), fmt_number(r["transit_hours"], 2), fmt_bool(r["on_time"])]
        for r in metrics.to_dict("records")
    ])
    write_csv(out_dir / "carrier_report.csv", REPORT_COLUMNS, [
        [r["carrier_code"], r["carrier_name"], r["shipments"], r["delivered"], fmt_number(r["on_time_rate"], 4),
         fmt_number(r["avg_transit_hours"], 2), fmt_number(r["revenue_usd"], 2)]
        for r in report.to_dict("records")
    ])

    summary = {
        "rows_read": len(raw),
        "clean": len(clean),
        "rejected": len(rejects),
        "rejects_by_reason": {k: int(v) for k, v in rejects["reason"].value_counts().sort_index().items()},
        "events": event_stats,
        "customers": len(customers),
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
