from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import ExtractedFieldUpdateView, InvoiceViewSet, StatsView

router = DefaultRouter()
router.register('invoices', InvoiceViewSet, basename='invoice')

urlpatterns = router.urls + [
    path(
        'invoices/<int:invoice_pk>/fields/<int:field_pk>/',
        ExtractedFieldUpdateView.as_view(),
        name='field-update',
    ),
    path('stats/', StatsView.as_view(), name='stats'),
]
