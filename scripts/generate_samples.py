#!/usr/bin/env python
"""
Generate three synthetic sample invoices for manual demo / testing.

  sample_invoices/sample_digital.pdf   — clean digital PDF (pdfplumber path)
  sample_invoices/sample_scanned.png   — slight rotation + noise (OCR path)
  sample_invoices/sample_photo.jpg     — perspective skew (OCR path)

Usage (from repo root):
    pip install Pillow fpdf2 numpy
    python scripts/generate_samples.py
"""
from __future__ import annotations

import io
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(os.path.dirname(HERE), 'sample_invoices')

try:
    from PIL import Image, ImageDraw, ImageFilter, ImageFont
except ImportError:
    print("Pillow is required:  pip install Pillow")
    sys.exit(1)

try:
    import numpy as np
except ImportError:
    print("numpy is required:  pip install numpy")
    sys.exit(1)

# ── Colour palette ─────────────────────────────────────────────────────────────
TEAL = (0, 102, 102)
TEAL_LIGHT = (0, 153, 153)
BLACK = (30, 41, 56)
DARK_GRAY = (80, 80, 80)
GRAY = (140, 140, 140)
LIGHT_GRAY = (220, 220, 220)
WHITE = (255, 255, 255)
CREAM = (250, 248, 245)

W, H = 1000, 1400
MARGIN = 70


