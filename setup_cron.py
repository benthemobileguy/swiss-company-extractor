#!/usr/bin/env python3
"""
Cron job setup script for Swiss Company Extractor
Creates daily automated scraping schedule
"""

import os
import subprocess
from pathlib import Path

def setup_daily_cron():
    """Set up daily cron job for FOSC scraping"""
    
    # Get project paths
    project_dir = Path(__file__).parent.absolute()
    python_path = project_dir / 'venv/bin/python'
    manage_py = project_dir / 'manage.py'
    
    # Create cron command
    cron_command = f"0 6 * * * cd {project_dir} && {python_path} {manage_py} scrape_fosc >> /var/log/fosc_scraper.log 2>&1"
    
    # Create log directory if it doesn't exist
    try:
        subprocess.run(['sudo', 'mkdir', '-p', '/var/log'], check=True)
        subprocess.run(['sudo', 'touch', '/var/log/fosc_scraper.log'], check=True)
        subprocess.run(['sudo', 'chmod', '666', '/var/log/fosc_scraper.log'], check=True)
    except subprocess.CalledProcessError as e:
        print(f"Warning: Could not set up log file: {e}")
    
    print("Setting up daily cron job...")
    print(f"Command: {cron_command}")
    print("\nTo install this cron job, run:")
    print(f'echo "{cron_command}" | crontab -')
    print("\nTo view current cron jobs:")
    print("crontab -l")
    print("\nTo remove cron jobs:")
    print("crontab -r")
    
    # Write cron setup to file
    with open(project_dir / 'cron_setup.sh', 'w') as f:
        f.write(f'''#!/bin/bash
# Swiss Company Extractor Cron Setup

# Add daily scraping job (runs at 6:00 AM)
echo "{cron_command}" | crontab -

echo "Cron job installed successfully!"
echo "The scraper will run daily at 6:00 AM"
echo "Logs will be written to /var/log/fosc_scraper.log"
''')
    
    os.chmod(project_dir / 'cron_setup.sh', 0o755)
    
    print(f"\nCron setup script created: {project_dir}/cron_setup.sh")
    print("Run './cron_setup.sh' to install the cron job")

def create_systemd_service():
    """Create systemd service for more advanced scheduling"""
    
    project_dir = Path(__file__).parent.absolute()
    python_path = project_dir / 'venv/bin/python'
    manage_py = project_dir / 'manage.py'
    
    service_content = f"""[Unit]
Description=Swiss Company Extractor Daily Scraper
After=network.target

[Service]
Type=oneshot
User=www-data
WorkingDirectory={project_dir}
ExecStart={python_path} {manage_py} scrape_fosc
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
"""

    timer_content = """[Unit]
Description=Run Swiss Company Extractor daily
Requires=fosc-scraper.service

[Timer]
OnCalendar=daily
Persistent=true

[Install]
WantedBy=timers.target
"""
    
    print("Systemd service files:")
    print("\n--- /etc/systemd/system/fosc-scraper.service ---")
    print(service_content)
    print("\n--- /etc/systemd/system/fosc-scraper.timer ---")
    print(timer_content)
    
    print("\nTo install systemd service:")
    print("sudo cp fosc-scraper.service /etc/systemd/system/")
    print("sudo cp fosc-scraper.timer /etc/systemd/system/")
    print("sudo systemctl daemon-reload")
    print("sudo systemctl enable fosc-scraper.timer")
    print("sudo systemctl start fosc-scraper.timer")

if __name__ == '__main__':
    print("Swiss Company Extractor - Cron Setup")
    print("=" * 50)
    
    setup_daily_cron()
    print("\n" + "=" * 50)
    create_systemd_service()