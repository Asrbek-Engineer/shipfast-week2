"""T1–T3: parsing helpers. Rules: TASKS.md and DATASET.md."""
from __future__ import annotations

import datetime as dt
import re
from decimal import Decimal

TASHKENT = dt.timezone(dt.timedelta(hours=5))
EMPTY_VALUES = {"", "-", "n/a", "na", "null", "none"}
MONEY_TOKENS = re.compile(r"so'm|som|uzs|usd|kzt|\$", re.IGNORECASE)
DATETIME_FORMATS = [
    "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M",
    "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M",
    "%d.%m.%Y %H:%M:%S", "%d.%m.%Y %H:%M",
    "%m/%d/%Y %H:%M:%S", "%m/%d/%Y %H:%M",
]
DATE_FORMATS = ["%Y-%m-%d", "%d.%m.%Y", "%m/%d/%Y"]
CENT = Decimal("0.01")


def parse_amount(value) -> Decimal | None:
    """T1. A money string (or int/Decimal) -> Decimal with exactly 2 decimals, None if empty, ValueError if invalid."""
    if value is None:
        return None
    if isinstance(value, (int, Decimal)) and not isinstance(value, bool):
        amount = Decimal(value)
        if amount != amount.quantize(CENT):
            raise ValueError(f"more than 2 decimals: {value!r}")
        return amount.quantize(CENT)

    s = str(value)
    if s.strip().lower() in EMPTY_VALUES:
        return None
    s = re.sub(r"[\s\u00a0\u202f\u2009]", "", s)
    s = MONEY_TOKENS.sub("", s)

    negative = s.startswith("-")
    if negative:
        s = s[1:]
    if not re.fullmatch(r"\d([\d.,]*\d)?", s):
        raise ValueError(f"bad amount: {value!r}")

    if "." in s and "," in s:
        # both present: the last one is the decimal separator
        decimal_sep = "." if s.rfind(".") > s.rfind(",") else ","
        thousands_sep = "," if decimal_sep == "." else "."
        int_part, fraction = s.rsplit(decimal_sep, 1)
        if decimal_sep in int_part:
            raise ValueError(f"bad amount: {value!r}")
        groups = int_part.split(thousands_sep)
    else:
        sep = "." if "." in s else ","
        parts = s.split(sep)
        if sep not in s:
            groups, fraction = [s], ""
        elif len(parts) == 2 and 1 <= len(parts[1]) <= 2:
            # one separator followed by 1-2 digits: decimal
            groups, fraction = [parts[0]], parts[1]
        else:
            # 3 digits after it, or used more than once: thousands
            groups, fraction = parts, ""

    if len(groups) > 1:
        if not 1 <= len(groups[0]) <= 3 or any(len(g) != 3 for g in groups[1:]):
            raise ValueError(f"bad thousands grouping: {value!r}")
    if len(fraction) > 2:
        raise ValueError(f"more than 2 decimals: {value!r}")

    number = "".join(groups) + ("." + fraction if fraction else "")
    amount = Decimal(number).quantize(CENT)
    return -amount if negative else amount


def parse_datetime(value) -> dt.datetime | None:
    """T2. Any supported timestamp -> NAIVE datetime in Tashkent local time (UTC+5). None if empty."""
    if value is None or not str(value).strip():
        return None
    s = str(value).strip()

    if re.fullmatch(r"\d{9,11}", s):
        return dt.datetime.fromtimestamp(int(s), TASHKENT).replace(tzinfo=None)

    if s.endswith("Z") or re.search(r"[+-]\d{2}:\d{2}$", s):
        iso = s[:-1] + "+00:00" if s.endswith("Z") else s
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}(:\d{2})?[+-]\d{2}:\d{2}", iso):
            raise ValueError(f"bad datetime: {value!r}")
        return dt.datetime.fromisoformat(iso).astimezone(TASHKENT).replace(tzinfo=None)

    for fmt in DATETIME_FORMATS:
        try:
            return dt.datetime.strptime(s, fmt)
        except ValueError:
            pass
    raise ValueError(f"bad datetime: {value!r}")


def parse_date(value) -> dt.date | None:
    """T2. YYYY-MM-DD, DD.MM.YYYY or MM/DD/YYYY -> date. None if empty."""
    if value is None or not str(value).strip():
        return None
    s = str(value).strip()
    for fmt in DATE_FORMATS:
        try:
            return dt.datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    raise ValueError(f"bad date: {value!r}")


def parse_weight(value) -> float | None:
    """T3. '1.5', '1,5', '2.25 kg', '1500g' -> kilograms rounded to 3 decimals. None if empty."""
    if value is None or not str(value).strip():
        return None

    m = re.fullmatch(r"(\d+(?:[.,]\d+)?)\s*(kg|g)?",
                     str(value).strip(), re.IGNORECASE)

    if m is None:
        raise ValueError(f"bad weight: {value!r}")

    number = float(m.group(1).replace(",", "."))

    if (m.group(2) or "kg").lower() == "g":
        number /= 1000

    return round(number, 3)

def normalize_phone(value) -> str | None:
    """T3. Any Uzbek phone spelling -> '+998XXXXXXXXX', or None if it isn't a valid Uzbek number."""
    if value is None:
        return None
    digits = re.sub(r"[^0-9]", "", str(value))

    if len(digits) == 12 and digits.startswith("998"):
        return "+" + digits

    if len(digits) == 9:
        return "+998" + digits

    if len(digits) == 10 and digits.startswith("8"):
        return "+998" + digits[1:]

    return None
