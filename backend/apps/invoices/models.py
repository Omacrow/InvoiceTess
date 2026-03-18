from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from apps.core.models import User


class Invoice(models.Model):
    STATUS_PENDING = 'pending'
    STATUS_PROCESSING = 'processing'
    STATUS_COMPLETED = 'completed'
    STATUS_FAILED = 'failed'

    EXTRACTION_METHOD_PDF_TEXT = 'pdf_text'
    EXTRACTION_METHOD_OCR_PADDLE = 'ocr_paddle'

    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_PROCESSING, 'Processing'),
        (STATUS_COMPLETED, 'Completed'),
        (STATUS_FAILED, 'Failed'),
    ]

    EXTRACTION_METHOD_CHOICES = [
        (EXTRACTION_METHOD_PDF_TEXT, 'Digital PDF (pdfplumber)'),
        (EXTRACTION_METHOD_OCR_PADDLE, 'Scanned/Image (PaddleOCR)'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='invoices')
    file = models.FileField(upload_to='invoices/%Y/%m/')
    original_filename = models.CharField(max_length=255)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True,
    )
    extraction_method = models.CharField(
        max_length=20, choices=EXTRACTION_METHOD_CHOICES, blank=True, default='',
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'invoices'
        ordering = ['-uploaded_at']

    def __str__(self):
        return f"{self.original_filename} — {self.user.email}"


EXTRACTABLE_FIELDS = [
    ('vendor_name', 'Vendor Name'),
    ('invoice_number', 'Invoice Number'),
    ('invoice_date', 'Invoice Date'),
    ('due_date', 'Due Date'),
    ('subtotal', 'Subtotal'),
    ('tax_amount', 'Tax Amount'),
    ('total_amount', 'Total Amount'),
    ('currency', 'Currency'),
    ('line_items', 'Line Items'),
]


class ExtractedField(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='extracted_fields')
    field_name = models.CharField(max_length=50, choices=EXTRACTABLE_FIELDS, db_index=True)
    raw_value = models.TextField(blank=True)
    normalized_value = models.TextField(blank=True)
    json_value = models.JSONField(null=True, blank=True)
    confidence_score = models.FloatField(
        default=0.0,
        validators=[MinValueValidator(0.0), MaxValueValidator(1.0)],
    )
    is_verified = models.BooleanField(default=False)

    class Meta:
        db_table = 'extracted_fields'
        unique_together = [('invoice', 'field_name')]

    def __str__(self):
        return f"{self.invoice_id}:{self.field_name}"


class ProcessingLog(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name='logs')
    stage = models.CharField(max_length=100)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'processing_logs'
        ordering = ['created_at']

    def __str__(self):
        return f"{self.invoice_id}:{self.stage} @ {self.created_at}"
