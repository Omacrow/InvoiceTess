#!/usr/bin/env python
"""
Generate 3 realistic synthetic invoice images for demo / manual testing.

Usage (from repo root):
    python sample_invoices/generate.py

Requires Pillow — already in backend/requirements.txt.
"""
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    print("Pillow is required.  Run:  pip install Pillow")
    sys.exit(1)

# ── Colour palette ─────────────────────────────────────────────────────────────
TEAL       = (0, 102, 102)
TEAL_LIGHT = (0, 153, 153)
BLACK      = (30, 41, 56)
DARK_GRAY  = (80, 80, 80)
GRAY       = (140, 140, 140)
LIGHT_GRAY = (220, 220, 220)
WHITE      = (255, 255, 255)
CREAM      = (250, 248, 245)

W, H   = 1000, 1400
MARGIN = 70


def _font(size: int):
    """Best available monospace font, fallback to Pillow default."""
    for name in ("DejaVuSansMono.ttf", "LiberationMono-Regular.ttf",
                 "Courier New.ttf", "cour.ttf", "FreeMono.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except (IOError, OSError):
            continue
    return ImageFont.load_default()


def _draw_invoice(
    vendor_name: str,
    vendor_addr: list[str],
    client_name: str,
    client_addr: list[str],
    inv_number: str,
    inv_date: str,
    due_date: str,
    items: list[tuple],        # (description, qty, unit_price, amount)
    subtotal: str,
    tax_label: str,
    tax: str,
    total: str,
    currency: str,
    notes: str = "",
    fmt: str = "PNG",
) -> bytes:
    img  = Image.new("RGB", (W, H), CREAM)
    draw = ImageDraw.Draw(img)

    f_title  = _font(32)
    f_large  = _font(20)
    f_medium = _font(14)
    f_body   = _font(12)
    f_small  = _font(10)
    f_tiny   = _font(9)

    # ── Header bar ────────────────────────────────────────────────────────────
    draw.rectangle([0, 0, W, 110], fill=TEAL)
    # Logo text
    draw.text((MARGIN, 32), "invoice", fill=WHITE, font=f_title)
    draw.text((MARGIN + 152, 38), ".ai", fill=TEAL_LIGHT, font=f_large)
    # INVOICE label (right side)
    draw.text((W - 200, 40), "INVOICE", fill=WHITE, font=f_large)

    y = 130

    # ── Vendor + client block ─────────────────────────────────────────────────
    draw.text((MARGIN, y), "From:", fill=GRAY, font=f_small)
    draw.text((MARGIN + 80, y), vendor_name, fill=BLACK, font=f_medium)
    y += 22
    for line in vendor_addr:
        draw.text((MARGIN + 80, y), line, fill=DARK_GRAY, font=f_body)
        y += 18

    y += 10
    draw.text((MARGIN, y), "Bill To:", fill=GRAY, font=f_small)
    draw.text((MARGIN + 80, y), client_name, fill=BLACK, font=f_medium)
    y += 22
    for line in client_addr:
        draw.text((MARGIN + 80, y), line, fill=DARK_GRAY, font=f_body)
        y += 18

    y += 20

    # ── Invoice metadata ──────────────────────────────────────────────────────
    draw.line([(MARGIN, y), (W - MARGIN, y)], fill=LIGHT_GRAY, width=1)
    y += 14

    meta = [
        ("Invoice Number:", inv_number),
        ("Invoice Date:",   inv_date),
        ("Due Date:",       due_date),
        ("Currency:",       currency),
    ]
    for label, value in meta:
        draw.text((MARGIN, y),       label, fill=GRAY, font=f_body)
        draw.text((MARGIN + 170, y), value, fill=BLACK, font=f_medium)
        y += 22

    y += 16
    draw.line([(MARGIN, y), (W - MARGIN, y)], fill=LIGHT_GRAY, width=1)
    y += 20

    # ── Line-items table ──────────────────────────────────────────────────────
    col = [MARGIN, W - 370, W - 260, W - 150, W - MARGIN - 10]
    headers = ["Description", "Qty", "Unit Price", "Amount"]

    draw.rectangle([MARGIN - 6, y - 6, W - MARGIN + 6, y + 22], fill=TEAL)
    for i, h in enumerate(headers):
        draw.text((col[i], y), h, fill=WHITE, font=f_medium)
    y += 32

    for i, (desc, qty, price, amount) in enumerate(items):
        row_bg = (245, 243, 241) if i % 2 == 0 else CREAM
        draw.rectangle([MARGIN - 6, y - 4, W - MARGIN + 6, y + 20], fill=row_bg)
        draw.text((col[0], y), desc,   fill=BLACK,     font=f_body)
        draw.text((col[1], y), qty,    fill=DARK_GRAY, font=f_body)
        draw.text((col[2], y), price,  fill=DARK_GRAY, font=f_body)
        draw.text((col[3], y), amount, fill=BLACK,     font=f_medium)
        y += 26

    y += 20

    # ── Totals ────────────────────────────────────────────────────────────────
    right = W - MARGIN - 220
    for label, value in [(f"Subtotal:", subtotal), (f"{tax_label}:", tax)]:
        draw.text((right,        y), label, fill=GRAY,  font=f_body)
        draw.text((right + 140,  y), value, fill=BLACK,  font=f_body)
        y += 22

    draw.line([(right, y), (W - MARGIN, y)], fill=TEAL, width=2)
    y += 10
    draw.text((right,        y), "Total Due:", fill=TEAL,   font=f_medium)
    draw.text((right + 140,  y), total,        fill=TEAL,   font=f_large)
    y += 50

    # ── Notes ─────────────────────────────────────────────────────────────────
    if notes:
        draw.text((MARGIN, y), "Notes:", fill=GRAY, font=f_small)
        y += 18
        draw.text((MARGIN, y), notes, fill=DARK_GRAY, font=f_body)
        y += 24

    # ── Footer ────────────────────────────────────────────────────────────────
    draw.rectangle([0, H - 70, W, H], fill=TEAL)
    draw.text((MARGIN, H - 48), "Payment terms: Net 30  |  Bank transfer only", fill=WHITE, font=f_small)
    draw.text((MARGIN, H - 28), "invoice.ai — AI-powered invoice processing", fill=TEAL_LIGHT, font=f_tiny)
    draw.text((W - 200, H - 38), "Thank you!", fill=WHITE, font=f_body)

    buf = io.BytesIO()
    if fmt.upper() == "JPEG":
        img = img.convert("RGB")
        img.save(buf, format="JPEG", quality=93)
    else:
        img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


# ── Invoice definitions ────────────────────────────────────────────────────────

INVOICES = [
    {
        "filename": "invoice_us_acme.png",
        "fmt": "PNG",
        "vendor_name": "Acme Corporation",
        "vendor_addr": ["123 Business Ave, Suite 400", "New York, NY 10001  USA", "EIN: 12-3456789"],
        "client_name": "Beta Industries Ltd",
        "client_addr": ["456 Client Road", "Chicago, IL 60601  USA"],
        "inv_number": "INV-2024-0042",
        "inv_date":   "01/15/2024",
        "due_date":   "02/15/2024",
        "items": [
            ("Web Development Services",  "10", "150.00",  "1,500.00"),
            ("UI/UX Design Consultation",  "5", "200.00",  "1,000.00"),
            ("Cloud Hosting (annual)",     "1", "500.00",    "500.00"),
            ("Code Review & QA",           "3", "175.00",    "525.00"),
        ],
        "subtotal":  "3,525.00",
        "tax_label": "Tax (10%)",
        "tax":         "352.50",
        "total":     "$3,877.50",
        "currency":  "USD",
        "notes":     "Please include invoice number on your bank transfer.",
    },
    {
        "filename": "invoice_eu_berlin.jpg",
        "fmt": "JPEG",
        "vendor_name": "Berlin GmbH",
        "vendor_addr": ["Hauptstrasse 42", "10115 Berlin, Germany", "USt-IdNr: DE123456789"],
        "client_name": "Paris SAS",
        "client_addr": ["8 Rue de Rivoli", "75001 Paris, France"],
        "inv_number": "RE-2024-001",
        "inv_date":   "15/01/2024",
        "due_date":   "14/02/2024",
        "items": [
            ("Software Licence (annual)",  "1", "850.00",   "850.00"),
            ("Premium Support Package",    "1", "150.00",   "150.00"),
            ("Training Workshop (2 days)", "1", "600.00",   "600.00"),
        ],
        "subtotal":  "1,600.00",
        "tax_label": "VAT (19%)",
        "tax":         "304.00",
        "total":     "€1,904.00",
        "currency":  "EUR",
        "notes":     "Zahlungsziel: 30 Tage netto.  IBAN: DE89 3704 0044 0532 0130 00",
    },
    {
        "filename": "invoice_consulting_minimal.png",
        "fmt": "PNG",
        "vendor_name": "Quick Services Inc",
        "vendor_addr": ["789 Fast Lane", "Austin, TX 73301  USA"],
        "client_name": "Startup Ventures LLC",
        "client_addr": ["101 Innovation Blvd", "San Francisco, CA 94102"],
        "inv_number": "INV-MIN-999",
        "inv_date":   "03/10/2024",
        "due_date":   "04/09/2024",
        "items": [
            ("Strategic Consulting (8 hrs)", "8", "540.06", "4,320.50"),
        ],
        "subtotal":  "4,000.00",
        "tax_label": "Tax (8%)",
        "tax":         "320.50",
        "total":     "$4,320.50",
        "currency":  "USD",
        "notes":     "Net 30. Late payments subject to 1.5% monthly interest.",
    },
]


def main():
    print(f"Writing sample invoice images to: {HERE}")
    for inv in INVOICES:
        data = _draw_invoice(
            vendor_name=inv["vendor_name"],
            vendor_addr=inv["vendor_addr"],
            client_name=inv["client_name"],
            client_addr=inv["client_addr"],
            inv_number=inv["inv_number"],
            inv_date=inv["inv_date"],
            due_date=inv["due_date"],
            items=inv["items"],
            subtotal=inv["subtotal"],
            tax_label=inv["tax_label"],
            tax=inv["tax"],
            total=inv["total"],
            currency=inv["currency"],
            notes=inv.get("notes", ""),
            fmt=inv["fmt"],
        )
        path = os.path.join(HERE, inv["filename"])
        with open(path, "wb") as f:
            f.write(data)
        print(f"  OK  {inv['filename']}  ({len(data):,} bytes)")
    print("Done. 3 sample invoices written.")


if __name__ == "__main__":
    main()
