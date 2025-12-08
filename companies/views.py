from django.shortcuts import render, get_object_or_404, redirect
from django.http import HttpResponse, JsonResponse
from django.db.models import Q, Count
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.utils.decorators import method_decorator
from django.views.generic import ListView
from django.contrib import messages
from django.urls import reverse
from .forms import CustomLoginForm, CustomUserCreationForm, CompanySearchForm
from datetime import date, timedelta
import csv
import os
from pathlib import Path
from .models import Company, Publication

# Excel export
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

# PDF generation
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

class DashboardView(ListView):
    model = Company
    template_name = 'companies/dashboard.html'
    context_object_name = 'companies'
    paginate_by = 50
    
    @method_decorator(staff_member_required)
    def dispatch(self, request, *args, **kwargs):
        return super().dispatch(request, *args, **kwargs)
    
    def get_template_names(self):
        """Switch between regular and professional templates"""
        if (self.request.GET.get('professional') == 'true' or 
            self.kwargs.get('professional')):
            return ['companies/dashboard_professional.html']
        return ['companies/dashboard.html']
    
    def get_queryset(self):
        queryset = Company.objects.prefetch_related('publications')
        
        # Filter by date
        date_filter = self.request.GET.get('date')
        if date_filter:
            try:
                target_date = date.fromisoformat(date_filter)
                queryset = queryset.filter(publications__publication_date=target_date).distinct()
            except ValueError:
                pass
        else:
            # Default to last 7 days for better demo experience
            week_ago = date.today() - timedelta(days=7)
            queryset = queryset.filter(publications__publication_date__gte=week_ago).distinct()
        
        # Filter by announcement type
        announcement_type = self.request.GET.get('type')
        if announcement_type and announcement_type != 'all':
            queryset = queryset.filter(publications__announcement_type=announcement_type).distinct()
        
        # Search filter
        search = self.request.GET.get('search')
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) |
                Q(uid__icontains=search) |
                Q(city__icontains=search)
            ).distinct()
        
        return queryset.order_by('-publications__publication_date', '-created_at')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        
        # Get today's stats
        today = date.today()
        context['today'] = today
        
        # Count new registrations today
        context['new_registrations_count'] = Publication.objects.filter(
            publication_date=today,
            announcement_type='registration'
        ).count()
        
        # Count modifications today
        context['modifications_count'] = Publication.objects.filter(
            publication_date=today,
            announcement_type='modification'
        ).count()
        
        # Additional stats for professional template
        context['total_companies'] = Company.objects.count()
        context['total_publications'] = Publication.objects.count()
        
        # Calculate growth percentage (simplified)
        yesterday = today - timedelta(days=1)
        yesterday_registrations = Publication.objects.filter(
            publication_date=yesterday,
            announcement_type='registration'
        ).count()
        
        if yesterday_registrations > 0:
            growth = ((context['new_registrations_count'] - yesterday_registrations) / yesterday_registrations) * 100
            context['new_registrations_growth'] = round(growth, 1)
        else:
            context['new_registrations_growth'] = 100 if context['new_registrations_count'] > 0 else 0
        
        # Weekly publications count
        week_ago = today - timedelta(days=7)
        context['weekly_publications'] = Publication.objects.filter(
            publication_date__gte=week_ago,
            publication_date__lte=today
        ).count()
        
        # Current filters
        context['current_date'] = self.request.GET.get('date', '')
        context['current_type'] = self.request.GET.get('type', 'all')
        context['current_search'] = self.request.GET.get('search', '')
        
        # Announcement type choices
        context['announcement_types'] = Publication.ANNOUNCEMENT_TYPES
        
        return context

@staff_member_required
def company_detail(request, company_id, professional=False):
    company = get_object_or_404(Company, id=company_id)
    publications = company.publications.all().order_by('-publication_date')
    
    # Choose template based on professional parameter
    template_name = 'companies/company_detail.html'
    if request.GET.get('professional') == 'true' or professional:
        template_name = 'companies/company_detail_professional.html'
    
    context = {
        'company': company,
        'publications': publications,
    }
    return render(request, template_name, context)

