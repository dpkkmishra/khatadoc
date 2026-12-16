"""Stable export keys and optional per-document field selection."""

import re
import unicodedata

from .schema import key_id


def snake(label: str) -> str:
    """Preserve Unicode letters and combining marks, including Indic vowel signs."""
    text = unicodedata.normalize("NFC", label.strip())
    text = re.sub(r"([A-Z]+)([A-Z][a-z])", r"\1_\2", text)
    text = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", text)
    parts = "".join(
        c if c.isalnum() or unicodedata.category(c).startswith("M") else " " for c in text.lower()
    )
    return "_".join(parts.split())


GROUPS = {
    "invoice_number": [
        "invoice_no",
        "inv_no",
        "inv_number",
        "invoice_num",
        "bill_no",
        "bill_number",
        "tax_invoice_no",
        "tax_invoice_number",
        "invoice_id",
        "tax_invoice_id",
        "invoice_ref_no",
        "बिल संख्या",
        "बिल नंबर",
        "बीजक संख्या",
        "ಬಿಲ್ ಸಂಖ್ಯೆ",
        "বিল নম্বর",
        "બિલ નંબર",
        "பில் எண்",
        "బిల్లు సంఖ్య",
        "ബിൽ നമ്പർ",
        "बिल क्रमांक",
        "ਬਿੱਲ ਨੰਬਰ",
        "బిల్లు నంబర్",
        "বিল নং",
        "ବିଲ୍ ନମ୍ବର",
        "بل نمبر",
        "bill ka number",
        "invoice ka number",
        "बिल नं",
        "बीजक क्रमांक",
        "इनवॉइस नंबर",
        "इनवॉइस संख्या",
        "बीजक नं",
        "बिल क्र",
        "बीजक क्र",
        "invoice संख्या",
        "invoice क्रमांक",
        "bill संख्या",
        "invoice ಸಂಖ್ಯೆ",
        "ಇನ್ವಾಯ್ಸ್ ಸಂಖ್ಯೆ",
        "ಬಿಲ್ ನಂಬರ್",
        "ইনভয়েস নম্বর",
        "ಬಿಲ್ ನಂ",
        "ಸರಕುಪಟ್ಟಿ ಸಂಖ್ಯೆ",
        "બીલ નં",
        "பட்டியல் எண்",
        "బిల్లు నం",
        "ബിൽ നം",
        "ਬਿਲ ਨੰਬਰ",
        "ବିଲ ନଂ",
        "انوائس نمبر",
    ],
    "invoice_date": [
        "inv_date",
        "bill_date",
        "invoice_dt",
        "bill_dt",
        "tax_invoice_date",
        "बिल दिनांक",
        "बिल की तारीख",
        "बिल तारीख",
        "बीजक दिनांक",
        "इनवॉइस दिनांक",
        "invoice दिनांक",
        "invoice ದಿನಾಂಕ",
        "ಸರಕುಪಟ್ಟಿ ದಿನಾಂಕ",
        "ಬಿಲ್ ತಾರೀಕು",
        "ইনভয়েস তারিখ",
        "ಬಿಲ್ ದಿನಾಂಕ",
        "বিলের তারিখ",
        "બિલ તારીખ",
        "பில் தேதி",
        "బిల్లు తేదీ",
        "ബിൽ തീയതി",
        "ਬਿੱਲ ਦੀ ਮਿਤੀ",
        "বিলৰ তাৰিখ",
        "ବିଲ୍ ତାରିଖ",
        "بل کی تاریخ",
        "bill ki tareekh",
        "bill ki tarikh",
    ],
    "challan_number": [
        "challan_no",
        "delivery_challan_no",
        "delivery_challan_number",
        "चालान क्रमांक",
        "डिलीवरी चालान संख्या",
        "ಡೆಲಿವರಿ ಚಲನ್ ಸಂಖ್ಯೆ",
        "चालान नंबर",
        "चालान संख्या",
        "चालान नं",
        "challan ಸಂಖ್ಯೆ",
        "ಚಲನ್ ನಂ",
        "ಚಲನ್ ನಂಬರ್",
        "চালান নং",
        "চালান নম্বর",
        "ಚಲನ್ ಸಂಖ್ಯೆ",
        "સપ્લાય ચલણ નંબર",
        "ਡਿਲੀਵਰੀ ਚਲਾਨ ਨੰਬਰ",
        "சலான் எண்",
        "చలాన్ సంఖ్య",
        "ചലാൻ നമ്പർ",
        "چالان نمبر",
    ],
    "challan_date": [
        "delivery_challan_date",
        "चालान दिनांक",
        "চালানের তারিখ",
        "ಚಲನ್ ದಿನಾಂಕ",
        "ચલણ તારીખ",
        "சலான் தேதி",
        "చలాన్ తేదీ",
        "ചലാൻ തീയതി",
        "چالان کی تاریخ",
    ],
    "vendor_name": [
        "business_name",
        "issuing_company_name",
        "vendor",
        "supplier",
        "supplier_name",
        "seller",
        "seller_name",
        "company",
        "company_name",
        "issuer",
        "issuer_name",
        "supplier_company_name",
        "seller_company_name",
        "vendor_company_name",
        "sold_by",
        "विक्रेता का नाम",
        "विक्रेता",
        "आपूर्तिकर्ता का नाम",
        "ಮಾರಾಟಗಾರರ ಹೆಸರು",
        "ವಿತರಕರ ಹೆಸರು",
        "বিক্রেতা",
        "விற்பனையாளர் பெயர்",
        "విక్రేత పేరు",
        "വിൽപ്പനക്കാരന്റെ പേര്",
        "ਵਿਕਰੇਤਾ ਦਾ ਨਾਮ",
        "فروخت کنندہ کا نام",
        "বিক্রেতার নাম",
        "ವಿಕ್ರೇತ ಹೆಸರು",
        "વિક્રેતાનું નામ",
    ],
    "buyer_name": [
        "buyer",
        "customer",
        "customer_name",
        "bill_to",
        "bill_to_name",
        "recipient_name",
        "ग्राहक",
        "bill_to_company_name",
        "billed_to",
        "billed_to_name",
        "buyer_company_name",
        "customer_company_name",
        "खरीदार का नाम",
        "ग्राहक का नाम",
        "ग्राहकाचे नाव",
        "खरीददार का नाम",
        "ಖರೀದಿದಾರರ ಹೆಸರು",
        "ಗ್ರಾಹಕರ ಹೆಸರು",
        "ক্রেতা",
        "வாங்குபவர் பெயர்",
        "కొనుగోలుదారు పేరు",
        "വാങ്ങുന്നയാളുടെ പേര്",
        "ਖਰੀਦਦਾਰ ਦਾ ਨਾਮ",
        "خریدار کا نام",
        "ক্রেতার নাম",
        "ಖರೀದಿದಾರರ ಹೆಸರು",
        "ખરીદદારનું નામ",
    ],
    "vendor_address": [
        "issuer_address",
        "supplier_address",
        "issuing_company_address",
        "seller_address",
    ],
    "buyer_address": [
        "recipient_address",
        "bill_to_address",
        "billed_to_address",
        "customer_address",
    ],
    "buyer_gstin": [
        "recipient_gstin",
        "bill_to_gstin",
        "billed_to_gstin",
        "buyer_gstin_uin",
        "buyer_gst_no",
    ],
    "gstin": [
        "issuer_gstin",
        "issuing_company_gstin",
        "gst_in",
        "gst_number",
        "gst_no",
        "company_gstin",
    ],
    "po_number": ["po_no", "purchase_order_number", "purchase_order_no"],
    "subtotal": ["sub_total", "उप योग"],
    "total": [
        "grand_total",
        "invoice_total",
        "total_bill_amount",
        "grand_total_amount",
        "net_payable",
        "net_payable_amt",
        "net_payable_amount",
        "final_payable_amount",
        "कुल राशि",
        "कुल देय राशि",
        "कुल भुगतान राशि",
        "कुल बिल राशि",
        "अंतिम देय राशि",
        "নিট প্রদেয়",
        "সর্বমোট টাকা",
        "ಒಟ್ಟು ಬಿಲ್ ಮೊತ್ತ",
        "ಪಾವತಿಸಬೇಕಾದ ಮೊತ್ತ",
        "ચૂકવવાની કુલ રકમ",
        "देय कुल",
        "ಒಟ್ಟು ಮೊತ್ತ",
        "ಮಾಡಬೇಕಾದ ಪಾವತಿ",
        "মোট টাকা",
        "সর্বমোট",
        "કુલ રકમ",
        "மொத்தத் தொகை",
        "మొత్తం చెల్లించవలసినది",
        "ആകെ തുക",
        "एकूण रक्कम",
        "ਕੁੱਲ ਰਕਮ",
        "ମୋଟ ରାଶି",
        "کل رقم",
        "kul rakam",
        "कुल देय",
        "देय राशि",
        "মোট প্রদেয়",
        "ಒಟ್ಟು ಪಾವತಿಸಬೇಕಾದ ಮೊತ್ತ",
    ],
    "items": ["line_items", "invoice_items", "table", "item_details"],
}
ALIASES = {key_id(s): k for k, values in GROUPS.items() for s in [k, *values]}
COLUMNS = {
    "qty": "quantity",
    "taxable": "taxable_value",
    "gst_percent": "gst_rate",
    "मात्रा": "quantity",
    "दर": "rate",
    "इकाई": "unit",
    "विवरण": "description",
    "राशि": "amount",
    "পরিমাণ": "quantity",
    "দর": "rate",
    "বিবরণ": "description",
    "টাকা": "amount",
    "ಪ್ರಮಾಣ": "quantity",
    "ದರ": "rate",
    "ವಿವರಣೆ": "description",
    "ಮೊತ್ತ": "amount",
    "જથ્થો": "quantity",
    "દર": "rate",
    "રકમ": "amount",
    "அளவு": "quantity",
    "தொகை": "amount",
    "விவரம்": "description",
    "వివరణ": "description",
    "വിവരണം": "description",
    "ਵੇਰਵਾ": "description",
    "वस्तु_का_नाम": "description",
    "ವಸ್ತುವಿನ_ಹೆಸರು": "description",
    "एकूण_रक्कम": "amount",
    "పరిమాణం": "quantity",
    "మొత్తం": "amount",
    "അളവ്": "quantity",
    "തുക": "amount",
    "ਮਾਤਰਾ": "quantity",
    "ਰਕਮ": "amount",
    "விலை": "rate",
    "ధర": "rate",
    "നിരക്ക്": "rate",
    "ਦਰ": "rate",
    "ପରିମାଣ": "quantity",
    "ଦର": "rate",
    "ବିବରଣୀ": "description",
    "تعداد": "quantity",
    "شرح": "rate",
    "رقم": "amount",
    "تفصیل": "description",
}
PAGINATION = re.compile(
    r"(?:^|_)(?:page(?:_(?:no|num|number|count|index|total|numbers|of))?|total_pages|"
    r"number_of_pages|pages|pagination|pg_no|pageof|pageno|pagenumber|totalpages|"
    r"पृष्ठ(?:_संख्या|_क्रमांक)?|पेज(?:_नंबर)?|ಪುಟ(?:_ಸಂಖ್ಯೆ)?|পৃষ্ঠা(?:_নম্বর)?|"
    r"પાનું|பக்கம்|పేజీ|പേജ്)(?:_?\d+(?:_(?:of_)?\d+)?)?$"
)
PAGE_TEXT = re.compile(r"(?:page\s*)?\d+\s*(?:/|of)\s*\d+|page\s*\d+", re.I)


