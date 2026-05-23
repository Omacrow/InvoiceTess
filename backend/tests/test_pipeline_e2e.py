"""
End-to-end pipeline tests.

Stages 1–3 (load/preprocess/OCR) are mocked so the suite runs without
Tesseract or OpenCV being installed. Stages 4–6 (extract/normalize/save)
run against real code and a real (SQLite in-memory) database.

Pipeline flow: upload → CELERY_TASK_ALWAYS_EAGER → extract → normalize → save → export
"""
from unittest.mock import patch

import pytest

from apps.invoices.models import ExtractedField, Invoice, ProcessingLog

UPLOAD_URL = "/api/invoices/upload/"

# OCR text returned by the mocked _run_ocr; realistic enough to trigger
# several regex patterns in extract_fields().
_OCR_TEXT = """\
INVOICE

From: Mocked Corp
1 Test Street, Boston, MA 02101

Invoice Number: INV-2024-MOCK
Invoice Date: 01/15/2024
Due Date: 02/15/2024

Description                     Qty    Unit Price    Amount
Development Services              5     300.00        1500.00
QA Testing                        2     200.00         400.00

Subtotal:    1900.00
Tax (10%):    190.00
Total Due:   2090.00

Currency: USD
"""

_MOCK_LOAD = "apps.invoices.tasks._load_images"
_MOCK_PRE = "apps.invoices.tasks._preprocess"
_MOCK_OCR = "apps.invoices.tasks._run_ocr"
_MOCK_PP = "apps.invoices.tasks._ppstructure_tables"


@pytest.fixture(autouse=True)
def _no_ppstructure():
    """Prevent PPStructure model downloads in all pipeline tests."""
    with patch(_MOCK_PP, return_value=[]):
        yield


def _patch_ocr(mock_ocr, mock_pre, mock_load):
    """Set consistent return values for the three mocked pipeline helpers."""
    mock_load.return_value = ["_fake_image_array_"]
    mock_pre.return_value = "_fake_preprocessed_"
    mock_ocr.return_value = (_OCR_TEXT, [])


