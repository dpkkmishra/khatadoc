"""A focused reading of the payable value with the existing document reader."""

import re

from .fields import canonical, snake
from .schema import money

# Never source a payable amount from an item, a subtotal or a tax component.
FINAL = (
    "total",
    "total_amount",
    "total_payable",
    "amount_payable",
    "bill_amount",
    "final_amount",
    "total_after_tax",
    "total_including_tax",
    "net_amount",
    "invoice_value",
)


def needs_check(data, fields, include_other):
    if (
        fields
        and not include_other
        and not any(
            canonical(label) in {"total", "total_amount"}
            for target, aliases in fields.items()
            for label in (target, *aliases)
        )
    ):
        return False
    kind = snake(str(data.get("document_type", "")))
    if "challan" in kind or "delivery_note" in kind:
        return False
    if data.get("challan_number") and not ("invoice" in kind or data.get("invoice_number")):
        return False
    if any(
        re.search(r"(?:^|_)(?:continued|carried_forward|brought_forward)(?:_|$)", k) and v
        for k, v in data.items()
    ):
        return False
    if not (
        "invoice" in kind or "bill" in kind or "invoice_number" in data or "invoice_date" in data
    ):
        return False
    return any(money(data.get(k)) is not None for k in FINAL) or (
        money(data.get("subtotal")) is not None
        and any(
            money(data.get(k)) is not None
            for k in ("cgst", "sgst", "igst", "cgst_amount", "sgst_amount", "igst_amount")
        )
    )


def reconcile(data, raw):
    """Return an audit record outside the export. No computed or guessed amounts."""
    seen = {k: str(money(data[k])) for k in FINAL if k in data and money(data[k]) is not None}
    text = raw.strip()
    candidate = money(text)
    details = dict(original=seen, focused=None, requires_review=True)
    primary_value = data[next(iter(seen))] if seen else None
    # If Total Amount is the only generic total, expose a single checked key.
    # Keep separately printed total and total_amount distinct when both exist.
    if "total_amount" in seen and "total" not in data:
        data["total"] = data.pop("total_amount")
    if text.lower() == "null":
        if seen:
            data["total"] = None
            if "total_amount" in data:
                data["total_amount"] = None
        return dict(
            details,
            status="abstained",
            message="The amount check found no legible final total. "
            + (f"Full document reading {next(iter(seen.values()))}. " if seen else "")
            + "Verify the original before entering an amount.",
        )
    if candidate is None or not re.fullmatch(r"[+-]?\d+(?:\.\d{1,2})?", text):
        return dict(
            details,
            status="invalid",
            message="The focused total was unreadable. Check the original amount.",
        )
    value = str(candidate)
    details["focused"] = value
    if not seen:
        return dict(
            details,
            status="unconfirmed",
            message=f"The focused reading suggests {value}, but no final total was identified in the full document. Check the page before adding it.",
        )
    primary = next(iter(seen.values()))
    if money(primary) == candidate:
        data["total"] = primary_value
        return dict(details, status="matched")
    data["total"] = value
    return dict(
        details,
        status="conflict",
        message=f"Two readings disagree. Full document {primary}, focused total {value}. Verify the suggested total against the original.",
    )


def check_page(data, fields, include_other, page, reader, *, source=None):
    """Prevent amount-only answers from creating an unsupported final field."""
    from .region import clean
    from .verification import verify_amount

    # A footer can be removed during pagination cleanup. Use its original signal
    # without putting the marker into the exported fields.
    if any(
        (
            re.search(
                r"(?:^|_)(?:continued|continued_on_next_page|carried_forward|to_be_continued)$",
                snake(k),
            )
            and str(v).strip().lower() not in {"", "false", "no", "none", "0"}
        )
        or (isinstance(v, str) and snake(v) in {"continued_on_next_page", "to_be_continued"})
        for k, v in (source or data).items()
    ):
        if any(money(data.get(k)) is not None for k in ("total", "total_amount")):
            result = reconcile(data, "null")
            result["message"] = "Continuation page. Verify the final amount on the last page."
            return result
        return None
    if not needs_check(data, fields, include_other):
        return None
    raw = reader.focused_total(page)
    if page.handwritten:
        raw = clean(raw, "amount") or raw
    audit = None
    if not page.handwritten:
        raw, audit = verify_amount(reader, page.image, raw)
        if audit and audit["status"] == "conflict":
            # Keep agreement between the full page and the first amount reading.
            primary = next((money(data[k]) for k in FINAL if money(data.get(k)) is not None), None)
            if primary == money(audit["first"]):
                raw = audit["first"]
    result = reconcile(data, raw)
    if audit:
        result["verification"] = audit
        if audit["status"] == "conflict":
            if result["status"] == "matched":
                result["status"] = "conflict"
            result["message"] = (
                f"Printed amount readings disagree ({audit['first']} and {audit['second']}). "
                + result.get("message", "Check the final payable line before exporting.")
            )
        elif audit["status"] == "uncertain":
            result["message"] = (
                "The compact reading found no clear total. Verify the full-size suggestion. "
                + result.get("message", "")
            ).strip()
        elif audit["status"] in {"invalid", "abstained"}:
            result["message"] = (
                "The first amount could not be confirmed as a final payable. "
                "Review the original before entering a total."
            )
    return result