def metadata(name, value=None):
    if name in {"web_page", "home_page", "landing_page"}:
        return False
    if PAGINATION.search(name) or name.endswith(
        ("synthetic_sample", "page_current", "page_info", "page_details")
    ):
        return True
    if name.endswith("footer") and isinstance(value, str):
        text = value.removeprefix("SYNTHETIC SAMPLE").strip()
        return not text or bool(PAGE_TEXT.fullmatch(text))
    return False


def canonical(label):
    name = snake(label)
    # Collapse bilingual equivalents only when both sides agree. Preserve section
    # prefixes such as "buyer / GSTIN" and labels with different meanings.
    parts = re.split(r"\s*[/|()]\s*", label.strip().rstrip(")"))
    if len(parts) == 2:
        left, right = (ALIASES.get(key_id(part)) for part in parts)
        if left and left == right:
            return left
    # Strip generic wrappers only when the inner label has an unambiguous meaning.
    match = re.fullmatch(
        r"(invoice|bill|challan|delivery_challan|seller|supplier|vendor|buyer|customer)_details_(.+)",
        name,
    )
    if match:
        section, tail = match.groups()
        if tail in {"no", "number", "date", "dt", "name", "address", "gstin"}:
            name = f"{section}_{tail}"
        elif tail.startswith(section + "_") or (
            section in {"invoice", "bill"} and key_id(tail) in ALIASES
        ):
            name = tail
    if name.startswith("totals_") and key_id(name[7:]) in ALIASES:
        name = name[7:]
    if label.rstrip().endswith("#") and name in {"invoice", "bill", "inv", "po", "challan"}:
        name += "_no"
    for prefix in ("header_", "summary_", "delivery_challan_", "company_"):
        if name.startswith(prefix):
            tail = name.removeprefix(prefix)
            if prefix in ("header_", "summary_") or key_id(tail) in ALIASES or tail == "date":
                if prefix == "delivery_challan_" and tail == "date":
                    return "challan_date"
                name = tail
                break
    if name.startswith("invoice_") and key_id(name) not in ALIASES:
        tail = name.removeprefix("invoice_")
        if (
            key_id(tail) in ALIASES
            or tail in {"place_of_supply", "reverse_charge", "round_off", "amount_in_words"}
            or tail.startswith("tax_details_")
        ):
            name = tail
    if name.startswith("tax_details_") and name.removeprefix("tax_details_") in {
        "grand_total",
        "round_off",
        "cgst",
        "sgst",
        "igst",
        "taxable_value",
    }:
        name = name.removeprefix("tax_details_")
    return ALIASES.get(key_id(name), name)


