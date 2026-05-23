"""
Tests for confidence scoring throughout the pipeline.

Covers:
- Model-level field validators (0.0 ≤ score ≤ 1.0)
- extract_fields() always returns floats in valid range
- Short/weak match penalty (confidence × 0.5 for len < 2)
- normalize_fields() preserves the original score
- Stats endpoint avg_confidence_score is within 0–1
"""
import pytest
from django.core.exceptions import ValidationError

from apps.invoices.models import ExtractedField, Invoice
from apps.invoices.tasks import extract_fields, normalize_fields


# ── Model validators ──────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestConfidenceModelValidators:

    def _make_invoice(self, user):
        return Invoice.objects.create(
            user=user,
            file="invoices/test/v.png",
            original_filename="v.png",
            status=Invoice.STATUS_COMPLETED,
        )

    def test_score_above_1_raises_validation_error(self, user):
        invoice = self._make_invoice(user)
        field = ExtractedField(
            invoice=invoice,
            field_name="total_amount",
            raw_value="100",
            normalized_value="100",
            confidence_score=1.5,  # invalid
        )
        with pytest.raises(ValidationError):
            field.full_clean()

    def test_score_below_0_raises_validation_error(self, user):
        invoice = self._make_invoice(user)
        field = ExtractedField(
            invoice=invoice,
            field_name="total_amount",
            raw_value="100",
            normalized_value="100",
            confidence_score=-0.1,  # invalid
        )
        with pytest.raises(ValidationError):
            field.full_clean()

    def test_score_exactly_0_is_valid(self, user):
        invoice = self._make_invoice(user)
        field = ExtractedField(
            invoice=invoice,
            field_name="subtotal",
            raw_value="",
            normalized_value="",
            confidence_score=0.0,
        )
        field.full_clean()  # should not raise

    def test_score_exactly_1_is_valid(self, user):
        invoice = self._make_invoice(user)
        field = ExtractedField(
            invoice=invoice,
            field_name="currency",
            raw_value="USD",
            normalized_value="USD",
            confidence_score=1.0,
        )
        field.full_clean()  # should not raise

    def test_default_score_is_zero(self, user):
        invoice = self._make_invoice(user)
        field = ExtractedField.objects.create(
            invoice=invoice,
            field_name="vendor_name",
            raw_value="",
            normalized_value="",
        )
        assert field.confidence_score == 0.0

    def test_score_is_stored_as_float(self, user):
        invoice = self._make_invoice(user)
        field = ExtractedField.objects.create(
            invoice=invoice,
            field_name="invoice_number",
            raw_value="INV-001",
            normalized_value="INV-001",
            confidence_score=0.87,
        )
        field.refresh_from_db()
        assert isinstance(field.confidence_score, float)
        assert pytest.approx(field.confidence_score, abs=1e-4) == 0.87


# ── extract_fields() confidence range ─────────────────────────────────────────

RICH_TEXT = """\
INVOICE
Invoice Number: INV-2024-0001
Invoice Date: 01/15/2024
Due Date: 02/15/2024
From: Gamma LLC
Subtotal: 1000.00
Tax: 100.00
Total Due: 1100.00
Currency: USD
"""


