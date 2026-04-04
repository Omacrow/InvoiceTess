"""
Root conftest.py — shared fixtures for all backend tests.
Pillow (already in requirements.txt) generates realistic invoice images
in-memory so no binary files need to be committed.
"""
import io

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageDraw
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

# ── Invoice text used in generated images ────────────────────────────────────

INVOICE_TEXT_LINES = [
    "INVOICE",
    "",
    "From: Acme Corporation",
    "123 Business Ave, Suite 400",
    "New York, NY 10001",
    "",
    "Bill To:",
    "Beta Industries Ltd",
    "456 Client Road, Chicago, IL 60601",
    "",
    "Invoice Number: INV-2024-0042",
    "Invoice Date:   01/15/2024",
    "Due Date:       02/15/2024",
    "",
    "Description                    Qty    Unit Price    Amount",
    "Web Development Services        10     150.00        1500.00",
    "Design Consultation              5     200.00        1000.00",
    "Server Hosting (annual)          1     500.00         500.00",
    "",
    "Subtotal:      3000.00",
    "Tax (10%):      300.00",
    "",
    "Total Due:    $3,300.00",
    "",
    "Currency: USD",
    "",
    "Payment terms: Net 30",
    "Bank: First National — Account: 0042-8888",
]

EURO_INVOICE_LINES = [
    "RECHNUNG / INVOICE",
    "",
    "From: Berlin GmbH",
    "Hauptstrasse 42, 10115 Berlin",
    "",
    "Invoice No:     RE-2024-001",
    "Invoice Date:   15/01/2024",
    "Due Date:       14/02/2024",
    "",
    "Description            Qty    Price       Total",
    "Software Licence         1    850.00      850.00",
    "Support Package          1    150.00      150.00",
    "",
    "Subtotal:     1000.00",
    "VAT (19%):     190.00",
    "Total Due:    1190.00",
    "",
    "Currency: EUR",
]

MINIMAL_INVOICE_LINES = [
    "INVOICE",
    "Invoice Number: INV-MIN-001",
    "Invoice Date: 03/10/2024",
    "Total Due: $4,320.50",
    "Subtotal: $4,000.00",
    "Tax: $320.50",
    "Currency: USD",
]


# ── Image factory ─────────────────────────────────────────────────────────────

def build_invoice_image(lines: list[str], fmt: str = "PNG", size=(800, 1100)) -> bytes:
    """Draw invoice text onto a white canvas; return compressed bytes."""
    img = Image.new("RGB", size, color=(255, 255, 255))
    draw = ImageDraw.Draw(img)

    # Simple header block
    draw.rectangle([30, 30, size[0] - 30, 120], outline=(0, 102, 102), width=2)
    draw.text((50, 55), "invoice.ai", fill=(0, 102, 102))

    y = 140
    for line in lines:
        draw.text((50, y), line, fill=(0, 0, 0))
        y += 22

    # Footer rule
    draw.line([(30, size[1] - 60), (size[0] - 30, size[1] - 60)], fill=(180, 180, 180), width=1)
    draw.text((50, size[1] - 45), "Thank you for your business.", fill=(120, 120, 120))

    buf = io.BytesIO()
    if fmt.upper() == "JPEG":
        img = img.convert("RGB")
        img.save(buf, format="JPEG", quality=90)
    else:
        img.save(buf, format="PNG")
    return buf.getvalue()


# ── Database fixtures ─────────────────────────────────────────────────────────

@pytest.fixture
def user(db):
    User = get_user_model()
    return User.objects.create_user(
        username="testuser",
        email="test@example.com",
        password="pass1234!",
    )


@pytest.fixture
def other_user(db):
    User = get_user_model()
    return User.objects.create_user(
        username="otheruser",
        email="other@example.com",
        password="pass1234!",
    )


# ── API client fixtures ───────────────────────────────────────────────────────

@pytest.fixture
def auth_client(user):
    client = APIClient()
    token = RefreshToken.for_user(user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token.access_token}")
    return client


@pytest.fixture
def other_auth_client(other_user):
    client = APIClient()
    token = RefreshToken.for_user(other_user)
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {token.access_token}")
    return client


@pytest.fixture
def anon_client():
    return APIClient()


# ── File fixtures ─────────────────────────────────────────────────────────────

@pytest.fixture
def sample_png():
    """Pillow-generated PNG invoice (standard US format)."""
    data = build_invoice_image(INVOICE_TEXT_LINES, fmt="PNG")
    return SimpleUploadedFile("invoice_us.png", data, content_type="image/png")


@pytest.fixture
def sample_jpg():
    """Pillow-generated JPEG invoice (European format)."""
    data = build_invoice_image(EURO_INVOICE_LINES, fmt="JPEG")
    return SimpleUploadedFile("invoice_eu.jpg", data, content_type="image/jpeg")


@pytest.fixture
def sample_png_minimal():
    """Minimal Pillow-generated PNG with fewest fields."""
    data = build_invoice_image(MINIMAL_INVOICE_LINES, fmt="PNG")
    return SimpleUploadedFile("invoice_minimal.png", data, content_type="image/png")


@pytest.fixture
def minimal_pdf():
    """Smallest structurally-valid PDF (no actual content — tests file-type gating only)."""
    data = b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF"
    return SimpleUploadedFile("invoice.pdf", data, content_type="application/pdf")
