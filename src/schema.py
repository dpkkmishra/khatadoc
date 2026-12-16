"""An open set of page labels and table columns, with optional semantic checks."""

import json
import re
import unicodedata
from datetime import date as Date
from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import ConfigDict, Field, RootModel, StringConstraints, model_validator


def digits(value):
    if isinstance(value, str):
        return "".join(str(unicodedata.decimal(c, c)) for c in value.strip())
    return value


def parse_number(value):
    if isinstance(value, bool):
        raise ValueError("Boolean is not an amount")
    if not isinstance(value, str):
        return value
    text = re.sub(r"^(?:₹|INR|Rs\.?)\s*", "", digits(value), flags=re.I)
    # Whole-rupee marks occur on handwritten invoices, sometimes after a currency prefix.
    # Only strip one suffix from an isolated numeric token. Keep dates and ratios invalid.
    if re.fullmatch(r"\d[\d,]*\s*/[-=]", text):
        text = text[:-2].rstrip()
    if "," in text and not re.fullmatch(r"-?\d{1,3}(?:,\d{2,3})*,\d{3}(?:\.\d+)?", text):
        raise ValueError("Ambiguous digit grouping")
    return text.replace(",", "")


def normalize_date(value):
    if not isinstance(value, str):
        return value
    s = digits(value)
    if re.fullmatch(r"\d{1,2}[-/.]\d{1,2}[-/.]\d{4}", s):
        day, month, year = map(int, re.split(r"[-/.]", s))
        return Date(year, month, day)
    if re.search(r"[A-Za-z]{3}", s):
        # Keep the printed calendar date, even for a receipt with a UTC timestamp.
        s = re.sub(
            r"^(?:Mon(?:day)?|Tue(?:sday)?|Wed(?:nesday)?|Thu(?:rsday)?|Fri(?:day)?|Sat(?:urday)?|Sun(?:day)?),?\s+",
            "",
            s,
            flags=re.I,
        )
        s = re.sub(
            r"\s+\d{1,2}:\d{2}(?::\d{2})?(?:\s+(?:AM|PM))?(?:\s+(?:UTC|GMT|IST))?$",
            "",
            s,
            flags=re.I,
        )
        s = re.sub(r"[,\s-]+", " ", s)
        for layout in ("%b %d %Y", "%B %d %Y", "%d %b %Y", "%d %B %Y"):
            try:
                return datetime.strptime(s, layout).date()
            except ValueError:
                continue
        raise ValueError("Unrecognized calendar date")
    return Date.fromisoformat(s)


Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=512)]
Cell = str | int | float | bool | None
Table = list[dict[Label, Cell]]


def key_id(label):
    # Indic vowel signs and viramas are combining marks, not punctuation.
    text = unicodedata.normalize("NFC", label.casefold())
    return "".join(c for c in text if c.isalnum() or unicodedata.category(c).startswith("M"))


def unique(target, key, value):
    key = key.strip()
    if not key or key in target:
        raise ValueError("Blank or overlapping field names")
    target[key] = value


def flatten(mapping, prefix=""):
    """Nested sections keep their context. Convert header-first matrices to editable rows."""
    out = {}
    for label, value in mapping.items():
        key = f"{prefix} / {label}" if prefix else label
        if isinstance(value, dict):
            for sub, item in flatten(value, key).items():
                unique(out, sub, item)
        elif isinstance(value, list):
            if value and all(isinstance(row, list) for row in value):
                headers = [str(h).strip() for h in value[0]]
                if not all(headers) or len(set(headers)) != len(headers) or len(value) < 2:
                    raise ValueError("Invalid table headings")
                value = [dict(zip(headers, row, strict=True)) for row in value[1:]]
            rows = []
            for row in value:
                cells = flatten(row) if isinstance(row, dict) else {"Value": row}
                rows.append(cells)
            unique(out, key, rows)
        else:
            unique(out, key, value)
    return out


class Document(RootModel[dict[Label, Cell | Table]]):
    """The only constraints are on shape. No required invoice keys or default fields."""

    model_config = ConfigDict(allow_inf_nan=False)
    root: dict[Label, Cell | Table] = Field(min_length=1)

    @model_validator(mode="before")
    @classmethod
    def prepare(cls, value):
        if not isinstance(value, dict):
            raise ValueError("Expected a JSON object")
        result = flatten(value)
        for key, v in result.items():
            if v is None or isinstance(v, list):
                continue
            # Preserve unknown labels, identifiers and time-of-day values verbatim.
            if key == "date":
                if not isinstance(v, str):
                    raise ValueError("Invalid date")
                result[key] = normalize_date(v).isoformat()
            elif key in {"total", "subtotal", "cgst", "sgst", "igst"}:
                number = money(v)
                if number is None:
                    raise ValueError(f"Check {key} for a valid amount")
                result[key] = float(number)
            elif key == "number":
                result[key] = str(digits(v))
        return result


def _clean_keys(pairs, *, preserve_repeats=False):
    """Model outputs sometimes include indentation inside quoted JSON keys."""
    fields = {}
    for key, value in pairs:
        key = key.strip()
        if key in fields:
            if not preserve_repeats:
                raise ValueError(f"Duplicate key {key!r}")
            suffix = 2
            while f"{key} ({suffix})" in fields:
                suffix += 1
            key = f"{key} ({suffix})"
        fields[key] = value
    return fields