# ── Happy-path e2e ────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestPipelineE2E:

    @patch(_MOCK_OCR)
    @patch(_MOCK_PRE)
    @patch(_MOCK_LOAD)
    def test_upload_triggers_completed_status(self, ml, mp, mo, auth_client, sample_png):
        """Upload + eager task → invoice reaches COMPLETED in the DB."""
        _patch_ocr(mo, mp, ml)

        res = auth_client.post(UPLOAD_URL, {"file": sample_png}, format="multipart")
        assert res.status_code == 201

        invoice = Invoice.objects.get(pk=res.data["id"])
        assert invoice.status == Invoice.STATUS_COMPLETED

    @patch(_MOCK_OCR)
    @patch(_MOCK_PRE)
    @patch(_MOCK_LOAD)
    def test_processed_at_is_set(self, ml, mp, mo, auth_client, sample_png):
        """processed_at is stamped after the pipeline completes."""
        _patch_ocr(mo, mp, ml)

        res = auth_client.post(UPLOAD_URL, {"file": sample_png}, format="multipart")
        invoice = Invoice.objects.get(pk=res.data["id"])
        assert invoice.processed_at is not None

    @patch(_MOCK_OCR)
    @patch(_MOCK_PRE)
    @patch(_MOCK_LOAD)
    def test_fields_are_saved_to_db(self, ml, mp, mo, auth_client, sample_png):
        """After pipeline, at least one ExtractedField row exists per invoice."""
        _patch_ocr(mo, mp, ml)

        res = auth_client.post(UPLOAD_URL, {"file": sample_png}, format="multipart")
        invoice_id = res.data["id"]

        assert ExtractedField.objects.filter(invoice_id=invoice_id).count() > 0

    @patch(_MOCK_OCR)
    @patch(_MOCK_PRE)
    @patch(_MOCK_LOAD)
    def test_all_nine_field_slots_created(self, ml, mp, mo, auth_client, sample_png):
        """bulk_create writes a row for every EXTRACTABLE_FIELDS name (9 total)."""
        _patch_ocr(mo, mp, ml)

        res = auth_client.post(UPLOAD_URL, {"file": sample_png}, format="multipart")
        invoice_id = res.data["id"]

        # The task calls bulk_create for all 9 field names
        assert ExtractedField.objects.filter(invoice_id=invoice_id).count() == 9

    @patch(_MOCK_OCR)
    @patch(_MOCK_PRE)
    @patch(_MOCK_LOAD)
    def test_confidence_scores_in_valid_range(self, ml, mp, mo, auth_client, sample_png):
        """Every saved field has 0.0 ≤ confidence_score ≤ 1.0."""
        _patch_ocr(mo, mp, ml)

        res = auth_client.post(UPLOAD_URL, {"file": sample_png}, format="multipart")
        invoice_id = res.data["id"]

        for field in ExtractedField.objects.filter(invoice_id=invoice_id):
            assert 0.0 <= field.confidence_score <= 1.0, (
                f"{field.field_name}: score={field.confidence_score} out of range"
            )

    @patch(_MOCK_OCR)
    @patch(_MOCK_PRE)
    @patch(_MOCK_LOAD)
    def test_all_pipeline_stages_logged(self, ml, mp, mo, auth_client, sample_png):
        """A ProcessingLog entry is written for each of the 6 pipeline stages + upload."""
        _patch_ocr(mo, mp, ml)

        res = auth_client.post(UPLOAD_URL, {"file": sample_png}, format="multipart")
        invoice_id = res.data["id"]

        logged = set(
            ProcessingLog.objects.filter(invoice_id=invoice_id)
            .values_list("stage", flat=True)
        )
        for stage in ("upload", "load", "preprocess", "ocr", "extract", "normalize", "save"):
            assert stage in logged, f"Missing ProcessingLog for stage: {stage}"

    # ── Detail endpoint ──────────────────────────────────────────────────────

    @patch(_MOCK_OCR)
    @patch(_MOCK_PRE)
    @patch(_MOCK_LOAD)
    def test_detail_endpoint_returns_extracted_fields(self, ml, mp, mo, auth_client, sample_png):
        """GET /invoices/{id}/ includes extracted_fields in the response."""
        _patch_ocr(mo, mp, ml)

        res = auth_client.post(UPLOAD_URL, {"file": sample_png}, format="multipart")
        invoice_id = res.data["id"]

        detail = auth_client.get(f"/api/invoices/{invoice_id}/")
        assert detail.status_code == 200
        assert len(detail.data["extracted_fields"]) > 0

    @patch(_MOCK_OCR)
    @patch(_MOCK_PRE)
    @patch(_MOCK_LOAD)
    def test_detail_field_shape(self, ml, mp, mo, auth_client, sample_png):
        """Each extracted field in the detail response has the expected keys."""
        _patch_ocr(mo, mp, ml)

        res = auth_client.post(UPLOAD_URL, {"file": sample_png}, format="multipart")
        invoice_id = res.data["id"]

        detail = auth_client.get(f"/api/invoices/{invoice_id}/")
        for field in detail.data["extracted_fields"]:
            for key in ("id", "field_name", "raw_value", "normalized_value", "confidence_score"):
                assert key in field, f"Missing key '{key}' in field {field.get('field_name')}"

    # ── Export ───────────────────────────────────────────────────────────────

    @patch(_MOCK_OCR)
    @patch(_MOCK_PRE)
    @patch(_MOCK_LOAD)
    def test_export_json_returns_all_fields(self, ml, mp, mo, auth_client, sample_png):
        """JSON export contains all 9 field entries."""
        _patch_ocr(mo, mp, ml)

        res = auth_client.post(UPLOAD_URL, {"file": sample_png}, format="multipart")
        invoice_id = res.data["id"]

        export = auth_client.get(f"/api/invoices/{invoice_id}/export/")
        assert export.status_code == 200
        assert export.data["invoice_id"] == invoice_id
        assert len(export.data["extracted_fields"]) == 9

    @patch(_MOCK_OCR)
    @patch(_MOCK_PRE)
    @patch(_MOCK_LOAD)
    def test_export_csv_rows_match_fields(self, ml, mp, mo, auth_client, sample_png):
        """CSV export has a header row + one data row per extracted field."""
        _patch_ocr(mo, mp, ml)

        res = auth_client.post(UPLOAD_URL, {"file": sample_png}, format="multipart")
        invoice_id = res.data["id"]

        export = auth_client.get(f"/api/invoices/{invoice_id}/export/?export_format=csv")
        assert export.status_code == 200
        assert "text/csv" in export["Content-Type"]

        lines = export.content.decode("utf-8").splitlines()
        # Header + 9 data rows
        assert len(lines) == 10

    @patch(_MOCK_OCR)
    @patch(_MOCK_PRE)
    @patch(_MOCK_LOAD)
    def test_invoice_number_extracted_and_normalized(self, ml, mp, mo, auth_client, sample_png):
        """The OCR text fixture is rich enough that invoice_number is extracted."""
        _patch_ocr(mo, mp, ml)

        res = auth_client.post(UPLOAD_URL, {"file": sample_png}, format="multipart")
        invoice_id = res.data["id"]

        field = ExtractedField.objects.get(
            invoice_id=invoice_id, field_name="invoice_number"
        )
        assert "MOCK" in field.raw_value or "INV" in field.raw_value
        assert field.confidence_score > 0

    @patch(_MOCK_OCR)
    @patch(_MOCK_PRE)
    @patch(_MOCK_LOAD)
    def test_total_amount_normalized_to_float_string(self, ml, mp, mo, auth_client, sample_png):
        """total_amount normalized_value is parseable as a float."""
        _patch_ocr(mo, mp, ml)

        res = auth_client.post(UPLOAD_URL, {"file": sample_png}, format="multipart")
        invoice_id = res.data["id"]

        field = ExtractedField.objects.get(
            invoice_id=invoice_id, field_name="total_amount"
        )
        assert float(field.normalized_value) == pytest.approx(2090.0)

    @patch(_MOCK_OCR)
    @patch(_MOCK_PRE)
    @patch(_MOCK_LOAD)
    def test_invoice_date_normalized_to_iso(self, ml, mp, mo, auth_client, sample_png):
        """invoice_date normalized_value is in ISO 8601 YYYY-MM-DD format."""
        _patch_ocr(mo, mp, ml)

        res = auth_client.post(UPLOAD_URL, {"file": sample_png}, format="multipart")
        invoice_id = res.data["id"]

        field = ExtractedField.objects.get(
            invoice_id=invoice_id, field_name="invoice_date"
        )
        import re
        assert re.match(r"^\d{4}-\d{2}-\d{2}$", field.normalized_value), (
            f"Expected ISO date, got: {field.normalized_value}"
        )


