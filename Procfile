release: python manage.py migrate && python create_realistic_data.py
web: gunicorn swiss_company_extractor.wsgi:application --bind 0.0.0.0:$PORT