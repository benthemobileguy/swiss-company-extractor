import os
import django
from datetime import date, timedelta
import random

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'swiss_company_extractor.settings')
django.setup()

from companies.models import Company, Publication

def create_sample_data():
    sample_companies = [
        {
            'name': 'SwissTech Innovations AG',
            'uid': 'CHE-123.456.789',
            'legal_form': 'AG',
            'street_address': 'Bahnhofstrasse 15',
            'zip_code': '8001',
            'city': 'Zürich',
            'canton': 'ZH',
            'purpose': 'Development and commercialization of innovative technology solutions',
            'announcement_type': 'registration'
        },
        {
            'name': 'Alpine Marketing GmbH',
            'uid': 'CHE-234.567.890',
            'legal_form': 'GmbH',
            'street_address': 'Hauptgasse 42',
            'zip_code': '3011',
            'city': 'Bern',
            'canton': 'BE',
            'purpose': 'Marketing and advertising services for tourism industry',
            'announcement_type': 'registration'
        },
        {
            'name': 'Geneva Finance Solutions SA',
            'uid': 'CHE-345.678.901',
            'legal_form': 'SA',
            'street_address': 'Rue du Rhône 8',
            'zip_code': '1204',
            'city': 'Geneva',
            'canton': 'GE',
            'purpose': 'Financial consulting and investment advisory services',
            'announcement_type': 'modification'
        },
        {
            'name': 'Basel Pharma Research AG',
            'uid': 'CHE-456.789.012',
            'legal_form': 'AG',
            'street_address': 'Pharmastrasse 23',
            'zip_code': '4051',
            'city': 'Basel',
            'canton': 'BS',
            'purpose': 'Pharmaceutical research and development',
            'announcement_type': 'registration'
        },
        {
            'name': 'Lucerne Consulting GmbH',
            'uid': 'CHE-567.890.123',
            'legal_form': 'GmbH',
            'street_address': 'Seestrasse 56',
            'zip_code': '6002',
            'city': 'Lucerne',
            'canton': 'LU',
            'purpose': 'Business consulting and management advisory',
            'announcement_type': 'modification'
        },
        {
            'name': 'Ticino Wine Import Sàrl',
            'uid': 'CHE-678.901.234',
            'legal_form': 'Sàrl',
            'street_address': 'Via Castello 12',
            'zip_code': '6900',
            'city': 'Lugano',
            'canton': 'TI',
            'purpose': 'Import and distribution of premium wines',
            'announcement_type': 'registration'
        }
    ]
    
    created_companies = []
    
    for i, comp_data in enumerate(sample_companies):
        # Create company
        company, created = Company.objects.get_or_create(
            uid=comp_data['uid'],
            defaults={
                'name': comp_data['name'],
                'legal_form': comp_data['legal_form'],
                'street_address': comp_data['street_address'],
                'zip_code': comp_data['zip_code'],
                'city': comp_data['city'],
                'canton': comp_data['canton'],
                'purpose': comp_data['purpose'],
            }
        )
        
        created_companies.append(company)
        
        # Create publication
        pub_date = date.today() - timedelta(days=random.randint(0, 3))
        
        raw_content = f"""
        {comp_data['announcement_type'].upper()}: {comp_data['name']}
        UID: {comp_data['uid']}
        Legal Form: {comp_data['legal_form']}
        Address: {comp_data['street_address']}, {comp_data['zip_code']} {comp_data['city']}, {comp_data['canton']}
        Purpose: {comp_data['purpose']}
        Publication Date: {pub_date}
        """
        
        Publication.objects.get_or_create(
            company=company,
            publication_date=pub_date,
            announcement_type=comp_data['announcement_type'],
            defaults={
                'raw_content': raw_content.strip(),
                'processed': True,
            }
        )
        
        print(f"✓ Created: {company.name} ({comp_data['announcement_type']})")
    
    print(f"\nSample data created successfully!")
    print(f"Total companies: {Company.objects.count()}")
    print(f"Total publications: {Publication.objects.count()}")
    
    # Show today's stats
    today = date.today()
    today_registrations = Publication.objects.filter(
        publication_date=today, 
        announcement_type='registration'
    ).count()
    today_modifications = Publication.objects.filter(
        publication_date=today, 
        announcement_type='modification'
    ).count()
    
    print(f"\nToday's stats:")
    print(f"New registrations: {today_registrations}")
    print(f"Modifications: {today_modifications}")

if __name__ == '__main__':
    create_sample_data()