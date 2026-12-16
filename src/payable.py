"""The printed amount prompt shared across training and evaluation."""

INSTRUCTION = "Read the final printed invoice total after tax and rounding. Ignore handwritten adjustments. Return only the numeric amount in digits, without currency or words. If missing or illegible return null."


def printed_messages(image):
    return [
        {
            "role": "user",
            "content": [{"type": "image", "image": image}, {"type": "text", "text": INSTRUCTION}],
        }
    ]


AMOUNT = "Read the final handwritten total amount. Ignore signatures, payment marks and subtotals. Output only the amount in Western digits, or null if there is no legible total."


def amount_messages(img):
    return [
        {
            "role": "user",
            "content": [{"type": "image", "image": img}, {"type": "text", "text": AMOUNT}],
        }
    ]


def invoice_total(reader, page):
    """Opt-in invoice shortcut. Withhold conflicting suggestions from exports."""
    from time import perf_counter

    from .region import clean
    from .verification import verify_amount

    start = perf_counter()
    raw = reader.focused_total(page)
    audit = None
    if not page.handwritten:
        raw, audit = verify_amount(reader, page.image, raw)
    amount = clean(raw, "amount") if page.handwritten or audit else None
    if audit and audit["status"] != "matched":
        amount = None
        warning = "The readings disagree. Check the payable line and enter the total manually."
    elif amount is None:
        warning = "No clear invoice total. Leave blank if the payable line is absent."
    else:
        warning = "Check the suggested amount against the final invoice total before export."
    if page.handwritten:
        warning += " Handwritten amounts use a single reading."
    return {
        "document": {"total": amount},
        "seconds": round(perf_counter() - start, 3),
        "invoice_total_only": True,
        "total_check": {"message": warning, "requires_review": True, "verification": audit},
        "rotation": page.rotation,
        "orientation_uncertain": page.orientation_uncertain,
        "issues": [warning],
    }
