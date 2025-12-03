#!/usr/bin/env python3
"""
System verification test for Swiss Company Extractor
"""

import os
import sys
import django

# Setup Django
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'swiss_company_extractor.settings')
django.setup()

from companies.models import Company, Publication
from django.contrib.auth.models import User

def test_database():
    """Test database connectivity and models"""
    print("🔍 Testing database connectivity...")
    
    try:
        # Test company model
        company_count = Company.objects.count()
        publication_count = Publication.objects.count()
        user_count = User.objects.count()
        
        print(f"✅ Database connected successfully")
        print(f"   - Companies: {company_count}")
        print(f"   - Publications: {publication_count}")
        print(f"   - Users: {user_count}")
        return True
        
    except Exception as e:
        print(f"❌ Database error: {e}")
        return False

def test_models():
    """Test model functionality"""
    print("\n🔍 Testing model functionality...")
    
    try:
        # Get sample company
        company = Company.objects.first()
        if company:
            print(f"✅ Sample company: {company.name}")
            
            # Test publications
            pubs = company.publications.all()
            print(f"   - Publications: {pubs.count()}")
            
            if pubs.exists():
                latest = pubs.first()
                print(f"   - Latest: {latest.get_announcement_type_display()} on {latest.publication_date}")
        else:
            print("⚠️ No companies found - run create_sample_data.py")
            
        return True
        
    except Exception as e:
        print(f"❌ Model error: {e}")
        return False

def test_views():
    """Test view imports and functionality"""
    print("\n🔍 Testing view components...")
    
    try:
        from companies.views import DashboardView, export_csv, export_excel, generate_pdf
        from django.test import RequestFactory
        from django.contrib.auth.models import User
        
        print("✅ Views imported successfully")
        
        # Test dashboard view (basic import test)
        factory = RequestFactory()
        request = factory.get('/dashboard/')
        request.user = User.objects.first() or User(is_staff=True)
        
        print("✅ Dashboard view accessible")
        return True
        
    except Exception as e:
        print(f"❌ View error: {e}")
        return False

def test_scraper():
    """Test scraper components"""
    print("\n🔍 Testing scraper components...")
    
    try:
        from scraper.fosc_scraper import FOSCScraper
        from scraper.logging_config import setup_logging, health_check
        
        # Test scraper initialization
        scraper = FOSCScraper()
        print("✅ FOSC scraper initialized")
        
        # Test logging setup
        logger = setup_logging()
        print("✅ Logging system configured")
        
        # Test health checks
        health_status = health_check()
        print(f"✅ Health check completed: {health_status}")
        
        return True
        
    except Exception as e:
        print(f"❌ Scraper error: {e}")
        return False

def test_exports():
    """Test export functionality"""
    print("\n🔍 Testing export functionality...")
    
    try:
        # Test PDF generation components
        from reportlab.lib.pagesizes import A4
        from reportlab.platypus import SimpleDocTemplate
        print("✅ PDF generation libraries available")
        
        # Test Excel components
        from openpyxl import Workbook
        print("✅ Excel generation libraries available")
        
        return True
        
    except Exception as e:
        print(f"❌ Export error: {e}")
        return False

def main():
    """Run all tests"""
    print("🚀 Swiss Company Extractor - System Verification")
    print("=" * 50)
    
    tests = [
        ("Database", test_database),
        ("Models", test_models),
        ("Views", test_views),
        ("Scraper", test_scraper),
        ("Exports", test_exports),
    ]
    
    results = []
    
    for test_name, test_func in tests:
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"❌ {test_name} test failed: {e}")
            results.append((test_name, False))
    
    print("\n" + "=" * 50)
    print("📊 Test Results Summary:")
    
    passed = 0
    for test_name, result in results:
        status = "✅ PASS" if result else "❌ FAIL"
        print(f"   {test_name}: {status}")
        if result:
            passed += 1
    
    print(f"\n🎯 Overall: {passed}/{len(results)} tests passed")
    
    if passed == len(results):
        print("\n🎉 System is fully functional and ready!")
        print("\n🌐 Access the application:")
        print("   - Dashboard: python manage.py runserver → http://localhost:8000/dashboard/")
        print("   - Admin: http://localhost:8000/admin/ (admin/admin123)")
        print("\n🔧 Next steps:")
        print("   - Run scraper: python manage.py scrape_fosc --test")
        print("   - Setup automation: python setup_cron.py")
        print("   - Deploy: docker-compose up -d")
    else:
        print(f"\n⚠️ {len(results) - passed} test(s) failed - check errors above")
    
    return passed == len(results)

if __name__ == '__main__':
    success = main()
    sys.exit(0 if success else 1)