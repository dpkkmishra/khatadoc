"""Secondary reading of the same image, with no candidate supplied to the reader."""

import re

from PIL import Image

from .schema import money

QUESTION = """Look for the final printed payable amount on THIS invoice page.
If you cannot see a final bill amount, reply null. A subtotal, tax amount, carried
forward balance, item amount, page total or quantity is not a final bill amount.
On a continuation page without a final payable line, reply null. Never calculate.
Return only the printed final payable amount after rounding in digits, or null."""


def compact(image):
    view = image.copy()
    view.thumbnail((1008, 1008), Image.Resampling.LANCZOS)
    return view


def question(image, text):
    return [
        {
            "role": "user",
            "content": [{"type": "image", "image": image}, {"type": "text", "text": text}],
        }
    ]


def confirm(model, image, *, full=False):
    from .generation import predict

    return predict(model, [question(image if full else compact(image), QUESTION)], 32)[0]


def numeric(text):
    text = text.strip()
    return money(text) if re.fullmatch(r"[+-]?\d+(?:\.\d{1,2})?", text) else None


def verify_amount(reader, image, raw):
    """Require the model to see a printed payable on a separate reading."""
    first = numeric(raw)
    if first is None or not hasattr(reader, "confirm_printed"):
        return raw, None
    second_text = reader.confirm_printed(image).strip()
    second = numeric(second_text)
    if second is None:
        status = "abstained" if second_text.lower() == "null" else "invalid"
    else:
        status = "matched" if first == second else "conflict"
    audit = {
        "first": str(first),
        "second": str(second) if second is not None else None,
        "status": status,
    }
    if status == "matched":
        return raw, audit
    # Only change the number if the same verification prompt agrees on the
    # full input. The secondary questions never include the initial answer.
    full = numeric(reader.confirm_printed(image, full=True))
    audit["full_size"] = str(full) if full is not None else None
    if second is None:
        if full == first:
            audit["status"] = "uncertain"
            return raw, audit
        return "null", audit
    return (str(second) if full == second else raw), audit
