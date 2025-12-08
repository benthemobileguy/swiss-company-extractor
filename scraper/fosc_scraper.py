import asyncio
import re
import json
import logging
from datetime import datetime, date
from typing import List, Dict, Optional
import os

from playwright.async_api import async_playwright, Page, Browser
from bs4 import BeautifulSoup
from django.conf import settings

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class FOSCScraper:
    def __init__(self):
        # Remove restrictive filter ID to get ALL publications
        self.base_url = 'https://fosc.ch/#!/search/publications'
        self.headless = True
        self.api_calls = []  # Store intercepted API calls
        
    async def scrape_daily_publications(self, target_date: date = None) -> List[Dict]:
        if target_date is None:
            target_date = date.today()
            
        logger.info(f"Starting FOSC scraping for date: {target_date}")
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=self.headless,
                args=['--no-sandbox', '--disable-web-security', '--disable-features=VizDisplayCompositor']
            )
            page = await browser.new_page()
            
            # Set up request interception to capture API calls
            await self._setup_request_interception(page)
            
            # Set user agent to avoid bot detection
            await page.set_extra_http_headers({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
            })
            
            try:
                logger.info(f"Navigating to: {self.base_url}")
                await page.goto(self.base_url, wait_until='networkidle', timeout=60000)
                
                # Wait for Angular app to fully load
                await page.wait_for_timeout(5000)
                
                # Try to set date filter (but don't restrict API calls)
                await self._set_date_filter(page, target_date)
                
                # Wait for data to load after date filter
                await page.wait_for_timeout(3000)
                
                # Extract publications using multiple strategies
                publications = await self._extract_all_publications(page)
                
                logger.info(f"Successfully extracted {len(publications)} publications")
                return publications
                
            except Exception as e:
                logger.error(f"Error scraping FOSC: {e}")
                return []
            finally:
                await browser.close()
    
    async def _setup_request_interception(self, page: Page):
        """Intercept network requests to find API endpoints and modify them to get ALL publications"""
        
        async def handle_request(route):
            request = route.request
            url = request.url
            
            # Intercept the publications API call and modify it to get ALL publications
            if '/api/v1/publications' in url:
                new_url = url
                
                # Remove restrictive rubric filters
                if 'rubrics=BH,HR' in url:
                    new_url = new_url.replace('rubrics=BH,HR', 'rubrics=')
                    logger.info("Removed restrictive rubrics filter")
                
                # Increase page size to maximum
                if 'pageRequest.size=100' in new_url:
                    new_url = new_url.replace('pageRequest.size=100', 'pageRequest.size=500')
                    logger.info("Increased page size to 500")
                
                # Remove strict date filters to get more data
                import re
                if 'publicationDateFrom' in new_url or 'publicationDateTo' in new_url:
                    new_url = re.sub(r'&?publicationDateFrom=[^&]*', '', new_url)
                    new_url = re.sub(r'&?publicationDateTo=[^&]*', '', new_url)
                    logger.info("Removed strict date filters")
                
                # Clean up URL
                new_url = new_url.replace('&&', '&').replace('?&', '?')
                
                if new_url != url:
                    logger.info(f"Modified API call from: {url}")
                    logger.info(f"To broader search: {new_url}")
                    await route.continue_(url=new_url)
                    return
            
            # Log other API calls for debugging
            if any(keyword in url.lower() for keyword in ['api', 'publication', 'search', 'data', 'json']):
                logger.info(f"Intercepted API call: {url}")
                self.api_calls.append(url)
            
            await route.continue_()
        
        async def handle_response(response):
            url = response.url
            # Log responses from potential API endpoints
            if '/api/v1/publications' in url and response.status == 200:
                try:
                    content_type = response.headers.get('content-type', '')
                    if 'json' in content_type:
                        data = await response.json()
                        total_elements = data.get('totalElements', 0)
                        page_size = data.get('size', 0)
                        current_page = data.get('number', 0)
                        logger.info(f"Publications API Response: Page {current_page}, Size {page_size}, Total {total_elements}")
                except Exception as e:
                    logger.warning(f"Could not parse API response: {e}")
        
        # Enable request interception
        await page.route('**/*', handle_request)
        page.on('response', handle_response)
    
    async def _set_date_filter(self, page: Page, target_date: date):
        """Set date filter to today's publications"""
        try:
            date_str = target_date.strftime('%d.%m.%Y')
            logger.info(f"Setting date filter to: {date_str}")
            
            # Wait for page to be fully loaded
            await page.wait_for_selector('body', timeout=30000)
            
            # Multiple strategies to find and set date filter
            date_selectors = [
                'input[type="date"]',
                'input[placeholder*="date" i]',
                'input[placeholder*="datum" i]',
                'input[name*="date" i]',
                '.date-picker input',
                '.datepicker input',
                '[ng-model*="date" i]',
                '[data-date]'
            ]
            
            for selector in date_selectors:
                try:
                    elements = await page.query_selector_all(selector)
                    for element in elements:
                        if await element.is_visible():
                            # Try different date formats
                            formats_to_try = [
                                target_date.strftime('%Y-%m-%d'),  # 2025-12-04
                                target_date.strftime('%d.%m.%Y'),  # 04.12.2025
                                target_date.strftime('%d/%m/%Y'),  # 04/12/2025
                            ]
                            
                            for date_format in formats_to_try:
                                try:
                                    await element.clear()
                                    await element.fill(date_format)
                                    await element.press('Enter')
                                    await page.wait_for_timeout(2000)
                                    logger.info(f"Date filter set using format: {date_format}")
                                    return
                                except:
                                    continue
                except:
                    continue
            
            # Try clicking date picker buttons or dropdowns
            date_button_selectors = [
                'button[aria-label*="date" i]',
                'button[title*="date" i]',
                '.btn[aria-label*="date" i]',
                '.date-picker-toggle',
                '.calendar-button'
            ]
            
            for selector in date_button_selectors:
                try:
                    element = await page.query_selector(selector)
                    if element and await element.is_visible():
                        await element.click()
                        await page.wait_for_timeout(1000)
                        break
                except:
                    continue
                    
        except Exception as e:
            logger.warning(f"Could not set date filter: {e}")
    
    async def _extract_all_publications(self, page: Page) -> List[Dict]:
        """Extract all publications with enhanced pagination handling"""
        all_publications = []
        page_count = 0
        max_pages = 20  # Aggressive pagination to get ALL data
        consecutive_empty_pages = 0
        
        # First, let's try to find the total count from the page
        await self._log_total_available(page)
        
        try:
            # Wait for initial data to load after date filter
            await page.wait_for_timeout(5000)
            
            while page_count < max_pages and consecutive_empty_pages < 2:
                page_count += 1
                logger.info(f"Processing page {page_count}")
                
                # Extract publications from current page
                page_publications = await self._extract_page_publications(page)
                
                if not page_publications:
                    consecutive_empty_pages += 1
                    logger.info(f"No publications found on page {page_count} (empty pages: {consecutive_empty_pages})")
                    
                    # Try to load more content by scrolling
                    await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
                    await page.wait_for_timeout(3000)
                    
                    # Check if there's a "Load More" or pagination
                    if not await self._try_load_more_content(page):
                        break
                else:
                    consecutive_empty_pages = 0  # Reset counter
                    all_publications.extend(page_publications)
                    logger.info(f"Found {len(page_publications)} publications on page {page_count}")
                
                # Try to navigate to next page
                if not await self._go_to_next_page(page):
                    logger.info("No more pages available")
                    break
                
                await page.wait_for_timeout(2000)  # Be respectful to the server
            
            # Remove duplicates
            unique_publications = self._remove_duplicates(all_publications)
            logger.info(f"Total unique publications: {len(unique_publications)}")
            
            return unique_publications
            
        except Exception as e:
            logger.error(f"Error in publication extraction: {e}")
            return all_publications
    
    async def _extract_page_publications(self, page: Page) -> List[Dict]:
        """Extract publications from current page"""
        publications = []
        
        try:
            # Get page content
            content = await page.content()
            soup = BeautifulSoup(content, 'html.parser')
            
            # Multiple strategies to find publication containers
            publication_selectors = [
                '.publication-item',
                '.result-item',
                '.list-item',
                '.publication',
                '.company-item',
                '[ng-repeat*="publication"]',
                '[ng-repeat*="result"]',
                'tbody tr',
                '.table-row',
                'article',
                '.card',
                '.entry'
            ]
            
            found_publications = False
            
            for selector in publication_selectors:
                try:
                    elements = soup.select(selector)
                    
                    if elements and len(elements) >= 5:  # Likely publication list
                        logger.info(f"Found {len(elements)} potential publications with selector: {selector}")
                        
                        for element in elements:
                            pub_data = self._parse_publication_element(element)
                            if pub_data:
                                publications.append(pub_data)
                        
                        if publications:
                            found_publications = True
                            break
                            
                except Exception as e:
                    logger.debug(f"Error with selector {selector}: {e}")
                    continue
            
            # Fallback: Look for any text patterns that might be publications
            if not found_publications:
                publications = self._extract_text_based_publications(content)
            
            return publications
            
        except Exception as e:
            logger.error(f"Error extracting page publications: {e}")
            return []
    
    def _parse_publication_element(self, element) -> Optional[Dict]:
        """Parse individual publication element"""
        try:
            text_content = element.get_text(strip=True)
            
            if len(text_content) < 10:  # More permissive length check
                return None
            
            # Look for Swiss company indicators (expanded list)
            swiss_indicators = ['CHE-', 'CHE ', 'AG', 'GmbH', 'SA', 'Sàrl', 'Ltd', 'Inc', 'Einzelfirma', 'Kollektivgesellschaft', 'Switzerland', 'Swiss', 'Schweiz']
            has_indicator = any(indicator in text_content for indicator in swiss_indicators)
            
            # Debug logging for rejected content
            if not has_indicator:
                logger.debug(f"Rejected (no Swiss indicators): {text_content[:100]}...")
                return None
            
            logger.debug(f"Processing Swiss publication: {text_content[:100]}...")
            
            # Extract company information
            company_data = self._parse_company_text(text_content)
            
            if not company_data.get('name'):
                logger.debug(f"Rejected (no company name found): {text_content[:100]}...")
                return None
                
            return {
                'company_name': company_data.get('name', ''),
                'uid': company_data.get('uid', ''),
                'legal_form': company_data.get('legal_form', ''),
                'address': company_data.get('address', ''),
                'city': company_data.get('city', ''),
                'canton': company_data.get('canton', ''),
                'zip_code': company_data.get('zip_code', ''),
                'purpose': company_data.get('purpose', ''),
                'announcement_type': self._classify_announcement_type(text_content),
                'raw_content': text_content,
                'publication_date': date.today()
            }
            
        except Exception as e:
            logger.debug(f"Error parsing publication element: {e}")
            return None
    
    def _parse_company_text(self, text: str) -> Dict:
        """Extract company information from text"""
        company_data = {}
        
        # Enhanced UID extraction
        uid_patterns = [
            r'CHE[- ]?(\d{3}[. ]?\d{3}[. ]?\d{3})',
            r'UID[:\s]*CHE[- ]?(\d{3}[. ]?\d{3}[. ]?\d{3})',
        ]
        
        for pattern in uid_patterns:
            uid_match = re.search(pattern, text, re.IGNORECASE)
            if uid_match:
                uid = uid_match.group(0).replace(' ', '').replace('.', '')
                company_data['uid'] = uid
                break
        
        # Enhanced company name extraction
        name_patterns = [
            r'^([^,\n]+(?:AG|GmbH|SA|Sàrl|Ltd|Inc|Einzelfirma))',
            r'Firma:\s*([^,\n]+)',
            r'Raison sociale:\s*([^,\n]+)',
            r'^([A-Z][^,\n]{5,100})',
        ]
        
        for pattern in name_patterns:
            name_match = re.search(pattern, text.strip(), re.MULTILINE | re.IGNORECASE)
            if name_match:
                name = name_match.group(1).strip()
                name = re.sub(r'\s+', ' ', name)
                if len(name) > 3 and len(name) < 150:
                    company_data['name'] = name
                    break
        
        # Legal form extraction
        legal_forms = {
            'AG': r'\bAG\b',
            'GmbH': r'\bGmbH\b', 
            'SA': r'\bSA\b',
            'Sàrl': r'\bSàrl\b',
            'Einzelfirma': r'\bEinzelfirma\b',
            'Kollektivgesellschaft': r'\bKollektivgesellschaft\b',
            'Kommanditgesellschaft': r'\bKommanditgesellschaft\b'
        }
        
        for form, pattern in legal_forms.items():
            if re.search(pattern, text, re.IGNORECASE):
                company_data['legal_form'] = form
                break
        
        # Address extraction
        address_patterns = [
            r'(\d{4})\s+([A-Za-zÀ-ÿ\s\-\']{2,40})(?:\s*,\s*([A-Z]{2}))?',
            r'Adresse:\s*([^,\n]+),?\s*(\d{4})\s+([A-Za-zÀ-ÿ\s\-\']{2,40})',
        ]
        
        for pattern in address_patterns:
            address_match = re.search(pattern, text, re.IGNORECASE)
            if address_match:
                groups = address_match.groups()
                if len(groups) >= 2:
                    company_data['zip_code'] = groups[0] if groups[0].isdigit() else groups[1]
                    company_data['city'] = groups[1] if groups[0].isdigit() else groups[2] if len(groups) > 2 else groups[0]
                    if len(groups) > 2 and groups[2]:
                        company_data['canton'] = groups[2]
                break
        
        # Purpose extraction
        purpose_patterns = [
            r'Zweck:\s*([^.]{10,300})',
            r'But:\s*([^.]{10,300})',
            r'Purpose:\s*([^.]{10,300})',
            r'Gegenstand:\s*([^.]{10,300})'
        ]
        
        for pattern in purpose_patterns:
            purpose_match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
            if purpose_match:
                purpose = purpose_match.group(1).strip()
                company_data['purpose'] = purpose[:300]
                break
        
        return company_data
    
    def _classify_announcement_type(self, text: str) -> str:
        """Classify the announcement type"""
        text_lower = text.lower()
        
        # Registration patterns
        registration_patterns = [
            r'neueintragung|neue eintragung',
            r'gründung|constitution|création',
            r'eintragung.*handelsregister',
            r'incorporation|registration',
        ]
        
        # Modification patterns
        modification_patterns = [
            r'änderung|modification|mutation',
            r'adressänderung|adresse.*änderung',
            r'namensänderung|name.*änderung',
            r'zweckänderung|zweck.*änderung',
        ]
        
        # Dissolution patterns
        dissolution_patterns = [
            r'löschung|dissolution|liquidation',
            r'aufhebung|aufgelöst',
            r'closure|closed'
        ]
        
        for pattern in registration_patterns:
            if re.search(pattern, text_lower):
                return 'registration'
        
        for pattern in modification_patterns:
            if re.search(pattern, text_lower):
                return 'modification'
        
        for pattern in dissolution_patterns:
            if re.search(pattern, text_lower):
                return 'dissolution'
        
        return 'other'
    
    async def _go_to_next_page(self, page: Page) -> bool:
        """Navigate to next page if available"""
        try:
            # Common pagination selectors
            next_selectors = [
                'a[aria-label*="next" i]',
                'button[aria-label*="next" i]',
                '.next-page',
                '.pagination-next',
                'a:contains("Next")',
                'a:contains("Suivant")',
                'a:contains("Weiter")',
                '.fa-chevron-right',
                '.fa-arrow-right'
            ]
            
            for selector in next_selectors:
                try:
                    element = await page.query_selector(selector)
                    if element and await element.is_visible() and await element.is_enabled():
                        await element.click()
                        return True
                except:
                    continue
            
            # Try to find "Load More" button
            load_more_selectors = [
                'button:contains("Load more")',
                'button:contains("Mehr laden")',
                'button:contains("Charger plus")',
                '.load-more',
                '.btn-load-more'
            ]
            
            for selector in load_more_selectors:
                try:
                    element = await page.query_selector(selector)
                    if element and await element.is_visible() and await element.is_enabled():
                        await element.click()
                        return True
                except:
                    continue
            
            # Try infinite scroll
            await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
            await page.wait_for_timeout(2000)
            
            return False
            
        except Exception as e:
            logger.warning(f"Error navigating to next page: {e}")
            return False
    
    async def _try_load_more_content(self, page: Page) -> bool:
        """Try different methods to load more content"""
        try:
            # Method 1: Look for "Load More" or "Show More" buttons
            load_more_selectors = [
                'button:has-text("Load more")',
                'button:has-text("Show more")', 
                'button:has-text("Mehr laden")',
                'button:has-text("Afficher plus")',
                '.load-more-btn',
                '.show-more-btn',
                '[ng-click*="loadMore"]',
                '[ng-click*="showMore"]'
            ]
            
            for selector in load_more_selectors:
                try:
                    element = await page.query_selector(selector)
                    if element and await element.is_visible() and await element.is_enabled():
                        await element.click()
                        await page.wait_for_timeout(3000)
                        logger.info("Clicked load more button")
                        return True
                except:
                    continue
            
            # Method 2: Try infinite scroll
            previous_height = await page.evaluate('document.body.scrollHeight')
            await page.evaluate('window.scrollTo(0, document.body.scrollHeight)')
            await page.wait_for_timeout(3000)
            new_height = await page.evaluate('document.body.scrollHeight')
            
            if new_height > previous_height:
                logger.info("New content loaded via scroll")
                return True
            
            # Method 3: Try clicking next page numbers
            page_numbers = await page.query_selector_all('.pagination a, .page-number')
            for page_num in page_numbers:
                try:
                    text = await page_num.inner_text()
                    if text.isdigit() and int(text) > 1:
                        if await page_num.is_visible() and await page_num.is_enabled():
                            await page_num.click()
                            await page.wait_for_timeout(3000)
                            logger.info(f"Clicked page number: {text}")
                            return True
                except:
                    continue
            
            return False
            
        except Exception as e:
            logger.warning(f"Error trying to load more content: {e}")
            return False
    
    def _extract_text_based_publications(self, content: str) -> List[Dict]:
        """Fallback: extract from text patterns"""
        publications = []
        
        try:
            # Split content into potential publication blocks
            blocks = re.split(r'\n\s*\n|\r\n\s*\r\n', content)
            
            for block in blocks:
                if len(block.strip()) > 50:
                    pub_data = self._parse_publication_element(
                        type('Element', (), {'get_text': lambda self, strip=False: block})()
                    )
                    if pub_data:
                        publications.append(pub_data)
            
            logger.info(f"Text pattern extraction found {len(publications)} publications")
            
        except Exception as e:
            logger.warning(f"Error in text pattern extraction: {e}")
        
        return publications
    
    def _remove_duplicates(self, publications: List[Dict]) -> List[Dict]:
        """Remove duplicate publications based on UID and company name"""
        seen = set()
        unique_pubs = []
        
        for pub in publications:
            # Create identifier based on UID or company name
            identifier = pub.get('uid') or pub.get('company_name', '').lower().strip()
            
            if identifier and identifier not in seen:
                seen.add(identifier)
                unique_pubs.append(pub)
        
        return unique_pubs
    
    async def _log_total_available(self, page: Page):
        """Check what the website says about total available publications"""
        try:
            # Wait for page to load
            await page.wait_for_timeout(2000)
            
            # Look for total count indicators on the page
            total_indicators = [
                'text=publications found',
                'text=Ergebnisse gefunden', 
                'text=résultats trouvés',
                '.total-count',
                '.result-count',
                '[data-testid*=\"count\"]',
                '.publication-total'
            ]
            
            for indicator in total_indicators:
                try:
                    element = await page.query_selector(indicator)
                    if element:
                        text = await element.inner_text()
                        logger.info(f"Found total indicator: {text}")
                        return
                except:
                    continue
                    
            # Check page content for numeric patterns
            content = await page.content()
            import re
            
            # Look for patterns like "1,234 publications" or "Total: 1234"
            patterns = [
                r'(\d{1,3}(?:,\d{3})*)\s*(?:publications|résultats|Ergebnisse)',
                r'Total\s*:\s*(\d{1,3}(?:,\d{3})*)',
                r'(\d{1,3}(?:,\d{3})*)\s*(?:found|trouvés|gefunden)'
            ]
            
            for pattern in patterns:
                matches = re.findall(pattern, content, re.IGNORECASE)
                if matches:
                    logger.info(f"Found potential total count: {matches}")
                    
        except Exception as e:
            logger.debug(f"Could not find total count: {e}")

# Test function
async def test_scraper():
    scraper = FOSCScraper()
    scraper.headless = False  # Show browser for debugging
    
    publications = await scraper.scrape_daily_publications()
    
    print(f"Found {len(publications)} publications")
    for pub in publications[:5]:  # Show first 5
        print(f"Company: {pub['company_name']}")
        print(f"Type: {pub['announcement_type']}")
        print(f"UID: {pub['uid']}")
        print(f"City: {pub['city']}")
        print("---")

if __name__ == "__main__":
    asyncio.run(test_scraper())