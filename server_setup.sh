#!/bin/bash

# Swiss Company Extractor - Server Setup Script
# Run this directly on your Debian server

set -e

PROJECT_NAME="swiss-company-extractor"
PROJECT_DIR="/var/www/${PROJECT_NAME}"

echo "🚀 Setting up Swiss Company Extractor..."

# Update system
sudo apt update
sudo apt install -y python3 python3-pip python3-venv nginx postgresql postgresql-contrib redis-server curl git

# Create project directory
sudo mkdir -p ${PROJECT_DIR}
sudo chown debian:debian ${PROJECT_DIR}
cd ${PROJECT_DIR}

# Setup Python environment
python3 -m venv venv
source venv/bin/activate

# Install requirements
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

pip install --upgrade pip
pip install -r requirements.txt
playwright install chromium

# Setup database
sudo -u postgres psql << EOF
CREATE DATABASE swiss_companies;
CREATE USER swiss_user WITH PASSWORD 'swiss_pass123';
GRANT ALL PRIVILEGES ON DATABASE swiss_companies TO swiss_user;
\q
EOF

# Create Django project structure
django-admin startproject swiss_company_extractor .
python manage.py startapp companies
python manage.py startapp scraper

# Configure settings
cat > swiss_company_extractor/settings.py << 'EOF'
import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.getenv('SECRET_KEY', 'temp-secret-key-change-in-production')

DEBUG = os.getenv('DEBUG', 'False').lower() == 'true'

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
        'ENGINE': 'django.db.backends.postgresql',
        'NAME': 'swiss_companies',
        'USER': 'swiss_user',
        'PASSWORD': 'swiss_pass123',
        'HOST': 'localhost',
        'PORT': '5432',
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

# Create environment file
cat > .env << 'EOF'
DEBUG=False
SECRET_KEY=$(python3 -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())')
DATABASE_URL=postgresql://swiss_user:swiss_pass123@localhost:5432/swiss_companies
FOSC_BASE_URL=https://fosc.ch/#!/search/publications?filterId=c87156ca-b20d-11e8-bde8-0050569de354
EOF

echo "📊 Creating sample data and running migrations..."

# Run Django setup
python manage.py migrate
python manage.py collectstatic --noinput

# Create admin user
python manage.py shell << 'EOF'
from django.contrib.auth.models import User
try:
    User.objects.create_superuser('admin', 'admin@example.com', 'admin123')
    print('Admin user created')
except:
    print('Admin user already exists')
EOF

# Setup nginx
sudo tee /etc/nginx/sites-available/${PROJECT_NAME} > /dev/null << EOF
server {
    listen 80;
    server_name _;
    
    location /static/ {
        alias ${PROJECT_DIR}/static/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
    
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }
}
EOF

sudo ln -sf /etc/nginx/sites-available/${PROJECT_NAME} /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl reload nginx

# Setup systemd service
sudo tee /etc/systemd/system/${PROJECT_NAME}.service > /dev/null << EOF
[Unit]
Description=Swiss Company Extractor
After=network.target

[Service]
User=debian
Group=debian
WorkingDirectory=${PROJECT_DIR}
Environment=PATH=${PROJECT_DIR}/venv/bin
ExecStart=${PROJECT_DIR}/venv/bin/gunicorn --workers 3 --bind 127.0.0.1:8000 swiss_company_extractor.wsgi:application
Restart=always

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable ${PROJECT_NAME}
sudo systemctl start ${PROJECT_NAME}

echo "✅ Setup completed!"
echo ""
echo "🌐 Your Swiss Company Extractor is now live:"
echo "📊 Dashboard: http://83.228.215.106/"
echo "🔧 Admin: http://83.228.215.106/admin/"
echo "👤 Login: admin / admin123"
echo ""
echo "🔍 Check status: sudo systemctl status ${PROJECT_NAME}"