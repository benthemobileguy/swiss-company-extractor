import asyncio
from datetime import date, timedelta
from django.core.management.base import BaseCommand
from django.db import transaction
from asgiref.sync import sync_to_async
from companies.models import Company, Publication
from scraper.fosc_scraper import FOSCScraper
from scraper.logging_config import setup_logging, ScrapingMetrics, health_check, send_error_notification

class Command(BaseCommand):
    help = 'Scrape FOSC publications for company data'
    
    def add_arguments(self, parser):
        parser.add_argument(
            '--date',
            type=str,
            help='Date to scrape (YYYY-MM-DD format). Defaults to today.',
        )
        parser.add_argument(
            '--days-back',
            type=int,
            default=0,
            help='Number of days back from today to scrape',
        )
        parser.add_argument(
            '--test',
            action='store_true',
            help='Run in test mode (show browser)',
        )
    
    def handle(self, *args, **options):
        # Setup logging
        logger = setup_logging()
        metrics = ScrapingMetrics()
        
        # Perform health checks
        if not options['test']:
            health_status = health_check()
            if not all(health_status.values()):
                logger.warning("Some health checks failed, proceeding anyway")
        
        target_date = date.today()
        
        if options['date']:
            try:
                target_date = date.fromisoformat(options['date'])
            except ValueError:
                error_msg = 'Invalid date format. Use YYYY-MM-DD'
                logger.error(error_msg)
                self.stdout.write(self.style.ERROR(error_msg))
                return
        
        if options['days_back']:
            target_date = target_date - timedelta(days=options['days_back'])
        
        logger.info(f"Starting FOSC scraping for {target_date}")
        self.stdout.write(f"Scraping FOSC data for {target_date}")
        
        metrics.start()
        
        try:
            # Run the async scraper
            asyncio.run(self.run_scraper(target_date, options['test'], logger, metrics))
        except Exception as e:
            error_msg = f"Critical error in scraping process: {e}"
            logger.error(error_msg)
            metrics.add_error(error_msg)
            send_error_notification(error_msg)
            raise
        finally:
            metrics.end()
            metrics.log_summary(logger)
    
    async def run_scraper(self, target_date, test_mode=False, logger=None, metrics=None):
        scraper = FOSCScraper()
        
        if test_mode:
            scraper.headless = False
            self.stdout.write("Running in test mode (browser visible)")
            if logger:
                logger.info("Running in test mode (browser visible)")
        
        try:
            publications = await scraper.scrape_daily_publications(target_date)
            
            if metrics:
                metrics.companies_found = len(publications)
            
            self.stdout.write(f"Found {len(publications)} publications")
            if logger:
                logger.info(f"Found {len(publications)} publications")
            
            if not publications:
                self.stdout.write("No publications found")
                if logger:
                    logger.warning("No publications found")
                return
            
            # Save to database
            saved_count = await self.save_publications_async(publications, logger, metrics)
            
            if metrics:
                metrics.companies_saved = saved_count
            
            success_msg = f'Successfully saved {saved_count} publications to database'
            self.stdout.write(self.style.SUCCESS(success_msg))
            if logger:
                logger.info(success_msg)
            
        except Exception as e:
            error_msg = f'Error during scraping: {e}'
            self.stdout.write(self.style.ERROR(error_msg))
            if logger:
                logger.error(error_msg)
            if metrics:
                metrics.add_error(error_msg)
            raise
    
    async def save_publications_async(self, publications_data, logger=None, metrics=None):
        saved_count = 0
        
        for pub_data in publications_data:
            try:
                # Use sync_to_async for database operations
                company, created = await sync_to_async(Company.objects.get_or_create)(
                    uid=pub_data['uid'] if pub_data['uid'] else None,
                    defaults={
                        'name': pub_data['company_name'],
                        'legal_form': pub_data['legal_form'],
                        'street_address': pub_data['address'],
                        'city': pub_data['city'],
                        'canton': pub_data['canton'],
                        'zip_code': pub_data['zip_code'],
                        'purpose': pub_data['purpose'],
                    }
                )
                
                if not created:
                    # Update company info if new data available
                    updated = False
                    for field in ['name', 'legal_form', 'street_address', 'city', 'canton', 'zip_code', 'purpose']:
                        field_key = field.replace('street_address', 'address')
                        new_value = pub_data.get(field_key, '')
                        if new_value and not getattr(company, field):
                            setattr(company, field, new_value)
                            updated = True
                    if updated:
                        await sync_to_async(company.save)()
                
                # Create publication record
                publication, pub_created = await sync_to_async(Publication.objects.get_or_create)(
                    company=company,
                    publication_date=pub_data['publication_date'],
                    announcement_type=pub_data['announcement_type'],
                    defaults={
                        'raw_content': pub_data['raw_content'],
                        'processed': True,
                    }
                )
                
                if pub_created:
                    saved_count += 1
                    if created:
                        self.stdout.write(f"✓ New company: {company.name}")
                    else:
                        self.stdout.write(f"✓ New publication for: {company.name}")
                else:
                    self.stdout.write(f"- Duplicate: {company.name}")
                    
            except Exception as e:
                self.stdout.write(f"Error saving publication: {e}")
                continue
        
        return saved_count