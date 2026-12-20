"""T8: carrier report."""
from __future__ import annotations

import pandas as pd

REPORT_COLUMNS = ["carrier_code", "carrier_name", "shipments", "delivered", "on_time_rate",
                  "avg_transit_hours", "revenue_usd"]


def carrier_report(clean: pd.DataFrame, metrics: pd.DataFrame, carriers: list[dict], get_rate) -> pd.DataFrame:
    """T8. One row per carrier in carriers.json, sorted by carrier_code. get_rate(date, currency) -> float."""
    data = clean.merge(metrics, on="shipment_id", how="left")
    data = data[data["status"] != "cancelled"]

    rows = []
    for carrier in sorted(carriers, key=lambda c: c["code"].strip().upper()):
        code = carrier["code"].strip().upper()
        sub = data[data["carrier_code"] == code]

        delivered = [d for d in sub["delivered_at"] if d is not None and not pd.isna(d)]
        on_time = [x for x in sub["on_time"] if x is not None and not pd.isna(x)]
        hours = [h for h, d in zip(sub["transit_hours"], sub["delivered_at"])
                 if d is not None and not pd.isna(d) and h is not None and not pd.isna(h)]

        revenue = 0.0
        for cost, created_at, currency in zip(sub["cost"], sub["created_at"], sub["currency"]):
            revenue += float(cost) / get_rate(pd.Timestamp(created_at).date(), currency)

        rows.append({
            "carrier_code": code,
            "carrier_name": carrier["name"],
            "shipments": len(sub),
            "delivered": len(delivered),
            "on_time_rate": round(sum(bool(x) for x in on_time) / len(on_time), 4) if on_time else None,
            "avg_transit_hours": round(sum(hours) / len(hours), 2) if hours else None,
            "revenue_usd": round(revenue, 2),
        })

    return pd.DataFrame(rows, columns=REPORT_COLUMNS, dtype=object)
