#!/usr/bin/env python
"""
Generate 3 synthetic invoice images in the fixtures/ directory.

Usage:
    python backend/tests/fixtures/generate.py
    python generate.py          # from within this directory

Requires Pillow (already in requirements.txt).
"""
import io
import os
import sys

# Allow running from the fixtures/ directory or from the repo root
HERE = os.path.dirname(os.path.abspath(__file__))

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    print("Pillow is required: pip install Pillow")
    sys.exit(1)


# ── Invoice data ──────────────────────────────────────────────────────────────

INVOICES = [
    {
        "filename": "sample_invoice_1_us.png",
        "fmt": "PNG",
        "title": "INVOICE",
        "lines": [
            ("From:", "Acme Corporation"),
            ("Address:", "123 Business Ave, Suite 400"),
            ("", "New York, NY 10001  USA"),
            ("", ""),
            ("Bill To:", "Beta Industries Ltd"),
            ("", "456 Client Road, Chicago, IL 60601"),
            ("", ""),
            ("Invoice Number:", "INV-2024-0042"),
            ("Invoice Date:", "01/15/2024"),
            ("Due Date:", "02/15/2024"),
            ("", ""),
        ],
        "items": [
            ("Web Development Services", "10", "150.00", "1,500.00"),
            ("UI/UX Design Consultation", "5", "200.00", "1,000.00"),
            ("Cloud Hosting (annual)", "1", "500.00", "500.00"),
        ],
        "subtotal": "3,000.00",
        "tax_label": "Tax (10%)",
        "tax": "300.00",
        "total": "$3,300.00",
        "currency": "USD",
    },
    {
        "filename": "sample_invoice_2_eu.jpg",
        "fmt": "JPEG",
        "title": "RECHNUNG / INVOICE",
        "lines": [
            ("From:", "Berlin GmbH"),
            ("Address:", "Hauptstrasse 42"),
            ("", "10115 Berlin, Germany"),
            ("", ""),
            ("Bill To:", "Paris SAS"),
            ("", "8 Rue de Rivoli, 75001 Paris"),
            ("", ""),
            ("Invoice No:", "RE-2024-001"),
            ("Invoice Date:", "15/01/2024"),
            ("Due Date:", "14/02/2024"),
            ("", ""),
        ],
        "items": [
            ("Software Licence (annual)", "1", "850.00", "850.00"),
            ("Premium Support Package", "1", "150.00", "150.00"),
        ],
        "subtotal": "1,000.00",
        "tax_label": "VAT (19%)",
        "tax": "190.00",
        "total": "€1,190.00",
        "currency": "EUR",
    },
    {
        "filename": "sample_invoice_3_minimal.png",
        "fmt": "PNG",
        "title": "INVOICE",
        "lines": [
            ("From:", "Quick Services Inc"),
            ("", "789 Fast Lane, Austin, TX 73301"),
            ("", ""),
            ("Invoice Number:", "INV-MIN-999"),
            ("Invoice Date:", "03/10/2024"),
            ("Due Date:", "04/09/2024"),
            ("", ""),
        ],
        "items": [
            ("Consulting Services", "8", "540.0625", "4,320.50"),
        ],
        "subtotal": "4,000.00",
        "tax_label": "Tax (8%)",
        "tax": "320.50",
        "total": "$4,320.50",
        "currency": "USD",
    },
]


# ── Drawing helpers ───────────────────────────────────────────────────────────

TEAL = (0, 102, 102)
BLACK = (30, 41, 56)
GRAY = (120, 120, 120)
LIGHT_GRAY = (200, 200, 200)
WHITE = (255, 255, 255)

W, H = 900, 1200
MARGIN = 60


def _try_font(size: int):
    """Return a loaded ImageFont or the default if none found."""
    candidates = [
        "DejaVuSansMono.ttf", "LiberationMono-Regular.ttf",
        "Courier New.ttf", "cour.ttf",
    ]
    for name in candidates:
        try:
            return ImageFont.truetype(name, size)
        except (IOError, OSError):
            continue
    return ImageFont.load_default()


def draw_invoice(data: dict) -> bytes:
    img = Image.new("RGB", (W, H), color=WHITE)
    d = ImageDraw.Draw(img)

    font_title = _try_font(28)
    font_header = _try_font(13)
    font_body = _try_font(12)
    font_small = _try_font(10)

    y = MARGIN

    # Header bar
    d.rectangle([0, 0, W, 90], fill=TEAL)
    d.text((MARGIN, 28), "invoice.ai", fill=WHITE, font=font_title)
    d.text((W - 200, 38), data["title"], fill=WHITE, font=font_header)
    y = 110

    # Meta fields (key/value grid)
    for key, val in data["lines"]:
        if key:
            d.text((MARGIN, y), key, fill=GRAY, font=font_small)
        d.text((220, y), val, fill=BLACK, font=font_body)
        y += 20

    y += 10

    # Line items table
    col = [MARGIN, 330, 480, 620, 760]
    headers = ["Description", "Qty", "Unit Price", "Amount"]
    d.rectangle([MARGIN - 4, y - 4, W - MARGIN + 4, y + 18], fill=TEAL)
    for i, h in enumerate(headers):
        d.text((col[i], y), h, fill=WHITE, font=font_header)
    y += 26

    for desc, qty, price, amount in data["items"]:
        d.text((col[0], y), desc, fill=BLACK, font=font_body)
        d.text((col[1], y), qty, fill=BLACK, font=font_body)
        d.text((col[2], y), price, fill=BLACK, font=font_body)
        d.text((col[3], y), amount, fill=BLACK, font=font_body)
        y += 20
        d.line([(MARGIN, y), (W - MARGIN, y)], fill=LIGHT_GRAY, width=1)
        y += 4

    y += 20

    # Totals block (right-aligned)
    rx = W - MARGIN - 200
    for label, value in [
        ("Subtotal:", data["subtotal"]),
        (data["tax_label"] + ":", data["tax"]),
    ]:
        d.text((rx, y), label, fill=GRAY, font=font_body)
        d.text((rx + 120, y), value, fill=BLACK, font=font_body)
        y += 20

    y += 4
    d.line([(rx, y), (W - MARGIN, y)], fill=TEAL, width=2)
    y += 8
    d.text((rx, y), "Total Due:", fill=TEAL, font=font_header)
    d.text((rx + 120, y), data["total"], fill=TEAL, font=font_title)
    y += 36

    d.text((MARGIN, y), f"Currency: {data['currency']}", fill=GRAY, font=font_small)
    y += 20
    d.text((MARGIN, y), "Payment terms: Net 30. Bank transfer only.", fill=GRAY, font=font_small)

    # Footer
    d.line([(MARGIN, H - 50), (W - MARGIN, H - 50)], fill=LIGHT_GRAY, width=1)
    footer = "invoice.ai — AI-powered invoice processing"
    d.text((MARGIN, H - 38), footer, fill=GRAY, font=font_small)

    buf = io.BytesIO()
    if data["fmt"] == "JPEG":
        img = img.convert("RGB")
        img.save(buf, format="JPEG", quality=92)
    else:
        img.save(buf, format="PNG", optimize=True)
    return buf.getvalue()


# ── Entry point ───────────────────────────────────────────────────────────────

def main():
    print(f"Writing fixture images to: {HERE}")
    for inv in INVOICES:
        path = os.path.join(HERE, inv["filename"])
        data = draw_invoice(inv)
        with open(path, "wb") as f:
            f.write(data)
        print(f"  ✓ {inv['filename']} ({len(data):,} bytes)")
    print("Done.")


if __name__ == "__main__":
    main()
