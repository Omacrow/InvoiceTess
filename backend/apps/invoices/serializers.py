import os

from rest_framework import serializers

from .models import EXTRACTABLE_FIELDS, ExtractedField, Invoice, ProcessingLog

_ALLOWED_EXTENSIONS = {'.pdf', '.png', '.jpg', '.jpeg', '.tiff', '.tif'}
_ALLOWED_CONTENT_TYPES = {
    'application/pdf', 'image/png', 'image/jpeg', 'image/tiff',
}


class ProcessingLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProcessingLog
        fields = ('id', 'stage', 'message', 'created_at')


class ExtractedFieldSerializer(serializers.ModelSerializer):
    class Meta:
        model = ExtractedField
        fields = (
            'id', 'field_name', 'raw_value', 'normalized_value',
            'json_value', 'confidence_score', 'is_verified',
        )
        read_only_fields = (
            'id', 'field_name', 'raw_value', 'json_value', 'confidence_score',
        )


class ExtractedFieldPatchSerializer(serializers.ModelSerializer):
    """Accepts only human-correction fields; auto-sets is_verified=True."""

    class Meta:
        model = ExtractedField
        fields = ('normalized_value', 'json_value', 'is_verified')

    def update(self, instance, validated_data):
        validated_data.setdefault('is_verified', True)
        return super().update(instance, validated_data)


class InvoiceListSerializer(serializers.ModelSerializer):
    field_count = serializers.IntegerField(read_only=True)
    verified_count = serializers.IntegerField(read_only=True)
    avg_confidence = serializers.FloatField(read_only=True, default=0.0)

    class Meta:
        model = Invoice
        fields = (
            'id', 'original_filename', 'status', 'extraction_method',
            'uploaded_at', 'processed_at',
            'field_count', 'verified_count', 'avg_confidence',
        )


class InvoiceDetailSerializer(serializers.ModelSerializer):
    extracted_fields = ExtractedFieldSerializer(many=True, read_only=True)
    logs = ProcessingLogSerializer(many=True, read_only=True)

    class Meta:
        model = Invoice
        fields = (
            'id', 'file', 'original_filename', 'status', 'extraction_method',
            'uploaded_at', 'processed_at',
            'extracted_fields', 'logs',
        )


class InvoiceUploadSerializer(serializers.Serializer):
    file = serializers.FileField()

    def validate_file(self, value):
        ext = os.path.splitext(value.name)[1].lower()
        if ext not in _ALLOWED_EXTENSIONS:
            raise serializers.ValidationError(
                f"Unsupported file type '{ext}'. "
                f"Allowed: {', '.join(sorted(_ALLOWED_EXTENSIONS))}"
            )
        ct = getattr(value, 'content_type', '') or ''
        if ct and ct not in _ALLOWED_CONTENT_TYPES:
            raise serializers.ValidationError(
                f"Unsupported content type '{ct}'."
            )
        return value