@staff_member_required
def export_csv(request):
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="companies.csv"'
    
    writer = csv.writer(response)
    writer.writerow([
        'Name', 'UID', 'Legal Form', 'Address', 'City', 'Canton', 'ZIP', 
        'Purpose', 'Latest Publication Date', 'Announcement Type'
    ])
    
    # Apply same filters as dashboard
    companies = Company.objects.prefetch_related('publications')
    
    date_filter = request.GET.get('date')
    if date_filter:
        try:
            target_date = date.fromisoformat(date_filter)
            companies = companies.filter(publications__publication_date=target_date).distinct()
        except ValueError:
            pass
    else:
        # Default to last 7 days for better demo experience
        week_ago = date.today() - timedelta(days=7)
        companies = companies.filter(publications__publication_date__gte=week_ago).distinct()
    
    for company in companies:
        latest_pub = company.publications.first()
        writer.writerow([
            company.name,
            company.uid or '',
            company.legal_form,
            company.street_address,
            company.city,
            company.canton,
            company.zip_code,
            company.purpose,
            latest_pub.publication_date if latest_pub else '',
            latest_pub.get_announcement_type_display() if latest_pub else '',
        ])
    
    return response

@staff_member_required
def export_excel(request):
    response = HttpResponse(
        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )
    response['Content-Disposition'] = 'attachment; filename="companies.xlsx"'
    
    # Create workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Swiss Companies"
    
    # Header styling
    header_font = Font(bold=True, color="FFFFFF")
    header_fill = PatternFill(start_color="2C3E50", end_color="2C3E50", fill_type="solid")
    header_alignment = Alignment(horizontal="center", vertical="center")
    
    # Headers
    headers = [
        'Company Name', 'UID', 'Legal Form', 'Street Address', 
        'ZIP Code', 'City', 'Canton', 'Purpose', 
        'Latest Publication Date', 'Announcement Type', 'Created Date'
    ]
    
    for col, header in enumerate(headers, 1):
        cell = ws.cell(row=1, column=col, value=header)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_alignment
    
    # Apply same filters as dashboard
    companies = Company.objects.prefetch_related('publications')
    
    date_filter = request.GET.get('date')
    if date_filter:
        try:
            target_date = date.fromisoformat(date_filter)
            companies = companies.filter(publications__publication_date=target_date).distinct()
        except ValueError:
            pass
    else:
        # Default to last 7 days for better demo experience
        week_ago = date.today() - timedelta(days=7)
        companies = companies.filter(publications__publication_date__gte=week_ago).distinct()
    
    announcement_type = request.GET.get('type')
    if announcement_type and announcement_type != 'all':
        companies = companies.filter(publications__announcement_type=announcement_type).distinct()
    
    search = request.GET.get('search')
    if search:
        companies = companies.filter(
            Q(name__icontains=search) |
            Q(uid__icontains=search) |
            Q(city__icontains=search)
        ).distinct()
    
    # Data rows
    for row, company in enumerate(companies, 2):
        latest_pub = company.publications.first()
        
        ws.cell(row=row, column=1, value=company.name)
        ws.cell(row=row, column=2, value=company.uid or '')
        ws.cell(row=row, column=3, value=company.legal_form)
        ws.cell(row=row, column=4, value=company.street_address)
        ws.cell(row=row, column=5, value=company.zip_code)
        ws.cell(row=row, column=6, value=company.city)
        ws.cell(row=row, column=7, value=company.canton)
        ws.cell(row=row, column=8, value=company.purpose)
        ws.cell(row=row, column=9, value=latest_pub.publication_date if latest_pub else None)
        ws.cell(row=row, column=10, value=latest_pub.get_announcement_type_display() if latest_pub else '')
        ws.cell(row=row, column=11, value=company.created_at.date())
    
    # Auto-adjust column widths
    for column in ws.columns:
        max_length = 0
        column_letter = get_column_letter(column[0].column)
        
        for cell in column:
            if cell.value:
                max_length = max(max_length, len(str(cell.value)))
        
        adjusted_width = min(max_length + 2, 50)
        ws.column_dimensions[column_letter].width = adjusted_width
    
    wb.save(response)
    return response

