import csv
import io

from django.db.models import Avg, Count, DurationField, ExpressionWrapper, F, Q
from django.http import HttpResponse
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import generics, mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.generics import get_object_or_404
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from .filters import InvoiceFilter
from .models import ExtractedField, Invoice, ProcessingLog
from .serializers import (
    ExtractedFieldPatchSerializer,
    ExtractedFieldSerializer,
    InvoiceDetailSerializer,
    InvoiceListSerializer,
    InvoiceUploadSerializer,
)
from .tasks import process_invoice


class InvoicePagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


class InvoiceViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = (permissions.IsAuthenticated,)
    pagination_class = InvoicePagination
    filter_backends = [DjangoFilterBackend]
    filterset_class = InvoiceFilter

    def get_queryset(self):
        qs = Invoice.objects.filter(user=self.request.user)
        if self.action == 'list':
            return qs.annotate(
                field_count=Count('extracted_fields'),
                verified_count=Count(
                    'extracted_fields',
                    filter=Q(extracted_fields__is_verified=True),
                ),
                avg_confidence=Avg('extracted_fields__confidence_score'),
            )
        return qs.prefetch_related('extracted_fields', 'logs')

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return InvoiceDetailSerializer
        return InvoiceListSerializer

    @action(detail=False, methods=['post'], url_path='upload')
    def upload(self, request):
        serializer = InvoiceUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        file = serializer.validated_data['file']
        invoice = Invoice.objects.create(
            user=request.user,
            file=file,
            original_filename=file.name,
            status=Invoice.STATUS_PENDING,
        )
        ProcessingLog.objects.create(
            invoice=invoice,
            stage='upload',
            message=f'File "{file.name}" received ({file.size} bytes).',
        )
        process_invoice.delay(invoice.pk)

        return Response(
            InvoiceDetailSerializer(invoice).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=['post'], url_path='reprocess')
    def reprocess(self, request, pk=None):
        invoice = self.get_object()
        invoice.extracted_fields.all().delete()
        invoice.status = Invoice.STATUS_PENDING
        invoice.extraction_method = ''
        invoice.processed_at = None
        invoice.save(update_fields=['status', 'extraction_method', 'processed_at'])
        ProcessingLog.objects.create(
            invoice=invoice,
            stage='reprocess',
            message='Manual reprocess triggered.',
        )
        process_invoice.delay(invoice.pk)
        return Response(InvoiceDetailSerializer(invoice).data)

    @action(detail=True, methods=['get'], url_path='export')
    def export(self, request, pk=None):
        invoice = self.get_object()
        fields = list(invoice.extracted_fields.all())
        export_format = request.query_params.get('export_format', 'json')

        if export_format == 'csv':
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow([
                'field_name', 'raw_value', 'normalized_value',
                'confidence_score', 'is_verified',
            ])
            for f in fields:
                writer.writerow([
                    f.field_name, f.raw_value, f.normalized_value,
                    f.confidence_score, f.is_verified,
                ])
            response = HttpResponse(buf.getvalue(), content_type='text/csv; charset=utf-8')
            response['Content-Disposition'] = (
                f'attachment; filename="invoice_{invoice.pk}_fields.csv"'
            )
            return response

        return Response({
            'invoice_id': invoice.pk,
            'original_filename': invoice.original_filename,
            'status': invoice.status,
            'extraction_method': invoice.extraction_method,
            'uploaded_at': invoice.uploaded_at,
            'processed_at': invoice.processed_at,
            'extracted_fields': ExtractedFieldSerializer(fields, many=True).data,
        })


class ExtractedFieldUpdateView(generics.GenericAPIView):
    serializer_class = ExtractedFieldPatchSerializer
    permission_classes = (permissions.IsAuthenticated,)

    def get_object(self):
        return get_object_or_404(
            ExtractedField,
            pk=self.kwargs['field_pk'],
            invoice_id=self.kwargs['invoice_pk'],
            invoice__user=self.request.user,
        )

    def patch(self, request, *args, **kwargs):
        field = self.get_object()
        serializer = self.get_serializer(field, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(ExtractedFieldSerializer(field).data)


class StatsView(APIView):
    permission_classes = (permissions.IsAuthenticated,)

    def get(self, request):
        user = request.user
        invoices = Invoice.objects.filter(user=user)

        raw_counts = dict(invoices.values_list('status').annotate(n=Count('id')))
        counts_by_status = {
            choice[0]: raw_counts.get(choice[0], 0)
            for choice in Invoice.STATUS_CHOICES
        }

        by_method_qs = (
            invoices
            .exclude(extraction_method='')
            .values_list('extraction_method')
            .annotate(n=Count('id'))
        )
        by_extraction_method = {row[0]: row[1] for row in by_method_qs}

        avg_confidence = (
            ExtractedField.objects
            .filter(invoice__user=user)
            .aggregate(avg=Avg('confidence_score'))['avg']
        )

        avg_processing_seconds = None
        avg_duration = (
            invoices
            .filter(processed_at__isnull=False)
            .annotate(
                duration=ExpressionWrapper(
                    F('processed_at') - F('uploaded_at'),
                    output_field=DurationField(),
                )
            )
            .aggregate(avg=Avg('duration'))['avg']
        )
        if avg_duration is not None:
            try:
                avg_processing_seconds = round(avg_duration.total_seconds(), 2)
            except AttributeError:
                avg_processing_seconds = round(float(avg_duration) / 1_000_000, 2)

        return Response({
            'total_invoices': invoices.count(),
            'counts_by_status': counts_by_status,
            'by_extraction_method': by_extraction_method,
            'avg_confidence_score': (
                round(float(avg_confidence), 4) if avg_confidence is not None else None
            ),
            'avg_processing_time_seconds': avg_processing_seconds,
        })