def column_key(label):
    # Only merge translations when both headings denote the same column.
    parts = re.split(r"\s*[/|()]\s*", label.strip().rstrip(")"))
    if len(parts) == 2:
        a, b = (COLUMNS.get(snake(part), snake(part)) for part in parts)
        if a == b and a in COLUMNS.values():
            return a
    name = snake(label)
    return COLUMNS.get(name, name)


def standardize(data, *, aliases=True, column=False):
    """Keep conflicting labels distinct. Apply business aliases only on first extraction."""
    result = {}
    keys = {canonical(k) for k in data}
    kind = next((snake(str(v)) for k, v in data.items() if snake(k) == "document_type"), "")
    for label, value in data.items():
        name = snake(label)
        if metadata(name, value) or (re.search(r"(?:^| / )\d+\s*/\s*\d+$", label) and not value):
            continue
        if aliases:
            if column:
                name = column_key(label)
            else:
                # A company on a payment receipt can be the payer, not the vendor.
                if "payment_id" not in keys or name not in {"company_name", "company"}:
                    name = canonical(label)
                if name in {
                    "date",
                    "number",
                    "दिनांक",
                    "क्रमांक",
                    "ದಿನಾಂಕ",
                    "তারিখ",
                    "તારીખ",
                    "தேதி",
                    "తేదీ",
                    "തീയതി",
                    "ਤਾਰੀਖ",
                    "তাৰিখ",
                    "تاریخ",
                    "ତାରିଖ",
                }:
                    suffix = "number" if name in {"number", "क्रमांक"} else "date"
                    invoice = bool(keys & {"invoice_number", "invoice_date"})
                    challan = bool(keys & {"challan_number", "challan_date"})
                    if "challan" in kind or (
                        challan and not invoice and "invoice" not in kind and kind != "bill"
                    ):
                        name = "challan_" + suffix
                    elif (
                        (invoice and not challan)
                        or ("क्रमांक" in keys and not challan)
                        or kind in {"invoice", "tax_invoice", "gst_invoice", "bill"}
                    ):
                        name = "invoice_" + suffix
                if isinstance(value, list) and name == "delivery_challan_description":
                    name = "items"
        if isinstance(value, list):
            value = [standardize(row, aliases=aliases, column=True) for row in value]
        base = name or "field"
        name = base
        i = 2
        while name in result:
            name = f"{base}_{i}"
            i += 1
        result[name] = value
    return result