def unfence(text: str) -> str:
    return re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", text.strip(), flags=re.I)


def decode_response(text: str, *, preserve_repeats=False) -> object:
    return json.loads(
        unfence(text),
        object_pairs_hook=lambda pairs: _clean_keys(pairs, preserve_repeats=preserve_repeats),
    )


def parse_response(text: str) -> Document:
    return Document.model_validate(decode_response(text))


def valid_gstin(value: str) -> bool:
    if not re.fullmatch(r"[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[A-Z0-9]", value):
        return False
    products = (int(c, 36) * (1 + i % 2) for i, c in enumerate(value))
    return sum(sum(divmod(p, 36)) for p in products) % 36 == 0


def money(value):
    try:
        amount = Decimal(str(parse_number(value)))
        if amount.is_finite() and abs(amount) < Decimal("1e30"):
            return amount
    except (ValueError, ArithmeticError):
        pass
    return None


def tidy_prediction(document: Document):
    """Remove repeated table headers and fully duplicated, numbered row groups only."""
    data = document.root
    for rows in list(data.values()):
        if not isinstance(rows, list) or len(rows) < 2:
            continue
        header = rows[0]
        if len(header) >= 2 and all(
            isinstance(v, str)
            and key_id(k) == key_id(v)
            or (key_id(k) == "quantity" and v == "Qty")
            for k, v in header.items()
        ):
            rows.pop(0)
        if (
            len(rows) < 2
            or len(rows[0]) < 2
            or not all(row.keys() == rows[0].keys() for row in rows)
        ):
            continue
        copies = {
            f"{key}_{i}" if i > 1 else key: value
            for i, row in enumerate(rows, 1)
            for key, value in row.items()
        }
        if all(key in data and data[key] == v for key, v in copies.items()):
            for key in copies:
                del data[key]


def review(d: Document, *, unreadable_date: bool = False) -> list[str]:
    """Apply consistency checks only when relevant fields exist."""
    issues = []
    if unreadable_date:
        issues.append("Could not read the date. Enter it as YYYY-MM-DD before exporting.")
    if any(re.search(r"(?: \(\d+\)|_\d+)$", key) for key in d.root):
        issues.append(
            "Repeated labels were numbered. Check the sections for duplicate information."
        )
    scalar = {}
    for key, value in d.root.items():
        if isinstance(value, list):
            continue
        name = key_id(key.split(" / ")[-1])
        scalar[name] = value
        if value in (None, "") and not (unreadable_date and key == "date"):
            issues.append(f"Check blank field ‘{key}’.")
        if name.endswith("gstin") and value and not valid_gstin(str(value)):
            issues.append(f"Verify GSTIN format or checksum in ‘{key}’.")
    if sum(bool(v) for k, v in scalar.items() if k.endswith("gstin")) > 1:
        issues.append(
            "Match each GSTIN to its party on the original. Buyer and seller can be reversed."
        )
    subtotal = money(scalar.get("subtotal"))
    total = money(scalar.get("total"))
    if total is not None and any(
        money(scalar.get(k)) not in (None, total)
        for k in ("totalamount", "totalwithtaxes", "totalincludingtax")
    ):
        issues.append("Multiple totals differ. Confirm the final amount against the document.")
    tables = [(k, v) for k, v in d.root.items() if isinstance(v, list)]
    if not tables and scalar.get("documenttype") == "delivery_challan" and total is not None:
        issues.append("Verify monetary values on this quantity-only challan.")
    for title, rows in tables:
        amounts = []
        for i, row in enumerate(rows, 1):
            cells = {key_id(k): v for k, v in row.items()}
            if None in row.values():
                issues.append(f"Check blank cells in {title}, row {i}.")
            quantity = money(cells.get("quantity", cells.get("qty")))
            rate = money(cells.get("rate", cells.get("unitprice")))
            amount = money(cells.get("amount", cells.get("total")))
            if amount is not None:
                amounts.append(amount)
            if None not in (quantity, rate, amount) and abs(quantity * rate - amount) > Decimal(
                "0.01"
            ):
                issues.append(f"Check quantity × rate in {title}, row {i}.")
        if (
            not amounts
            and (subtotal is not None or total is not None)
            and (
                "challan" in title.casefold()
                or any("challan" in key_id(k) for k in d.root)
                or scalar.get("documenttype") == "delivery_challan"
            )
        ):
            issues.append("Verify monetary values on this quantity-only challan.")
        if len(tables) == 1 and subtotal is not None and amounts and len(amounts) == len(rows):
            if abs(sum(amounts) - subtotal) > Decimal("0.01"):
                issues.append("Line amounts differ from subtotal.")
    if subtotal is not None and total is not None:
        tax = sum(
            money(scalar.get(k)) or Decimal(0)
            for k in scalar
            if re.fullmatch(r"(?:cgst|sgst|igst)(?:\d+|amount)?", k)
        )
        if abs(subtotal + tax - total) > Decimal("0.01"):
            issues.append("Check total, taxes, discounts and rounding.")
    return issues