# ── Failure path ──────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestPipelineFailure:

    @patch(_MOCK_OCR)
    @patch(_MOCK_PRE)
    @patch(_MOCK_LOAD)
    def test_ocr_failure_marks_invoice_failed(self, ml, mp, mo, db, user):
        """When OCR raises, invoice status is set to FAILED before retrying."""
        from apps.invoices.tasks import process_invoice

        ml.return_value = ["_fake_"]
        mp.return_value = "_preprocessed_"
        mo.side_effect = RuntimeError("tesseract not found")

        invoice = Invoice.objects.create(
            user=user,
            file="invoices/test/fake.png",
            original_filename="fake.png",
            status=Invoice.STATUS_PENDING,
        )

        # With CELERY_TASK_EAGER_PROPAGATES=True and max_retries=3 the task
        # eventually raises MaxRetriesExceededError after exhausting retries.
        with pytest.raises(Exception):
            process_invoice.apply(args=[invoice.pk])

        invoice.refresh_from_db()
        assert invoice.status == Invoice.STATUS_FAILED

    @patch(_MOCK_OCR)
    @patch(_MOCK_PRE)
    @patch(_MOCK_LOAD)
    def test_failure_log_is_written(self, ml, mp, mo, db, user):
        """A ProcessingLog entry recording the error stage is written on failure."""
        from apps.invoices.tasks import process_invoice

        ml.return_value = ["_fake_"]
        mp.return_value = "_preprocessed_"
        mo.side_effect = RuntimeError("OCR unavailable")

        invoice = Invoice.objects.create(
            user=user,
            file="invoices/test/fake.png",
            original_filename="fake.png",
            status=Invoice.STATUS_PENDING,
        )

        with pytest.raises(Exception):
            process_invoice.apply(args=[invoice.pk])

        assert ProcessingLog.objects.filter(
            invoice=invoice, stage="ocr"
        ).exists()