def _font(size: int):
    for name in ("DejaVuSansMono.ttf", "LiberationMono-Regular.ttf",
                 "Courier New.ttf", "cour.ttf", "FreeMono.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except (IOError, OSError):
            continue
    return ImageFont.load_default()


def _draw_base_invoice(
    vendor_name, vendor_addr, client_name, client_addr,
    inv_number, inv_date, due_date,
    items, subtotal, tax_label, tax, total, currency, notes="",
) -> Image.Image:
    img = Image.new("RGB", (W, H), CREAM)
    draw = ImageDraw.Draw(img)

    f_title = _font(32)
    f_large = _font(20)
    f_medium = _font(14)
    f_body = _font(12)
    f_small = _font(10)
    f_tiny = _font(9)

    # Header bar
    draw.rectangle([0, 0, W, 110], fill=TEAL)
    draw.text((MARGIN, 32), "invoice", fill=WHITE, font=f_title)
    draw.text((MARGIN + 152, 38), ".ai", fill=TEAL_LIGHT, font=f_large)
    draw.text((W - 200, 40), "INVOICE", fill=WHITE, font=f_large)

    y = 130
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

    draw.line([(MARGIN, y), (W - MARGIN, y)], fill=LIGHT_GRAY, width=1)
    y += 14
    for label, value in [
        ("Invoice Number:", inv_number),
        ("Invoice Date:", inv_date),
        ("Due Date:", due_date),
        ("Currency:", currency),
    ]:
        draw.text((MARGIN, y), label, fill=GRAY, font=f_body)
        draw.text((MARGIN + 170, y), value, fill=BLACK, font=f_medium)
        y += 22
    y += 16
    draw.line([(MARGIN, y), (W - MARGIN, y)], fill=LIGHT_GRAY, width=1)
    y += 20

    col = [MARGIN, W - 370, W - 260, W - 150, W - MARGIN - 10]
    draw.rectangle([MARGIN - 6, y - 6, W - MARGIN + 6, y + 22], fill=TEAL)
    for i, h in enumerate(["Description", "Qty", "Unit Price", "Amount"]):
        draw.text((col[i], y), h, fill=WHITE, font=f_medium)
    y += 32

    for idx, (desc, qty, price, amount) in enumerate(items):
        bg = (245, 243, 241) if idx % 2 == 0 else CREAM
        draw.rectangle([MARGIN - 6, y - 4, W - MARGIN + 6, y + 20], fill=bg)
        draw.text((col[0], y), desc, fill=BLACK, font=f_body)
        draw.text((col[1], y), qty, fill=DARK_GRAY, font=f_body)
        draw.text((col[2], y), price, fill=DARK_GRAY, font=f_body)
        draw.text((col[3], y), amount, fill=BLACK, font=f_medium)
        y += 26
    y += 20

    right = W - MARGIN - 220
    for label, value in [(f"Subtotal:", subtotal), (f"{tax_label}:", tax)]:
        draw.text((right, y), label, fill=GRAY, font=f_body)
        draw.text((right + 140, y), value, fill=BLACK, font=f_body)
        y += 22
    draw.line([(right, y), (W - MARGIN, y)], fill=TEAL, width=2)
    y += 10
    draw.text((right, y), "Total Due:", fill=TEAL, font=f_medium)
    draw.text((right + 140, y), total, fill=TEAL, font=f_large)
    y += 50

    if notes:
        draw.text((MARGIN, y), "Notes:", fill=GRAY, font=f_small)
        y += 18
        draw.text((MARGIN, y), notes, fill=DARK_GRAY, font=f_body)

    draw.rectangle([0, H - 70, W, H], fill=TEAL)
    draw.text((MARGIN, H - 48), "Payment terms: Net 30  |  Bank transfer only",
              fill=WHITE, font=f_small)
    draw.text((MARGIN, H - 28), "invoice.ai — AI-powered invoice processing",
              fill=TEAL_LIGHT, font=f_tiny)
    draw.text((W - 200, H - 38), "Thank you!", fill=WHITE, font=f_body)

    return img


# ── Common invoice data ────────────────────────────────────────────────────────
_BASE_KWARGS = dict(
    vendor_name="Acme Corporation",
    vendor_addr=["123 Business Ave, Suite 400", "New York, NY 10001  USA", "EIN: 12-3456789"],
    client_name="Beta Industries Ltd",
    client_addr=["456 Client Road", "Chicago, IL 60601  USA"],
    inv_number="INV-2024-0042",
    inv_date="01/15/2024",
    due_date="02/15/2024",
    items=[
        ("Web Development Services", "10", "150.00", "1,500.00"),
        ("UI/UX Design Consultation", "5", "200.00", "1,000.00"),
        ("Cloud Hosting (annual)", "1", "500.00", "500.00"),
    ],
    subtotal="3,000.00",
    tax_label="Tax (10%)",
    tax="300.00",
    total="$3,300.00",
    currency="USD",
    notes="Please include invoice number on your bank transfer.",
)


# ── Sample A: Digital PDF ──────────────────────────────────────────────────────
def generate_digital_pdf(path: str) -> None:
    try:
        from fpdf import FPDF
    except ImportError:
        print("  fpdf2 not installed — skipping PDF. Run: pip install fpdf2")
        return

    pdf = FPDF()
    pdf.add_page()
    pdf.set_margins(20, 20, 20)

    # Header
    pdf.set_fill_color(0, 102, 102)
    pdf.rect(0, 0, 210, 35, 'F')
    pdf.set_font("Courier", "B", 22)
    pdf.set_text_color(255, 255, 255)
    pdf.set_xy(20, 10)
    pdf.cell(0, 14, "invoice.ai", ln=False)
    pdf.set_font("Courier", "", 18)
    pdf.set_xy(140, 12)
    pdf.cell(0, 10, "INVOICE")

    pdf.set_text_color(30, 41, 56)
    y = 45

    def row(label, value, yl=None):
        nonlocal y
        yy = yl if yl is not None else y
        pdf.set_font("Courier", "", 9)
        pdf.set_text_color(140, 140, 140)
        pdf.set_xy(20, yy)
        pdf.cell(40, 6, label)
        pdf.set_font("Courier", "B", 10)
        pdf.set_text_color(30, 41, 56)
        pdf.set_xy(60, yy)
        pdf.cell(0, 6, value)
        if yl is None:
            y += 7

    # Vendor block
    pdf.set_font("Courier", "", 9)
    pdf.set_text_color(140, 140, 140)
    pdf.set_xy(20, y)
    pdf.cell(40, 6, "From:")
    pdf.set_font("Courier", "B", 11)
    pdf.set_text_color(30, 41, 56)
    pdf.set_xy(60, y)
    pdf.cell(0, 6, _BASE_KWARGS['vendor_name'])
    y += 7
    pdf.set_font("Courier", "", 9)
    pdf.set_text_color(80, 80, 80)
    for line in _BASE_KWARGS['vendor_addr']:
        pdf.set_xy(60, y)
        pdf.cell(0, 5, line)
        y += 6
    y += 4

    pdf.set_font("Courier", "", 9)
    pdf.set_text_color(140, 140, 140)
    pdf.set_xy(20, y)
    pdf.cell(40, 6, "Bill To:")
    pdf.set_font("Courier", "B", 11)
    pdf.set_text_color(30, 41, 56)
    pdf.set_xy(60, y)
    pdf.cell(0, 6, _BASE_KWARGS['client_name'])
    y += 7
    pdf.set_font("Courier", "", 9)
    pdf.set_text_color(80, 80, 80)
    for line in _BASE_KWARGS['client_addr']:
        pdf.set_xy(60, y)
        pdf.cell(0, 5, line)
        y += 6
    y += 6

    # Metadata
    pdf.set_draw_color(220, 220, 220)
    pdf.line(20, y, 190, y)
    y += 4
    row("Invoice Number:", _BASE_KWARGS['inv_number'])
    row("Invoice Date:", _BASE_KWARGS['inv_date'])
    row("Due Date:", _BASE_KWARGS['due_date'])
    row("Currency:", _BASE_KWARGS['currency'])
    y += 4
    pdf.line(20, y, 190, y)
    y += 6

    # Line items table header
    pdf.set_fill_color(0, 102, 102)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Courier", "B", 10)
    pdf.set_xy(20, y)
    pdf.cell(80, 8, "Description", fill=True)
    pdf.cell(20, 8, "Qty", fill=True)
    pdf.cell(35, 8, "Unit Price", fill=True)
    pdf.cell(35, 8, "Amount", fill=True, ln=True)
    y += 8

    pdf.set_text_color(30, 41, 56)
    for idx, (desc, qty, price, amount) in enumerate(_BASE_KWARGS['items']):
        fill_c = (245, 243, 241) if idx % 2 == 0 else (250, 248, 245)
        pdf.set_fill_color(*fill_c)
        pdf.set_font("Courier", "", 9)
        pdf.set_xy(20, y)
        pdf.cell(80, 7, desc, fill=True)
        pdf.cell(20, 7, qty, fill=True)
        pdf.cell(35, 7, price, fill=True)
        pdf.set_font("Courier", "B", 9)
        pdf.cell(35, 7, amount, fill=True, ln=True)
        y += 7
    y += 6

    # Totals
    pdf.set_font("Courier", "", 9)
    pdf.set_text_color(140, 140, 140)
    pdf.set_xy(130, y)
    pdf.cell(30, 6, "Subtotal:")
    pdf.set_text_color(30, 41, 56)
    pdf.set_xy(160, y)
    pdf.cell(0, 6, _BASE_KWARGS['subtotal'])
    y += 7
    pdf.set_text_color(140, 140, 140)
    pdf.set_xy(130, y)
    pdf.cell(30, 6, f"{_BASE_KWARGS['tax_label']}:")
    pdf.set_text_color(30, 41, 56)
    pdf.set_xy(160, y)
    pdf.cell(0, 6, _BASE_KWARGS['tax'])
    y += 8
    pdf.set_draw_color(0, 102, 102)
    pdf.line(130, y, 190, y)
    y += 3
    pdf.set_font("Courier", "B", 13)
    pdf.set_text_color(0, 102, 102)
    pdf.set_xy(130, y)
    pdf.cell(30, 8, "Total Due:")
    pdf.set_xy(160, y)
    pdf.cell(0, 8, _BASE_KWARGS['total'])
    y += 14

    pdf.set_font("Courier", "", 8)
    pdf.set_text_color(80, 80, 80)
    pdf.set_xy(20, y)
    pdf.cell(0, 5, f"Notes: {_BASE_KWARGS['notes']}")

    # Footer
    pdf.set_fill_color(0, 102, 102)
    pdf.rect(0, 270, 210, 27, 'F')
    pdf.set_font("Courier", "", 8)
    pdf.set_text_color(255, 255, 255)
    pdf.set_xy(20, 274)
    pdf.cell(0, 5, "Payment terms: Net 30  |  Bank transfer only")
    pdf.set_text_color(0, 153, 153)
    pdf.set_xy(20, 281)
    pdf.cell(0, 5, "invoice.ai — AI-powered invoice processing")
    pdf.set_text_color(255, 255, 255)
    pdf.set_xy(155, 277)
    pdf.cell(0, 5, "Thank you!")

    pdf.output(path)
    print(f"  OK  {os.path.basename(path)}  (digital PDF)")


# ── Sample B: Noisy scanned PNG ────────────────────────────────────────────────
def generate_scanned_png(path: str) -> None:
    img = _draw_base_invoice(**_BASE_KWARGS)

    # Slight rotation (3.5 degrees)
    img = img.rotate(3.5, expand=True, fillcolor=CREAM)

    # Add Gaussian noise
    arr = np.array(img, dtype=np.float32)
    rng = np.random.default_rng(42)
    noise = rng.normal(0, 12, arr.shape)
    arr = np.clip(arr + noise, 0, 255).astype(np.uint8)
    img = Image.fromarray(arr)

    # Slight blur to simulate scan softness
    img = img.filter(ImageFilter.GaussianBlur(radius=0.6))

    buf = io.BytesIO()
    img.save(buf, format="PNG", optimize=True)
    data = buf.getvalue()
    with open(path, "wb") as f:
        f.write(data)
    print(f"  OK  {os.path.basename(path)}  ({len(data):,} bytes, noisy+rotated)")


# ── Sample C: Perspective-skewed JPG ──────────────────────────────────────────
def generate_photo_jpg(path: str) -> None:
    img = _draw_base_invoice(**_BASE_KWARGS)

    # Perspective transform: slight keystone (phone photo from an angle)
    w, h = img.size
    # Source quad (original corners)
    src = [(0, 0), (w, 0), (w, h), (0, h)]
    # Destination quad (skewed — top compressed left, bottom expanded right)
    margin_x = int(w * 0.06)
    margin_y = int(h * 0.04)
    dst = [
        (margin_x, margin_y),           # top-left  slightly inward
        (w - int(margin_x * 0.3), 0),   # top-right pushed up
        (w, h - margin_y),              # bottom-right
        (0, h),                         # bottom-left stays
    ]

    # Compute 8-coefficient perspective matrix
    def _find_coeffs(pa, pb):
        matrix = []
        for p1, p2 in zip(pa, pb):
            matrix.append([p1[0], p1[1], 1, 0, 0, 0, -p2[0] * p1[0], -p2[0] * p1[1]])
            matrix.append([0, 0, 0, p1[0], p1[1], 1, -p2[1] * p1[0], -p2[1] * p1[1]])
        A = np.matrix(matrix, dtype=float)
        B = np.array([p2[i] for p2 in pb for i in range(2)], dtype=float)
        res = np.linalg.solve(A, B)
        return list(np.array(res).flatten())

    coeffs = _find_coeffs(dst, src)
    img = img.transform((w, h), Image.PERSPECTIVE, coeffs, Image.BICUBIC)

    # Add very light noise + slight warmth tint (phone photo feel)
    arr = np.array(img, dtype=np.float32)
    rng = np.random.default_rng(7)
    noise = rng.normal(0, 6, arr.shape)
    arr[:, :, 0] = np.clip(arr[:, :, 0] + noise[:, :, 0] + 4, 0, 255)  # R +4
    arr[:, :, 1] = np.clip(arr[:, :, 1] + noise[:, :, 1] + 2, 0, 255)  # G +2
    arr[:, :, 2] = np.clip(arr[:, :, 2] + noise[:, :, 2], 0, 255)
    img = Image.fromarray(arr.astype(np.uint8))

    buf = io.BytesIO()
    img = img.convert("RGB")
    img.save(buf, format="JPEG", quality=88)
    data = buf.getvalue()
    with open(path, "wb") as f:
        f.write(data)
    print(f"  OK  {os.path.basename(path)}  ({len(data):,} bytes, perspective-skewed)")


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    print(f"Writing sample invoices to: {OUT_DIR}\n")

    generate_digital_pdf(os.path.join(OUT_DIR, "sample_digital.pdf"))
    generate_scanned_png(os.path.join(OUT_DIR, "sample_scanned.png"))
    generate_photo_jpg(os.path.join(OUT_DIR, "sample_photo.jpg"))

    print("\nDone.")


if __name__ == "__main__":
    main()