@staff_member_required
def generate_pdf(request, company_id):
    company = get_object_or_404(Company, id=company_id)
    
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="{company.name.replace(" ", "_")}_report.pdf"'
    
    # Register Montserrat font
    font_path = Path(__file__).parent.parent / 'Montserrat-SemiBold.ttf'
    if font_path.exists():
        try:
            pdfmetrics.registerFont(TTFont('Montserrat-SemiBold', str(font_path)))
        except:
            pass  # Fallback to default fonts
    
    doc = SimpleDocTemplate(response, pagesize=A4, topMargin=1*inch)
    styles = getSampleStyleSheet()
    
    # Custom styles with Montserrat font
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Title'],
        fontSize=24,
        spaceAfter=30,
        textColor=colors.HexColor('#2C3E50'),
        fontName='Montserrat-SemiBold' if font_path.exists() else 'Helvetica-Bold'
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontSize=16,
        spaceAfter=12,
        textColor=colors.HexColor('#34495E'),
        fontName='Montserrat-SemiBold' if font_path.exists() else 'Helvetica-Bold'
    )
    
    normal_style = ParagraphStyle(
        'CustomNormal',
        parent=styles['Normal'],
        fontSize=11,
        spaceAfter=6
    )
    
    story = []
    
    # Header with company name
    story.append(Paragraph(f"Company Report: {company.name}", title_style))
    story.append(Spacer(1, 12))
    
    # Company information table
    story.append(Paragraph("Company Information", heading_style))
    
    company_data = [
        ['Field', 'Value'],
        ['Company Name', company.name],
        ['UID', company.uid or 'Not available'],
        ['Legal Form', company.legal_form or 'Not specified'],
        ['Street Address', company.street_address or 'Not specified'],
        ['ZIP Code', company.zip_code or 'Not specified'],
        ['City', company.city or 'Not specified'],
        ['Canton', company.canton or 'Not specified'],
        ['Created', company.created_at.strftime('%d.%m.%Y %H:%M')],
        ['Last Updated', company.updated_at.strftime('%d.%m.%Y %H:%M')],
    ]
    
    company_table = Table(company_data, colWidths=[2*inch, 4*inch])
    company_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#2C3E50')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
    ]))
    
    story.append(company_table)
    story.append(Spacer(1, 20))
    
    # Company purpose (if available)
    if company.purpose:
        story.append(Paragraph("Company Purpose", heading_style))
        story.append(Paragraph(company.purpose, normal_style))
        story.append(Spacer(1, 20))
    
    # Publications history
    publications = company.publications.all()[:15]  # Latest 15 publications
    if publications:
        story.append(Paragraph(f"Publications History ({publications.count()} total)", heading_style))
        
        pub_data = [['Date', 'Type', 'Status']]
        
        for pub in publications:
            pub_data.append([
                pub.publication_date.strftime('%d.%m.%Y'),
                pub.get_announcement_type_display(),
                'Processed' if pub.processed else 'Pending'
            ])
        
        pub_table = Table(pub_data, colWidths=[1.5*inch, 2.5*inch, 2*inch])
        pub_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#3498DB')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 11),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.lightgrey),
            ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ('FONTSIZE', (0, 1), (-1, -1), 10),
        ]))
        
        story.append(pub_table)
    
    # Footer
    story.append(Spacer(1, 30))
    footer_style = ParagraphStyle(
        'Footer',
        parent=styles['Normal'],
        fontSize=9,
        textColor=colors.grey,
        alignment=1  # Center alignment
    )
    
    story.append(Paragraph(
        f"Generated by Swiss Company Extractor on {date.today().strftime('%d.%m.%Y')}",
        footer_style
    ))
    
    doc.build(story)
    return response