def parse_fields(text: str) -> dict[str, list[str]]:
    """Comma/newline list. Optional 'target = label | second label' overrides."""
    fields = {}
    for spec in re.split(r"[,\n]", text):
        if not spec.strip():
            continue
        target, sep, alternatives = spec.partition("=")
        name = snake(target)
        options = [snake(x) for x in alternatives.split("|")] if sep else []
        if any(not x or len(x) > 512 or metadata(x) for x in [name, *options]):
            raise ValueError("Use a non-empty business field name up to 512 characters.")
        if name in fields:
            raise ValueError(f"Repeated preset field: {name}")
        fields[name] = options
    return fields


def select_fields(data, fields, include_other=False):
    """Return the projected record and the source key of each matched field."""
    if not fields:
        return data, {k: k for k in data}
    selected = {}
    sources = {}
    # Reserve exact matches before aliases so the same source is never assigned twice.
    unused = set(data) - fields.keys()
    fallback = {
        "invoice_date": ["date"],
        "invoice_number": ["number"],
        "date": ["invoice_date", "challan_date"],
        "number": ["invoice_number", "challan_number"],
        "total_amount": ["total"],
        "total": ["total_amount"],
        "gstin": ["vendor_gstin", "seller_gstin", "supplier_gstin"],
        "vendor_gstin": ["gstin", "seller_gstin", "supplier_gstin"],
        "seller_gstin": ["gstin", "vendor_gstin", "supplier_gstin"],
        "supplier_gstin": ["gstin", "vendor_gstin", "seller_gstin"],
        "buyer_gstin": ["customer_gstin"],
    }
    for target, alternatives in fields.items():
        source = target if target in data else None
        for candidate in [*alternatives, target]:
            if source is not None:
                break
            standard = canonical(candidate)
            if candidate in unused:
                source = candidate
            elif standard in unused:
                source = standard
            else:
                matches = [k for k in unused if key_id(k) == key_id(standard)]
                if len(matches) == 1:
                    source = matches[0]
        for candidate in [*alternatives, target]:
            if source is not None:
                break
            standard = canonical(candidate)
            if standard in {"invoice_number", "invoice_date"} and (
                "challan_number" in data or "challan_date" in data
            ):
                continue
            choices = unused.intersection(fallback.get(standard, []))
            if len(choices) == 1:
                source = choices.pop()
        if source is not None:
            unused.discard(source)
            sources[target] = source
        selected[target] = data.get(source)
    if include_other:
        for key in data:
            if key in unused:
                selected[key] = data[key]
                sources[key] = key
    return selected, sources
