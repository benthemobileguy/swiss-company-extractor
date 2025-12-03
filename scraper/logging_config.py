"""
Enhanced logging configuration for Swiss Company Extractor
"""

import logging
import os
from datetime import datetime
from pathlib import Path

def setup_logging():
    """Configure logging for the scraper"""
    
    # Create logs directory
    log_dir = Path(__file__).parent.parent / 'logs'
    log_dir.mkdir(exist_ok=True)
    
    # Configure logging format
    formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # File handler for general logs
    today = datetime.now().strftime('%Y-%m-%d')
    log_file = log_dir / f'scraper_{today}.log'
    
    file_handler = logging.FileHandler(log_file)
    file_handler.setLevel(logging.INFO)
    file_handler.setFormatter(formatter)
    
    # Error file handler
    error_file = log_dir / f'errors_{today}.log'
    error_handler = logging.FileHandler(error_file)
    error_handler.setLevel(logging.ERROR)
    error_handler.setFormatter(formatter)
    
    # Console handler
    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(formatter)
    
    # Configure root logger
    root_logger = logging.getLogger('scraper')
    root_logger.setLevel(logging.INFO)
    root_logger.addHandler(file_handler)
    root_logger.addHandler(error_handler)
    root_logger.addHandler(console_handler)
    
    return root_logger

class ScrapingMetrics:
    """Track scraping performance and errors"""
    
    def __init__(self):
        self.start_time = None
        self.end_time = None
        self.companies_found = 0
        self.companies_saved = 0
        self.errors = []
        self.warnings = []
    
    def start(self):
        self.start_time = datetime.now()
    
    def end(self):
        self.end_time = datetime.now()
    
    def add_error(self, error_msg):
        self.errors.append(f"{datetime.now()}: {error_msg}")
    
    def add_warning(self, warning_msg):
        self.warnings.append(f"{datetime.now()}: {warning_msg}")
    
    def get_duration(self):
        if self.start_time and self.end_time:
            return (self.end_time - self.start_time).total_seconds()
        return 0
    
    def get_summary(self):
        return {
            'duration_seconds': self.get_duration(),
            'companies_found': self.companies_found,
            'companies_saved': self.companies_saved,
            'error_count': len(self.errors),
            'warning_count': len(self.warnings),
            'success_rate': (self.companies_saved / self.companies_found * 100) if self.companies_found > 0 else 0
        }
    
    def log_summary(self, logger):
        summary = self.get_summary()
        
        logger.info("Scraping Summary:")
        logger.info(f"  Duration: {summary['duration_seconds']:.2f} seconds")
        logger.info(f"  Companies found: {summary['companies_found']}")
        logger.info(f"  Companies saved: {summary['companies_saved']}")
        logger.info(f"  Success rate: {summary['success_rate']:.1f}%")
        logger.info(f"  Errors: {summary['error_count']}")
        logger.info(f"  Warnings: {summary['warning_count']}")
        
        if self.errors:
            logger.error("Errors encountered:")
            for error in self.errors:
                logger.error(f"  {error}")
        
        if self.warnings:
            logger.warning("Warnings:")
            for warning in self.warnings:
                logger.warning(f"  {warning}")

def send_error_notification(error_msg, email=None):
    """Send error notification (email, webhook, etc.)"""
    
    logger = logging.getLogger('scraper')
    
    # Log the error
    logger.error(f"CRITICAL ERROR: {error_msg}")
    
    # TODO: Implement email notification
    if email:
        try:
            # Placeholder for email notification
            logger.info(f"Would send error notification to {email}")
        except Exception as e:
            logger.error(f"Failed to send notification: {e}")
    
    # TODO: Implement webhook notification
    # webhook_url = os.getenv('ERROR_WEBHOOK_URL')
    # if webhook_url:
    #     try:
    #         requests.post(webhook_url, json={'error': error_msg})
    #     except Exception as e:
    #         logger.error(f"Failed to send webhook: {e}")

def health_check():
    """Perform basic health checks"""
    
    logger = logging.getLogger('scraper')
    
    checks = {
        'database': False,
        'internet': False,
        'disk_space': False
    }
    
    # Database check
    try:
        from companies.models import Company
        Company.objects.first()
        checks['database'] = True
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
    
    # Internet connectivity check
    try:
        import requests
        response = requests.get('https://google.com', timeout=10)
        checks['internet'] = response.status_code == 200
    except Exception as e:
        logger.error(f"Internet connectivity check failed: {e}")
    
    # Disk space check (basic)
    try:
        import shutil
        total, used, free = shutil.disk_usage('/')
        free_percent = free / total * 100
        checks['disk_space'] = free_percent > 10  # At least 10% free space
        if free_percent < 10:
            logger.warning(f"Low disk space: {free_percent:.1f}% free")
    except Exception as e:
        logger.error(f"Disk space check failed: {e}")
    
    all_healthy = all(checks.values())
    
    if all_healthy:
        logger.info("All health checks passed")
    else:
        logger.warning(f"Health check results: {checks}")
    
    return checks