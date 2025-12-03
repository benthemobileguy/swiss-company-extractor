from django.contrib import admin
from django.utils.html import format_html
from django.urls import reverse
from .models import Company, Publication

@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ['name', 'uid', 'legal_form', 'city', 'canton', 'created_at', 'publication_count']
    list_filter = ['legal_form', 'canton', 'created_at']
    search_fields = ['name', 'uid', 'city']
    readonly_fields = ['created_at', 'updated_at']
    ordering = ['-created_at']
    
    fieldsets = (
        ('Company Information', {
            'fields': ('name', 'uid', 'legal_form', 'purpose')
        }),
        ('Address', {
            'fields': ('street_address', 'zip_code', 'city', 'canton')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def publication_count(self, obj):
        count = obj.publications.count()
        url = reverse('admin:companies_publication_changelist') + f'?company__id={obj.id}'
        return format_html('<a href="{}">{} publications</a>', url, count)
    publication_count.short_description = 'Publications'

@admin.register(Publication)
class PublicationAdmin(admin.ModelAdmin):
    list_display = ['company', 'announcement_type', 'publication_date', 'processed', 'created_at']
    list_filter = ['announcement_type', 'publication_date', 'processed', 'created_at']
    search_fields = ['company__name', 'company__uid']
    readonly_fields = ['created_at']
    ordering = ['-publication_date', '-created_at']
    
    fieldsets = (
        ('Publication Details', {
            'fields': ('company', 'publication_date', 'announcement_type', 'processed')
        }),
        ('Content', {
            'fields': ('raw_content',),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )
