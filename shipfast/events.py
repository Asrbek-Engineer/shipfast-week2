"""T5–T6: tracking events and delivery metrics."""
from __future__ import annotations

import json
import pathlib

import pandas as pd

from .parsing import parse_datetime

EVENT_FIELDS = ["event_id", "shipment_id", "type", "ts"]


def read_events(folder) -> tuple[pd.DataFrame, dict]:
    """T5. Read every *.jsonl file in folder -> (events DataFrame, stats dict)."""
    files = sorted(p for p in pathlib.Path(folder).glob("*.jsonl") if p.is_file())
    seen_ids = set()
    rows = []
    lines = bad_lines = duplicates = 0

    for path in files:
        with open(path, encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                lines += 1

                try:
                    obj = json.loads(line)
                except json.JSONDecodeError:
                    bad_lines += 1
                    continue
                if not isinstance(obj, dict):
                    bad_lines += 1
                    continue
                if any(obj.get(k) is None or str(obj.get(k)).strip() == "" for k in EVENT_FIELDS):
                    bad_lines += 1
                    continue
                try:
                    ts = parse_datetime(obj["ts"])
                except ValueError:
                    bad_lines += 1
                    continue

                event_id = str(obj["event_id"]).strip()
                if event_id in seen_ids:
                    duplicates += 1
                    continue
                seen_ids.add(event_id)
                rows.append({
                    "event_id": event_id,
                    "shipment_id": str(obj["shipment_id"]).strip(),
                    "type": str(obj["type"]).strip(),
                    "ts": ts,
                })

    events = pd.DataFrame(rows, columns=EVENT_FIELDS)
    events = events.sort_values(["ts", "event_id"]).reset_index(drop=True)
    stats = {
        "files": len(files),
        "lines": lines,
        "bad_lines": bad_lines,
        "duplicates": duplicates,
        "events": len(events),
    }
    return events, stats


def delivery_metrics(clean: pd.DataFrame, events: pd.DataFrame) -> pd.DataFrame:
    """T6. One row per clean shipment: shipment_id, delivered_at, transit_hours, on_time."""
    delivered = events[events["type"].str.strip().str.lower() == "delivered"]
    delivered = delivered.merge(clean[["shipment_id", "created_at"]], on="shipment_id")
    delivered = delivered[delivered["ts"] >= delivered["created_at"]]
    first_delivery = delivered.groupby("shipment_id")["ts"].min().to_dict()

    rows = []
    for shipment in clean.sort_values("shipment_id").to_dict("records"):
        delivered_at = first_delivery.get(shipment["shipment_id"])
        if shipment["status"] == "cancelled":
            delivered_at = None

        transit_hours = None
        on_time = None
        if delivered_at is not None:
            delivered_at = pd.Timestamp(delivered_at).to_pydatetime()
            created_at = pd.Timestamp(shipment["created_at"]).to_pydatetime()
            transit_hours = round((delivered_at - created_at).total_seconds() / 3600, 2)
            if shipment["promised_date"] is not None and not pd.isna(shipment["promised_date"]):
                on_time = delivered_at.date() <= shipment["promised_date"]

        rows.append({
            "shipment_id": shipment["shipment_id"],
            "delivered_at": delivered_at,
            "transit_hours": transit_hours,
            "on_time": on_time,
        })

    return pd.DataFrame(rows, columns=["shipment_id", "delivered_at", "transit_hours", "on_time"], dtype=object)
