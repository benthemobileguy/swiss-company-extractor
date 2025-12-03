from django.db import models
from django.utils import timezone

class Company(models.Model):
    uid = models.CharField(max_length=20, unique=True, null=True, blank=True)
    name = models.CharField(max_length=255)
    legal_form = models.CharField(max_length=100, blank=True)
    street_address = models.CharField(max_length=255, blank=True)
    zip_code = models.CharField(max_length=10, blank=True)
    city = models.CharField(max_length=100, blank=True)
    canton = models.CharField(max_length=5, blank=True)
    purpose = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name_plural = "Companies"
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.name} ({self.uid or 'No UID'})"

class Publication(models.Model):
    ANNOUNCEMENT_TYPES = [
        ('registration', 'New Registration'),
        ('modification', 'Company Modification'),
        ('dissolution', 'Company Dissolution'),
        ('other', 'Other'),
    ]
    
    company = models.ForeignKey(Company, on_delete=models.CASCADE, related_name='publications')
    publication_date = models.DateField()
    announcement_type = models.CharField(max_length=50, choices=ANNOUNCEMENT_TYPES)
    raw_content = models.TextField()
    processed = models.BooleanField(default=False)
    created_at = models.DateTimeField(default=timezone.now)
    
    class Meta:
        ordering = ['-publication_date', '-created_at']
        unique_together = ['company', 'publication_date', 'announcement_type']
    
    def __str__(self):
        return f"{self.company.name} - {self.get_announcement_type_display()} ({self.publication_date})"
