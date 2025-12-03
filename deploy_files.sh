#!/bin/bash

# Swiss Company Extractor - File Upload Script
# This copies all project files to the server

set -e

SERVER="debian@83.228.215.106"
REMOTE_DIR="/var/www/swiss-company-extractor"

echo "🚀 Deploying Swiss Company Extractor files to server..."

# Copy all project files except venv and cache
echo "📁 Copying project files..."
rsync -avz \
    --exclude='venv/' \
    --exclude='__pycache__/' \
    --exclude='*.pyc' \
    --exclude='.git/' \
    --exclude='db.sqlite3' \
    --exclude='logs/' \
    --exclude='node_modules/' \
    ./ "${SERVER}:${REMOTE_DIR}/"

echo "✅ Files copied successfully!"

echo "🔧 Now run these commands on your server:"
echo "cd ${REMOTE_DIR}"
echo "source venv/bin/activate"
echo "pip install -r requirements.txt"
echo "python manage.py migrate"
echo "python manage.py collectstatic --noinput"
echo "python create_realistic_data.py"

echo ""
echo "🌐 Then start the server with:"
echo "python manage.py runserver 0.0.0.0:8000"