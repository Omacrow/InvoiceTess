"""
Tests for the field-correction PATCH endpoint and its serializer semantics.

Covers scenarios not already present in apps/invoices/tests/test_api.py:
- Updating json_value (structured line-items field)
- Explicitly setting is_verified=False overrides the auto-verify default
- Response shape after a successful PATCH
- PATCH on wrong invoice/field combos returns 404
- Authentication guard
- Multiple sequential corrections accumulate correctly
"""
import pytest

from apps.invoices.models import ExtractedField, Invoice


def _invoice(user):
    return Invoice.objects.create(
        user=user,
        file="invoices/test/fc.pdf",
        original_filename="fc.pdf",
        status=Invoice.STATUS_COMPLETED,
    )


def _field(invoice, field_name="vendor_name", raw="Old Corp", norm="Old Corp", score=0.55):
    return ExtractedField.objects.create(
        invoice=invoice,
        field_name=field_name,
        raw_value=raw,
        normalized_value=norm,
        confidence_score=score,
        is_verified=False,
    )


def _url(invoice_pk, field_pk):
    return f"/api/invoices/{invoice_pk}/fields/{field_pk}/"


# ── Correction semantics ──────────────────────────────────────────────────────

@pytest.mark.django_db
class TestFieldCorrectionSemantics:

    def test_patch_normalized_value_persisted(self, auth_client, user):
        inv = _invoice(user)
        fld = _field(inv)

        auth_client.patch(_url(inv.pk, fld.pk), {"normalized_value": "New Corp"})

        fld.refresh_from_db()
        assert fld.normalized_value == "New Corp"

    def test_patch_auto_sets_is_verified_true(self, auth_client, user):
        inv = _invoice(user)
        fld = _field(inv)

        auth_client.patch(_url(inv.pk, fld.pk), {"normalized_value": "New Corp"})

        fld.refresh_from_db()
        assert fld.is_verified is True

    def test_patch_can_explicitly_set_verified_false(self, auth_client, user):
        """Caller can override the auto-verify default by passing is_verified=False."""
        inv = _invoice(user)
        fld = _field(inv)

        auth_client.patch(
            _url(inv.pk, fld.pk),
            {"normalized_value": "Uncertain Corp", "is_verified": False},
        )

        fld.refresh_from_db()
        assert fld.is_verified is False
        assert fld.normalized_value == "Uncertain Corp"

    def test_patch_json_value_for_line_items(self, auth_client, user):
        """json_value field can be updated (e.g., corrected line-items list)."""
        inv = _invoice(user)
        fld = ExtractedField.objects.create(
            invoice=inv,
            field_name="line_items",
            raw_value="[]",
            normalized_value="[]",
            json_value=[],
            confidence_score=0.60,
        )

        new_items = [
            {"description": "Widget", "quantity": "2", "unit_price": "50.00", "amount": "100.00"},
        ]
        auth_client.patch(_url(inv.pk, fld.pk), {"json_value": new_items}, format="json")

        fld.refresh_from_db()
        assert fld.json_value == new_items
        assert fld.is_verified is True

    def test_multiple_sequential_corrections(self, auth_client, user):
        """Each PATCH replaces normalized_value; raw_value is never modified."""
        inv = _invoice(user)
        fld = _field(inv, raw="Typo Inc", norm="Typo Inc")

        auth_client.patch(_url(inv.pk, fld.pk), {"normalized_value": "Corrected Inc"})
        auth_client.patch(_url(inv.pk, fld.pk), {"normalized_value": "Final Corp"})

        fld.refresh_from_db()
        assert fld.normalized_value == "Final Corp"
        assert fld.raw_value == "Typo Inc"  # never changed

    def test_raw_value_is_read_only(self, auth_client, user):
        """Attempting to PATCH raw_value is silently ignored by the serializer."""
        inv = _invoice(user)
        fld = _field(inv, raw="Original Raw")

        auth_client.patch(
            _url(inv.pk, fld.pk),
            {"normalized_value": "New Norm", "raw_value": "Injected"},
        )

        fld.refresh_from_db()
        assert fld.raw_value == "Original Raw"


# ── Response shape ────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestFieldCorrectionResponse:

    def test_patch_returns_200(self, auth_client, user):
        inv = _invoice(user)
        fld = _field(inv)

        res = auth_client.patch(_url(inv.pk, fld.pk), {"normalized_value": "Updated"})
        assert res.status_code == 200

    def test_patch_response_contains_required_keys(self, auth_client, user):
        inv = _invoice(user)
        fld = _field(inv)

        res = auth_client.patch(_url(inv.pk, fld.pk), {"normalized_value": "Updated"})

        for key in (
            "id", "field_name", "raw_value", "normalized_value", "confidence_score", "is_verified"
        ):
            assert key in res.data, f"Missing key: {key}"

    def test_patch_response_reflects_new_normalized_value(self, auth_client, user):
        inv = _invoice(user)
        fld = _field(inv)

        res = auth_client.patch(_url(inv.pk, fld.pk), {"normalized_value": "Reflected Corp"})
        assert res.data["normalized_value"] == "Reflected Corp"

    def test_patch_response_reflects_is_verified(self, auth_client, user):
        inv = _invoice(user)
        fld = _field(inv)

        res = auth_client.patch(_url(inv.pk, fld.pk), {"normalized_value": "X"})
        assert res.data["is_verified"] is True

    def test_patch_response_confidence_unchanged(self, auth_client, user):
        inv = _invoice(user)
        fld = _field(inv, score=0.72)

        res = auth_client.patch(_url(inv.pk, fld.pk), {"normalized_value": "X"})
        assert pytest.approx(res.data["confidence_score"], abs=1e-4) == 0.72


# ── Access control ────────────────────────────────────────────────────────────

@pytest.mark.django_db
class TestFieldCorrectionAccess:

    def test_patch_unauthenticated_returns_401(self, anon_client, user):
        inv = _invoice(user)
        fld = _field(inv)

        res = anon_client.patch(_url(inv.pk, fld.pk), {"normalized_value": "Hack"})
        assert res.status_code == 401

    def test_patch_other_users_field_returns_404(
        self, auth_client, other_auth_client, user, other_user
    ):
        inv = _invoice(other_user)
        fld = _field(inv)

        # auth_client belongs to `user`, not `other_user`
        res = auth_client.patch(_url(inv.pk, fld.pk), {"normalized_value": "Stolen"})
        assert res.status_code == 404

    def test_patch_nonexistent_field_returns_404(self, auth_client, user):
        inv = _invoice(user)

        res = auth_client.patch(_url(inv.pk, 99999), {"normalized_value": "X"})
        assert res.status_code == 404

    def test_patch_field_on_wrong_invoice_returns_404(self, auth_client, user):
        """Field exists but belongs to a different invoice."""
        inv_a = _invoice(user)
        inv_b = _invoice(user)
        fld = _field(inv_a)

        # Try to update via inv_b's URL — field_pk doesn't belong to inv_b
        res = auth_client.patch(_url(inv_b.pk, fld.pk), {"normalized_value": "X"})
        assert res.status_code == 404