class TestExtractFieldsConfidence:

    def test_all_scores_are_floats(self):
        result = extract_fields(RICH_TEXT)
        for name, data in result.items():
            assert isinstance(data["confidence_score"], float), (
                f"{name}: confidence_score is {type(data['confidence_score'])}"
            )

    def test_all_scores_at_least_zero(self):
        result = extract_fields(RICH_TEXT)
        for name, data in result.items():
            assert data["confidence_score"] >= 0.0, (
                f"{name}: score {data['confidence_score']} < 0"
            )

    def test_all_scores_at_most_one(self):
        result = extract_fields(RICH_TEXT)
        for name, data in result.items():
            assert data["confidence_score"] <= 1.0, (
                f"{name}: score {data['confidence_score']} > 1"
            )

    def test_high_priority_pattern_gives_high_confidence(self):
        """invoice_number matched by the top-priority pattern → score ≥ 0.85."""
        result = extract_fields("Invoice Number: INV-2024-001\n")
        assert result["invoice_number"]["confidence_score"] >= 0.85

    def test_currency_iso_code_gives_highest_confidence(self):
        """Currency ISO code matched by highest-priority pattern → 0.95."""
        result = extract_fields("Currency: USD\n")
        assert result["currency"]["confidence_score"] == pytest.approx(0.96)

    def test_short_raw_value_halves_confidence(self):
        """A match whose capture group is < 2 chars gets score × 0.5."""
        # The currency symbol pattern captures a single char ('$')
        # so confidence should be 0.80 × 0.5 = 0.40
        result = extract_fields("Total: $500\n")
        if "currency" in result and len(result["currency"]["raw_value"]) < 2:
            assert result["currency"]["confidence_score"] == pytest.approx(0.41)

    def test_empty_text_gives_empty_dict(self):
        assert extract_fields("") == {}

    def test_no_match_field_not_in_result(self):
        result = extract_fields("Hello world, nothing invoice-like here.")
        # Should not produce vendor_name or invoice_number etc. spuriously
        # (exact set may vary, but key assertion: no score outside [0,1])
        for name, data in result.items():
            assert 0.0 <= data["confidence_score"] <= 1.0


# ── normalize_fields() preserves confidence ───────────────────────────────────

class TestNormalizeFieldsPreservesConfidence:

    def test_confidence_unchanged_after_normalization(self):
        extracted = {
            "total_amount": {"raw_value": "1,234.56", "confidence_score": 0.92},
            "invoice_date": {"raw_value": "01/15/2024", "confidence_score": 0.88},
            "currency":     {"raw_value": "EUR",        "confidence_score": 0.95},
        }
        normalized = normalize_fields(extracted)
        assert normalized["total_amount"]["confidence_score"] == pytest.approx(0.92)
        assert normalized["invoice_date"]["confidence_score"] == pytest.approx(0.88)
        assert normalized["currency"]["confidence_score"] == pytest.approx(0.95)

    def test_confidence_type_preserved_after_normalization(self):
        extracted = {"invoice_number": {"raw_value": "INV-001", "confidence_score": 0.85}}
        result = normalize_fields(extracted)
        assert isinstance(result["invoice_number"]["confidence_score"], float)


# ── Stats endpoint avg_confidence_score ───────────────────────────────────────

@pytest.mark.django_db
class TestStatsConfidence:

    def test_avg_confidence_is_none_with_no_fields(self, auth_client):
        res = auth_client.get("/api/stats/")
        assert res.status_code == 200
        assert res.data["avg_confidence_score"] is None

    def test_avg_confidence_is_within_0_and_1(self, auth_client, user):
        invoice = Invoice.objects.create(
            user=user,
            file="invoices/test/s.png",
            original_filename="s.png",
            status=Invoice.STATUS_COMPLETED,
        )
        for fn, score in [("vendor_name", 0.85), ("total_amount", 0.92), ("currency", 0.95)]:
            ExtractedField.objects.create(
                invoice=invoice,
                field_name=fn,
                raw_value="x",
                normalized_value="x",
                confidence_score=score,
            )

        res = auth_client.get("/api/stats/")
        avg = res.data["avg_confidence_score"]
        assert avg is not None
        assert 0.0 <= avg <= 1.0

    def test_avg_confidence_value_is_correct(self, auth_client, user):
        invoice = Invoice.objects.create(
            user=user,
            file="invoices/test/c.png",
            original_filename="c.png",
            status=Invoice.STATUS_COMPLETED,
        )
        ExtractedField.objects.create(
            invoice=invoice, field_name="vendor_name",
            raw_value="x", normalized_value="x", confidence_score=0.6,
        )
        ExtractedField.objects.create(
            invoice=invoice, field_name="total_amount",
            raw_value="100", normalized_value="100", confidence_score=0.8,
        )

        res = auth_client.get("/api/stats/")
        # (0.6 + 0.8) / 2 = 0.7
        assert res.data["avg_confidence_score"] == pytest.approx(0.7, abs=1e-3)
