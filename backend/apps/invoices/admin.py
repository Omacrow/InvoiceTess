from django.contrib import admin

from .models import ExtractedField, Invoice, ProcessingLog


class ExtractedFieldInline(admin.TabularInline):
    model = ExtractedField
    extra = 0
    readonly_fields = ('field_name', 'raw_value', 'confidence_score')
    fields = ('field_name', 'raw_value', 'normalized_value', 'confidence_score', 'is_verified')


class ProcessingLogInline(admin.TabularInline):
    model = ProcessingLog
    extra = 0
    readonly_fields = ('stage', 'message', 'created_at')
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ('original_filename', 'user', 'status', 'uploaded_at', 'processed_at')
    list_filter = ('status',)
    search_fields = ('original_filename', 'user__email')
    readonly_fields = ('uploaded_at', 'processed_at')
    inlines = [ExtractedFieldInline, ProcessingLogInline]


@admin.register(ExtractedField)
class ExtractedFieldAdmin(admin.ModelAdmin):
    list_display = ('invoice', 'field_name', 'normalized_value', 'confidence_score', 'is_verified')
    list_filter = ('field_name', 'is_verified')
    search_fields = ('invoice__original_filename', 'invoice__user__email')


@admin.register(ProcessingLog)
class ProcessingLogAdmin(admin.ModelAdmin):
    list_display = ('invoice', 'stage', 'message', 'created_at')
    list_filter = ('stage',)
    readonly_fields = ('created_at',)
    search_fields = ('invoice__original_filename',)
