"""T4: shipment cleaning."""
from __future__ import annotations

import json
import pathlib

import pandas as pd

from .parsing import normalize_phone, parse_amount, parse_date, parse_datetime, parse_weight

CLEAN_COLUMNS = ["shipment_id", "customer_phone", "carrier_code", "origin_city", "dest_city", "created_at",
                 "promised_date", "weight_kg", "cost", "currency", "status", "updated_at"]


def load_reference(data_dir) -> tuple[list[dict], dict]:
    """Given: returns (carriers, cities) from carriers.json and cities.json."""
    d = pathlib.Path(data_dir)
    carriers = json.loads(
        (d / "carriers.json").read_text(encoding="utf-8"))["carriers"]
    cities = json.loads((d / "cities.json").read_text(encoding="utf-8"))
    return carriers, cities


def read_shipments(path) -> pd.DataFrame:
    """Given: every column as a string, empty cells as "" (not NaN)."""
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8")


VALID_STATUSES = {"created", "in_transit", "delivered", "cancelled", "lost"}


def normalize_status(value: str) -> str:
    s = value.strip().lower().replace("-", "_").replace(" ", "_")
    if s == "canceled":
        s = "cancelled"
    return s


def build_city_lookup(cities: dict) -> dict:
    lookup = {}
    for canonical, aliases in cities.items():
        lookup[canonical.strip().casefold()] = canonical
        for alias in aliases:
            lookup[alias.strip().casefold()] = canonical
    return lookup


def check_row(row: dict, carrier_codes: set, city_lookup: dict):
    """Returns (reason, None) for a bad row, or (None, clean_record) for a good one."""
    try:
        created_at = parse_datetime(row["created_at"])
        promised_date = parse_date(row["promised_date"])
    except ValueError:
        return "BAD_DATE", None
    if created_at is None:
        return "BAD_DATE", None

    try:
        weight = parse_weight(row["weight_kg"])
    except ValueError:
        return "BAD_WEIGHT", None
    if weight is None or weight <= 0:
        return "BAD_WEIGHT", None

    try:
        cost = parse_amount(row["cost"])
    except ValueError:
        return "BAD_COST", None
    if cost is None or cost <= 0:
        return "BAD_COST", None

    carrier = row["carrier_code"].strip().upper()
    if carrier not in carrier_codes:
        return "UNKNOWN_CARRIER", None

    origin = city_lookup.get(row["origin_city"].strip().casefold())
    dest = city_lookup.get(row["dest_city"].strip().casefold())
    if origin is None or dest is None:
        return "UNKNOWN_CITY", None

    status = normalize_status(row["status"])
    if status not in VALID_STATUSES:
        return "BAD_STATUS", None

    record = {
        "shipment_id": row["shipment_id"],
        "customer_phone": normalize_phone(row["customer_phone"]),
        "carrier_code": carrier,
        "origin_city": origin,
        "dest_city": dest,
        "created_at": created_at,
        "promised_date": promised_date,
        "weight_kg": weight,
        "cost": cost,
        "currency": row["currency"].strip().upper(),
        "status": status,
        "updated_at": row["_updated"],
    }
    return None, record


def clean_shipments(raw: pd.DataFrame, carriers: list[dict], cities: dict) -> tuple[pd.DataFrame, pd.DataFrame]:
    """T4. Returns (clean, rejects). See TASKS.md for the exact rules, columns and order."""
    df = raw.copy()
    df["row"] = range(1, len(df) + 1)
    df["shipment_id"] = df["shipment_id"].str.strip()

    rejects = []

    # Step 1: rows without an id
    missing = df[df["shipment_id"] == ""]
    for row_number in missing["row"]:
        rejects.append(
            {"row": row_number, "shipment_id": "", "reason": "MISSING_ID"})
    df = df[df["shipment_id"] != ""].copy()

    # Step 2: keep the latest version; on a tie the later row in the file wins
    df["_updated"] = pd.to_datetime(
        df["updated_at"].str.strip(), format="%Y-%m-%d %H:%M:%S")
    df = df.sort_values(["shipment_id", "_updated", "row"])
    latest = df.drop_duplicates("shipment_id", keep="last")

    # Step 3: validate the kept rows
    carrier_codes = {c["code"].strip().upper() for c in carriers}
    city_lookup = build_city_lookup(cities)

    clean_rows = []
    for row in latest.to_dict("records"):
        row["_updated"] = row["_updated"].to_pydatetime()
        reason, record = check_row(row, carrier_codes, city_lookup)
        if reason:
            rejects.append(
                {"row": row["row"], "shipment_id": row["shipment_id"], "reason": reason})
        else:
            clean_rows.append(record)

    # dtype=object keeps None as None (not NaN) in text and date columns
    clean = pd.DataFrame(clean_rows, columns=CLEAN_COLUMNS, dtype=object)
    clean["created_at"] = pd.to_datetime(clean["created_at"])
    clean["updated_at"] = pd.to_datetime(clean["updated_at"])
    clean["weight_kg"] = clean["weight_kg"].astype(float)
    clean = clean.sort_values("shipment_id").reset_index(drop=True)

    rejects_df = pd.DataFrame(
        rejects, columns=["row", "shipment_id", "reason"])
    rejects_df["row"] = rejects_df["row"].astype(int)
    rejects_df = rejects_df.sort_values("row").reset_index(drop=True)

    return clean, rejects_df
