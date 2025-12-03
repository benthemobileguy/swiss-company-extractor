#!/usr/bin/env python3
"""
Create realistic sample data with 100+ companies
"""

import os
import sys
import django
from datetime import date, timedelta
import random

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'swiss_company_extractor.settings')
django.setup()

from companies.models import Company, Publication

# Swiss company data
SWISS_CITIES = [
    ('Zürich', 'ZH', ['8001', '8002', '8003', '8004', '8005']),
    ('Geneva', 'GE', ['1201', '1202', '1203', '1204', '1205']),
    ('Basel', 'BS', ['4001', '4002', '4003', '4051', '4052']),
    ('Bern', 'BE', ['3001', '3003', '3005', '3006', '3007']),
    ('Lausanne', 'VD', ['1003', '1004', '1005', '1006', '1007']),
    ('Lucerne', 'LU', ['6003', '6004', '6005', '6006', '6010']),
    ('St. Gallen', 'SG', ['9000', '9001', '9004', '9006', '9008']),
    ('Lugano', 'TI', ['6900', '6901', '6902', '6903', '6904']),
    ('Winterthur', 'ZH', ['8400', '8401', '8402', '8403', '8404']),
    ('Thun', 'BE', ['3600', '3601', '3602', '3603', '3604']),
]

COMPANY_TYPES = [
    'AG', 'GmbH', 'SA', 'Sàrl', 'Ltd', 'Inc', 'Holding AG', 'Finance SA'
]

BUSINESS_SECTORS = [
    'Technology', 'Consulting', 'Finance', 'Pharma', 'Marketing', 'Import/Export',
    'Real Estate', 'Manufacturing', 'Trading', 'Investment', 'Research',
    'Services', 'Development', 'Logistics', 'Energy', 'Healthcare'
]

COMPANY_NAMES = [
    'Swiss', 'Alpine', 'Helvetica', 'Geneva', 'Zurich', 'Basel', 'Global',
    'International', 'European', 'Premium', 'Elite', 'Professional',
    'Advanced', 'Innovative', 'Strategic', 'Digital', 'Modern', 'Dynamic'
]

def generate_uid():
    """Generate realistic Swiss UID"""
    return f"CHE-{random.randint(100,999)}.{random.randint(100,999)}.{random.randint(100,999)}"

def generate_company_name():
    """Generate realistic Swiss company name"""
    prefix = random.choice(COMPANY_NAMES)
    sector = random.choice(BUSINESS_SECTORS)
    suffix = random.choice(COMPANY_TYPES)
    return f"{prefix} {sector} {suffix}"

def generate_purpose():
    """Generate realistic business purpose"""
    purposes = [
        "Import and export of goods, trading activities, and business consulting services.",
        "Development and implementation of software solutions for enterprise clients.",
        "Financial consulting, investment advisory, and portfolio management services.",
        "Research and development in pharmaceutical and biotechnology sectors.",
        "Marketing communications, digital advertising, and brand strategy consulting.",
        "Real estate development, property management, and investment activities.",
        "Manufacturing and distribution of industrial equipment and machinery.",
        "Logistics services, supply chain management, and transportation solutions.",
        "Energy consulting, renewable energy projects, and sustainability services.",
        "Healthcare services, medical device development, and clinical research.",
    ]
    return random.choice(purposes)

def create_realistic_companies(count=150):
    """Create realistic Swiss companies"""
    
    print(f"Creating {count} realistic Swiss companies...")
    
    # Clear existing data
    Publication.objects.all().delete()
    Company.objects.all().delete()
    
    companies_created = 0
    
    for i in range(count):
        # Random city
        city_name, canton, zip_codes = random.choice(SWISS_CITIES)
        zip_code = random.choice(zip_codes)
        
        # Generate company
        company = Company.objects.create(
            uid=generate_uid(),
            name=generate_company_name(),
            legal_form=random.choice(COMPANY_TYPES),
            street_address=f"{random.choice(['Bahnhofstrasse', 'Hauptstrasse', 'Seestrasse', 'Limmatstrasse', 'Paradeplatz'])} {random.randint(1, 99)}",
            zip_code=zip_code,
            city=city_name,
            canton=canton,
            purpose=generate_purpose()
        )
        
        # Create publication for last few days
        days_back = random.randint(0, 6)  # Last 7 days
        pub_date = date.today() - timedelta(days=days_back)
        
        announcement_types = ['registration', 'modification', 'dissolution']
        weights = [0.6, 0.35, 0.05]  # 60% registrations, 35% modifications, 5% dissolutions
        
        announcement_type = random.choices(announcement_types, weights=weights)[0]
        
        Publication.objects.create(
            company=company,
            publication_date=pub_date,
            announcement_type=announcement_type,
            raw_content=f"Publication for {company.name} - {announcement_type}",
            processed=True
        )
        
        companies_created += 1
        
        if companies_created % 25 == 0:
            print(f"✅ Created {companies_created} companies...")
    
    print(f"\n🎉 Successfully created {companies_created} realistic Swiss companies!")
    
    # Show statistics
    total_companies = Company.objects.count()
    total_pubs = Publication.objects.count()
    
    today = date.today()
    today_registrations = Publication.objects.filter(
        publication_date=today, 
        announcement_type='registration'
    ).count()
    
    today_modifications = Publication.objects.filter(
        publication_date=today,
        announcement_type='modification'
    ).count()
    
    print(f"\n📊 STATISTICS:")
    print(f"Total Companies: {total_companies}")
    print(f"Total Publications: {total_pubs}")
    print(f"Today's Registrations: {today_registrations}")
    print(f"Today's Modifications: {today_modifications}")
    
    # Distribution by canton
    print(f"\n🗺️ DISTRIBUTION BY CANTON:")
    for canton in ['ZH', 'GE', 'BS', 'BE', 'VD', 'LU', 'SG', 'TI']:
        count = Company.objects.filter(canton=canton).count()
        print(f"{canton}: {count} companies")

if __name__ == '__main__':
    create_realistic_companies(150)