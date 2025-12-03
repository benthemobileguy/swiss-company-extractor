#!/bin/bash

# Swiss Company Extractor - Server Deployment Script
# Usage: ./deploy_to_server.sh [ssh-key-path]

set -e

# Configuration
SERVER_USER="debian"
SERVER_HOST="83.228.215.106"
SSH_KEY="${1:-~/.ssh/id_rsa}"
PROJECT_NAME="swiss-company-extractor"
DOMAIN="swiss-companies.demo"

echo "🚀 Deploying Swiss Company Extractor to server..."
echo "📡 Server: ${SERVER_USER}@${SERVER_HOST}"
echo "🔑 SSH Key: ${SSH_KEY}"

# Test SSH connection
echo "🔌 Testing SSH connection..."
ssh -i "${SSH_KEY}" -o ConnectTimeout=10 "${SERVER_USER}@${SERVER_HOST}" "echo 'SSH connection successful!'"

# Create deployment directory
ssh -i "${SSH_KEY}" "${SERVER_USER}@${SERVER_HOST}" "
    sudo mkdir -p /var/www/${PROJECT_NAME}
    sudo chown ${SERVER_USER}:${SERVER_USER} /var/www/${PROJECT_NAME}
"

# Copy project files
echo "📁 Copying project files..."
rsync -avz -e "ssh -i ${SSH_KEY}" \
    --exclude='venv/' \
    --exclude='__pycache__/' \
    --exclude='*.pyc' \
    --exclude='.git/' \
    --exclude='db.sqlite3' \
    --exclude='logs/' \
    ./ "${SERVER_USER}@${SERVER_HOST}:/var/www/${PROJECT_NAME}/"

# Run server setup
ssh -i "${SSH_KEY}" "${SERVER_USER}@${SERVER_HOST}" "
    cd /var/www/${PROJECT_NAME}
    
    echo '📦 Installing system dependencies...'
    sudo apt update
    sudo apt install -y python3 python3-pip python3-venv nginx postgresql postgresql-contrib redis-server
    
    echo '🐍 Setting up Python environment...'
    python3 -m venv venv
    source venv/bin/activate
    pip install --upgrade pip
    pip install -r requirements.txt
    
    echo '🎭 Installing Playwright...'
    playwright install chromium
    
    echo '🗄️ Setting up database...'
    sudo -u postgres psql -c \"CREATE DATABASE swiss_companies;\" || true
    sudo -u postgres psql -c \"CREATE USER swiss_user WITH PASSWORD 'swiss_pass123';\" || true
    sudo -u postgres psql -c \"GRANT ALL PRIVILEGES ON DATABASE swiss_companies TO swiss_user;\" || true
    
    echo '⚙️ Configuring environment...'
    cat > .env << EOF
DEBUG=False
DATABASE_URL=postgresql://swiss_user:swiss_pass123@localhost:5432/swiss_companies
REDIS_URL=redis://localhost:6379/0
SECRET_KEY=\$(python3 -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())')
ALLOWED_HOSTS=${SERVER_HOST},${DOMAIN},localhost
FOSC_BASE_URL=https://fosc.ch/#!/search/publications?filterId=c87156ca-b20d-11e8-bde8-0050569de354
EOF
    
    echo '🗃️ Running Django setup...'
    source venv/bin/activate
    python manage.py migrate
    python manage.py collectstatic --noinput
    
    echo '👤 Creating admin user...'
    python manage.py shell -c \"
from django.contrib.auth.models import User
try:
    User.objects.create_superuser('admin', 'admin@example.com', 'admin123')
    print('Admin user created')
except:
    print('Admin user already exists')
\"
    
    echo '📊 Creating realistic sample data...'
    python create_realistic_data.py
"

# Setup nginx
ssh -i "${SSH_KEY}" "${SERVER_USER}@${SERVER_HOST}" "
    echo '🌐 Configuring nginx...'
    sudo tee /etc/nginx/sites-available/${PROJECT_NAME} > /dev/null << 'EOF'
server {
    listen 80;
    server_name ${SERVER_HOST} ${DOMAIN};
    
    location /static/ {
        alias /var/www/${PROJECT_NAME}/static/;
        expires 1y;
        add_header Cache-Control \"public, immutable\";
    }
    
    location /media/ {
        alias /var/www/${PROJECT_NAME}/media/;
        expires 1y;
        add_header Cache-Control \"public, immutable\";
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
"

# Setup systemd service
ssh -i "${SSH_KEY}" "${SERVER_USER}@${SERVER_HOST}" "
    echo '⚙️ Setting up systemd service...'
    sudo tee /etc/systemd/system/${PROJECT_NAME}.service > /dev/null << EOF
[Unit]
Description=Swiss Company Extractor
After=network.target

[Service]
User=${SERVER_USER}
Group=${SERVER_USER}
WorkingDirectory=/var/www/${PROJECT_NAME}
Environment=PATH=/var/www/${PROJECT_NAME}/venv/bin
ExecStart=/var/www/${PROJECT_NAME}/venv/bin/gunicorn --workers 3 --bind 127.0.0.1:8000 swiss_company_extractor.wsgi:application
Restart=always

[Install]
WantedBy=multi-user.target
EOF
    
    sudo systemctl daemon-reload
    sudo systemctl enable ${PROJECT_NAME}
    sudo systemctl start ${PROJECT_NAME}
"

echo "✅ Deployment completed!"
echo ""
echo "🌐 Your Swiss Company Extractor is now live:"
echo "📊 Dashboard: http://${SERVER_HOST}/dashboard/"
echo "🔧 Admin: http://${SERVER_HOST}/admin/"
echo "👤 Login: admin / admin123"
echo ""
echo "🔍 Check status:"
echo "sudo systemctl status ${PROJECT_NAME}"
echo ""
echo "📊 View logs:"
echo "sudo journalctl -u ${PROJECT_NAME} -f"