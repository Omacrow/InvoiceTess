from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import RefreshToken

from apps.invoices.models import ExtractedField, Invoice, ProcessingLog

User = get_user_model()

UPLOAD_URL = '/api/invoices/upload/'


def _make_pdf(name='invoice.pdf'):
    return SimpleUploadedFile(name, b'%PDF-1.4 fake', content_type='application/pdf')


def _make_png(name='scan.png'):
    return SimpleUploadedFile(name, b'\x89PNG\r\n\x1a\n fake', content_type='image/png')


def _auth(client, user):
    token = RefreshToken.for_user(user)
    client.credentials(HTTP_AUTHORIZATION=f'Bearer {token.access_token}')


# ─── Upload ──────────────────────────────────────────────────────────────────

class UploadTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='uploader', email='up@example.com', password='pass1234!'
        )
        _auth(self.client, self.user)

    @patch('apps.invoices.views.process_invoice')
    def test_upload_pdf_creates_invoice(self, mock_task):
        mock_task.delay.return_value = None
        response = self.client.post(UPLOAD_URL, {'file': _make_pdf()}, format='multipart')

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(Invoice.objects.count(), 1)

        invoice = Invoice.objects.first()
        self.assertEqual(invoice.original_filename, 'invoice.pdf')
        self.assertEqual(invoice.status, Invoice.STATUS_PENDING)
        self.assertEqual(invoice.user, self.user)
        mock_task.delay.assert_called_once_with(invoice.pk)

    @patch('apps.invoices.views.process_invoice')
    def test_upload_creates_processing_log(self, mock_task):
        mock_task.delay.return_value = None
        self.client.post(UPLOAD_URL, {'file': _make_pdf()}, format='multipart')
        self.assertTrue(ProcessingLog.objects.filter(stage='upload').exists())

    @patch('apps.invoices.views.process_invoice')
    def test_upload_png_success(self, mock_task):
        mock_task.delay.return_value = None
        response = self.client.post(UPLOAD_URL, {'file': _make_png()}, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    @patch('apps.invoices.views.process_invoice')
    def test_upload_jpg_success(self, mock_task):
        mock_task.delay.return_value = None
        jpg = SimpleUploadedFile('photo.jpg', b'\xff\xd8\xff fake', content_type='image/jpeg')
        response = self.client.post(UPLOAD_URL, {'file': jpg}, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_upload_invalid_extension_rejected(self):
        bad_file = SimpleUploadedFile('malware.exe', b'MZ', content_type='application/octet-stream')
        response = self.client.post(UPLOAD_URL, {'file': bad_file}, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Invoice.objects.count(), 0)

    def test_upload_invalid_content_type_rejected(self):
        # Extension is fine but content_type is wrong
        bad_file = SimpleUploadedFile('invoice.pdf', b'fake', content_type='text/html')
        response = self.client.post(UPLOAD_URL, {'file': bad_file}, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_upload_no_file_returns_400(self):
        response = self.client.post(UPLOAD_URL, {}, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_upload_requires_auth(self):
        self.client.credentials()
        response = self.client.post(UPLOAD_URL, {'file': _make_pdf()}, format='multipart')
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    @patch('apps.invoices.views.process_invoice')
    def test_upload_response_shape(self, mock_task):
        mock_task.delay.return_value = None
        response = self.client.post(UPLOAD_URL, {'file': _make_pdf()}, format='multipart')
        data = response.data
        self.assertIn('id', data)
        self.assertIn('original_filename', data)
        self.assertIn('status', data)
        self.assertIn('extracted_fields', data)
        self.assertIn('logs', data)


# ─── Export ──────────────────────────────────────────────────────────────────

class ExportTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='exporter', email='ex@example.com', password='pass1234!'
        )
        _auth(self.client, self.user)

        self.invoice = Invoice.objects.create(
            user=self.user,
            file='invoices/2024/01/test.pdf',
            original_filename='test_invoice.pdf',
            status=Invoice.STATUS_COMPLETED,
        )
        ExtractedField.objects.bulk_create([
            ExtractedField(
                invoice=self.invoice, field_name='vendor_name',
                raw_value='Acme Corp', normalized_value='Acme Corp',
                confidence_score=0.95,
            ),
            ExtractedField(
                invoice=self.invoice, field_name='total_amount',
                raw_value='$1,234.56', normalized_value='1234.56',
                confidence_score=0.92,
            ),
            ExtractedField(
                invoice=self.invoice, field_name='invoice_number',
                raw_value='INV-001', normalized_value='INV-001',
                confidence_score=0.99,
            ),
        ])

    def _export_url(self, invoice_pk=None, suffix=''):
        pk = invoice_pk or self.invoice.pk
        return f'/api/invoices/{pk}/export/{suffix}'

    def test_export_json_default(self):
        response = self.client.get(self._export_url())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.data
        self.assertEqual(data['invoice_id'], self.invoice.pk)
        self.assertEqual(data['original_filename'], 'test_invoice.pdf')
        self.assertEqual(len(data['extracted_fields']), 3)

    def test_export_json_explicit_param(self):
        response = self.client.get(self._export_url(suffix='?export_format=json'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('application/json', response['Content-Type'])

    def test_export_csv_status_200(self):
        response = self.client.get(self._export_url(suffix='?export_format=csv'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_export_csv_content_type(self):
        response = self.client.get(self._export_url(suffix='?export_format=csv'))
        self.assertIn('text/csv', response['Content-Type'])

    def test_export_csv_header_row(self):
        response = self.client.get(self._export_url(suffix='?export_format=csv'))
        content = response.content.decode('utf-8')
        self.assertIn('field_name', content)
        self.assertIn('normalized_value', content)
        self.assertIn('confidence_score', content)

    def test_export_csv_data_rows(self):
        response = self.client.get(self._export_url(suffix='?export_format=csv'))
        content = response.content.decode('utf-8')
        self.assertIn('vendor_name', content)
        self.assertIn('Acme Corp', content)
        self.assertIn('total_amount', content)
        self.assertIn('1234.56', content)

    def test_export_csv_disposition_header(self):
        response = self.client.get(self._export_url(suffix='?export_format=csv'))
        self.assertIn('attachment', response['Content-Disposition'])
        self.assertIn(str(self.invoice.pk), response['Content-Disposition'])

    def test_export_other_user_gets_404(self):
        other = User.objects.create_user(
            username='intruder', email='x@example.com', password='pass1234!'
        )
        _auth(self.client, other)
        response = self.client.get(self._export_url())
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_export_requires_auth(self):
        self.client.credentials()
        response = self.client.get(self._export_url())
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_export_nonexistent_invoice_404(self):
        response = self.client.get(self._export_url(invoice_pk=99999))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


# ─── List & filter ───────────────────────────────────────────────────────────

class InvoiceListTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='lister', email='list@example.com', password='pass1234!'
        )
        _auth(self.client, self.user)
        for s in (Invoice.STATUS_PENDING, Invoice.STATUS_COMPLETED, Invoice.STATUS_COMPLETED):
            Invoice.objects.create(
                user=self.user,
                file='invoices/f.pdf',
                original_filename='f.pdf',
                status=s,
            )

    def test_list_returns_own_invoices(self):
        response = self.client.get('/api/invoices/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 3)

    def test_filter_by_status(self):
        response = self.client.get('/api/invoices/?status=completed')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 2)

    def test_list_isolates_users(self):
        other = User.objects.create_user(
            username='other2', email='other2@example.com', password='pass1234!'
        )
        Invoice.objects.create(
            user=other, file='invoices/o.pdf', original_filename='o.pdf',
            status=Invoice.STATUS_PENDING,
        )
        response = self.client.get('/api/invoices/')
        self.assertEqual(response.data['count'], 3)


# ─── Field correction ────────────────────────────────────────────────────────

class FieldCorrectionTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='corrector', email='cor@example.com', password='pass1234!'
        )
        _auth(self.client, self.user)
        self.invoice = Invoice.objects.create(
            user=self.user, file='invoices/x.pdf',
            original_filename='x.pdf', status=Invoice.STATUS_COMPLETED,
        )
        self.field = ExtractedField.objects.create(
            invoice=self.invoice, field_name='vendor_name',
            raw_value='Acme Crp', normalized_value='Acme Crp',
            confidence_score=0.60,
        )

    def _url(self):
        return f'/api/invoices/{self.invoice.pk}/fields/{self.field.pk}/'

    def test_patch_updates_normalized_value(self):
        response = self.client.patch(self._url(), {'normalized_value': 'Acme Corp'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.field.refresh_from_db()
        self.assertEqual(self.field.normalized_value, 'Acme Corp')

    def test_patch_auto_sets_is_verified(self):
        self.client.patch(self._url(), {'normalized_value': 'Acme Corp'})
        self.field.refresh_from_db()
        self.assertTrue(self.field.is_verified)

    def test_patch_other_user_gets_404(self):
        other = User.objects.create_user(
            username='spy', email='spy@example.com', password='pass1234!'
        )
        _auth(self.client, other)
        response = self.client.patch(self._url(), {'normalized_value': 'hacked'})
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


# ─── Reprocess ───────────────────────────────────────────────────────────────

class ReprocessTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='reprocer', email='rep@example.com', password='pass1234!'
        )
        _auth(self.client, self.user)
        self.invoice = Invoice.objects.create(
            user=self.user, file='invoices/r.pdf',
            original_filename='r.pdf', status=Invoice.STATUS_COMPLETED,
        )
        ExtractedField.objects.create(
            invoice=self.invoice, field_name='vendor_name',
            raw_value='Acme', normalized_value='Acme', confidence_score=0.85,
        )

    def _url(self):
        return f'/api/invoices/{self.invoice.pk}/reprocess/'

    @patch('apps.invoices.views.process_invoice')
    def test_reprocess_resets_status_to_pending(self, mock_task):
        mock_task.delay.return_value = None
        response = self.client.post(self._url())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.invoice.refresh_from_db()
        self.assertEqual(self.invoice.status, Invoice.STATUS_PENDING)

    @patch('apps.invoices.views.process_invoice')
    def test_reprocess_deletes_extracted_fields(self, mock_task):
        mock_task.delay.return_value = None
        self.client.post(self._url())
        self.assertEqual(self.invoice.extracted_fields.count(), 0)

    @patch('apps.invoices.views.process_invoice')
    def test_reprocess_triggers_task(self, mock_task):
        mock_task.delay.return_value = None
        self.client.post(self._url())
        mock_task.delay.assert_called_once_with(self.invoice.pk)

    @patch('apps.invoices.views.process_invoice')
    def test_reprocess_creates_processing_log(self, mock_task):
        mock_task.delay.return_value = None
        self.client.post(self._url())
        self.assertTrue(ProcessingLog.objects.filter(stage='reprocess').exists())

    def test_reprocess_requires_auth(self):
        self.client.credentials()
        response = self.client.post(self._url())
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    @patch('apps.invoices.views.process_invoice')
    def test_reprocess_other_user_gets_404(self, mock_task):
        other = User.objects.create_user(
            username='spy2', email='spy2@example.com', password='pass1234!'
        )
        _auth(self.client, other)
        response = self.client.post(self._url())
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)
