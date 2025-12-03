from django.urls import path
from . import views

app_name = 'companies'

urlpatterns = [
    path('', views.DashboardView.as_view(), name='dashboard'),
    path('company/<int:company_id>/', views.company_detail, name='company_detail'),
    path('export/csv/', views.export_csv, name='export_csv'),
    path('export/excel/', views.export_excel, name='export_excel'),
    path('company/<int:company_id>/pdf/', views.generate_pdf, name='generate_pdf'),
]