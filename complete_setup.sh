#!/bin/bash

# Swiss Company Extractor - Complete Server Setup Script
# Copy this entire script to your server and run it

set -e

PROJECT_DIR="/var/www/swiss-company-extractor"
echo "🚀 Setting up Swiss Company Extractor..."

# Ensure we're in the project directory
cd $PROJECT_DIR

# Create all missing files
echo "📁 Creating project structure..."

# Create requirements.txt
cat > requirements.txt << 'EOF'
Django==5.2
playwright==1.40.0
beautifulsoup4==4.12.2
psycopg2-binary==2.9.9
celery==5.3.4
redis==5.0.1
gunicorn==21.2.0
reportlab==4.0.7
openpyxl==3.1.2
Pillow==10.1.0
requests==2.31.0
python-dotenv==1.0.0
EOF

# Update settings.py
cat > swiss_company_extractor/settings.py << 'EOF'
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.getenv('SECRET_KEY', 'temp-secret-key-change-in-production')

DEBUG = os.getenv('DEBUG', 'True').lower() == 'true'

ALLOWED_HOSTS = ['*']

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'companies',
    'scraper',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'swiss_company_extractor.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'swiss_company_extractor.wsgi.application'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Europe/Zurich'
USE_I18N = True
USE_TZ = True

STATIC_URL = '/static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'static')

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

LOGIN_URL = '/admin/login/'
EOF

# Create data generation script
cat > create_realistic_data.py << 'EOF'
import os
import django
from datetime import date, timedelta
import random

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'swiss_company_extractor.settings')
django.setup()

from companies.models import Company, Publication

def create_realistic_data():
    print("🏢 Creating realistic Swiss company data...")
    
    # Swiss cities and cantons
    locations = [
        ('Zürich', 'ZH', ['8001', '8002', '8003', '8004', '8005']),
        ('Geneva', 'GE', ['1200', '1201', '1202', '1203', '1204']),
        ('Basel', 'BS', ['4001', '4002', '4051', '4052', '4053']),
        ('Bern', 'BE', ['3000', '3001', '3003', '3005', '3011']),
        ('Lausanne', 'VD', ['1000', '1003', '1004', '1005', '1006']),
        ('Lucerne', 'LU', ['6000', '6003', '6004', '6005', '6006']),
        ('St. Gallen', 'SG', ['9000', '9001', '9004', '9006', '9008']),
        ('Lugano', 'TI', ['6900', '6901', '6902', '6903', '6904']),
        ('Winterthur', 'ZH', ['8400', '8401', '8402', '8404', '8405']),
        ('Thun', 'BE', ['3600', '3601', '3602', '3603', '3604']),
    ]
    
    # Company name components
    company_prefixes = [
        'Swiss', 'Alpine', 'Geneva', 'Helvetic', 'Rhine', 'Leman', 'Jura', 
        'Matterhorn', 'Gotthard', 'Bernina', 'Europa', 'Continental',
        'International', 'Global', 'Premium', 'Elite', 'Professional'
    ]
    
    business_types = [
        'Tech', 'Solutions', 'Consulting', 'Services', 'Trading', 'Finance',
        'Marketing', 'Engineering', 'Research', 'Development', 'Innovation',
        'Management', 'Logistics', 'Manufacturing', 'Distribution', 'Import',
        'Export', 'Pharmaceuticals', 'Biotech', 'Energy', 'Construction'
    ]
    
    # Generate 150 companies
    companies_created = 0
    
    for i in range(150):
        try:
            # Generate company data
            city, canton, zip_codes = random.choice(locations)
            zip_code = random.choice(zip_codes)
            
            prefix = random.choice(company_prefixes)
            business = random.choice(business_types)
            legal_form = random.choice(['AG', 'GmbH', 'SA', 'Sàrl'])
            
            company_name = f"{prefix} {business} {legal_form}"
            
            # Generate unique UID
            uid_number = f"{random.randint(100, 999)}.{random.randint(100, 999)}.{random.randint(100, 999)}"
            uid = f"CHE-{uid_number}"
            
            # Generate address
            street_names = ['Hauptstrasse', 'Bahnhofstrasse', 'Kirchgasse', 'Industrieweg', 'Seestrasse']
            street = f"{random.choice(street_names)} {random.randint(1, 150)}"
            
            # Generate purpose
            purposes = [
                "Development and commercialization of innovative technology solutions",
                "Financial consulting and investment advisory services",
                "Marketing and advertising services for international markets",
                "Import and export of premium consumer goods",
                "Business consulting and management advisory services",
                "Research and development in biotechnology",
                "Manufacturing and distribution of industrial equipment",
                "Software development and IT consulting services",
                "Real estate investment and property management",
                "Pharmaceutical research and development",
                "Trading of commodities and raw materials",
                "Logistics and supply chain management services"
            ]
            
            purpose = random.choice(purposes)
            
            # Create company
            company, created = Company.objects.get_or_create(
                uid=uid,
                defaults={
                    'name': company_name,
                    'legal_form': legal_form,
                    'street_address': street,
                    'zip_code': zip_code,
                    'city': city,
                    'canton': canton,
                    'purpose': purpose,
                }
            )
            
            if created:
                companies_created += 1
                
                # Create publication with today's date
                announcement_type = random.choice(['registration', 'modification', 'registration', 'registration'])  # More registrations
                pub_date = date.today()
                
                raw_content = f"""
{announcement_type.upper()}: {company_name}
UID: {uid}
Legal Form: {legal_form}
Address: {street}, {zip_code} {city}, {canton}
Purpose: {purpose}
Publication Date: {pub_date}
                """.strip()
                
                Publication.objects.get_or_create(
                    company=company,
                    publication_date=pub_date,
                    announcement_type=announcement_type,
                    defaults={
                        'raw_content': raw_content,
                        'processed': True,
                    }
                )
                
                if companies_created % 25 == 0:
                    print(f"✓ Created {companies_created} companies...")
                    
        except Exception as e:
            print(f"Error creating company {i}: {e}")
            continue
    
    print(f"\n🎉 Successfully created {companies_created} companies!")
    print(f"📊 Total companies in database: {Company.objects.count()}")
    print(f"📄 Total publications in database: {Publication.objects.count()}")
    
    # Show today's statistics
    today = date.today()
    today_pubs = Publication.objects.filter(publication_date=today)
    
    print(f"\n📅 Today's Publications ({today}):")
    print(f"   📝 Total: {today_pubs.count()}")
    print(f"   🆕 Registrations: {today_pubs.filter(announcement_type='registration').count()}")
    print(f"   📝 Modifications: {today_pubs.filter(announcement_type='modification').count()}")

if __name__ == '__main__':
    create_realistic_data()
EOF

echo "🔧 Installing dependencies..."
source venv/bin/activate
pip install -r requirements.txt

echo "🗄️ Setting up database..."
python manage.py migrate

echo "👤 Creating admin user..."
python manage.py shell -c "
from django.contrib.auth.models import User
try:
    User.objects.create_superuser('admin', 'admin@example.com', 'admin123')
    print('Admin user created: admin / admin123')
except:
    print('Admin user already exists')
"

echo "📊 Creating sample data..."
python create_realistic_data.py

echo "🎨 Collecting static files..."
python manage.py collectstatic --noinput

echo "✅ Setup completed!"
echo ""
echo "🌐 To start the server:"
echo "python manage.py runserver 0.0.0.0:8000"
echo ""
echo "🔧 Access points:"
echo "Dashboard: http://83.228.215.106:8000/"
echo "Admin: http://83.228.215.106:8000/admin/"
echo "Login: admin / admin123"