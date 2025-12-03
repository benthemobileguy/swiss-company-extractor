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
        self.base_url = os.getenv('FOSC_BASE_URL', 'https://fosc.ch/#!/search/publications?filterId=c87156ca-b20d-11e8-bde8-0050569de354')
        self.headless = True
        
    async def scrape_daily_publications(self, target_date: date = None) -> List[Dict]:
        if target_date is None:
            target_date = date.today()
            
        logger.info(f"Starting FOSC scraping for date: {target_date}")
        
        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=self.headless,
                args=['--no-sandbox', '--disable-web-security']
            )
            page = await browser.new_page()
            
            # Set user agent to avoid bot detection
            await page.set_extra_http_headers({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
            })
            
            try:
                logger.info(f"Navigating to: {self.base_url}")
                await page.goto(self.base_url, wait_until='networkidle')
                
                # Wait for Angular/React app to load
                await page.wait_for_timeout(5000)
                
                # Take screenshot for debugging
                if not self.headless:
                    await page.screenshot(path='fosc_page.png')
                
                # Try to find and interact with date filters
                await self._handle_date_filtering(page, target_date)
                
                # Extract publications with multiple strategies
                publications = await self._extract_publications_enhanced(page)
                
                logger.info(f"Successfully extracted {len(publications)} publications")
                return publications
                
            except Exception as e:
                logger.error(f"Error scraping FOSC: {e}")
                return []
            finally:
                await browser.close()
    
    async def _handle_date_filtering(self, page: Page, target_date: date):
        """Enhanced date filtering with multiple strategies"""
        try:
            date_str = target_date.strftime('%d.%m.%Y')
            logger.info(f"Attempting to set date filter to: {date_str}")
            
            # Strategy 1: Look for date input fields
            date_inputs = await page.query_selector_all('input[type="date"], input[placeholder*="date"], input[placeholder*="Date"]')
            for input_elem in date_inputs:
                try:
                    await input_elem.fill(target_date.isoformat())
                    logger.info("Date filter set using date input")
                    break
                except:
                    continue
            
            # Strategy 2: Look for date picker buttons/dropdowns
            date_selectors = [
                'button[aria-label*="date"]',
                '.datepicker',
                '.date-picker', 
                '[class*="date"]',
                '.calendar'
            ]
            
            for selector in date_selectors:
                try:
                    element = await page.query_selector(selector)
                    if element:
                        await element.click()
                        await page.wait_for_timeout(1000)
                        break
                except:
                    continue
                    
            # Wait for any dynamic content to load
            await page.wait_for_timeout(3000)
            
        except Exception as e:
            logger.warning(f"Could not set date filter: {e}")
    
    async def _extract_publications_enhanced(self, page: Page) -> List[Dict]:
        """Enhanced publication extraction with multiple strategies"""
        publications = []
        
        try:
            # Strategy 1: Look for common table/list structures
            possible_selectors = [
                'table tbody tr',
                '.publication-item',
                '.result-item', 
                '.publication',
                '[class*="publication"]',
                '[class*="result"]',
                '.list-item',
                'li',
                'article'
            ]
            
            content = await page.content()
            soup = BeautifulSoup(content, 'html.parser')
            
            logger.info("Analyzing page content for publication patterns...")
            
            # Try different selectors
            for selector_css in possible_selectors:
                try:
                    if '.' in selector_css or '#' in selector_css:
                        elements = soup.select(selector_css)
                    else:
                        elements = soup.find_all(selector_css.split()[0])
                    
                    if elements and len(elements) > 5:  # Likely found publication list
                        logger.info(f"Found {len(elements)} elements with selector: {selector_css}")
                        
                        for element in elements[:20]:  # Process first 20 to test
                            pub_data = self._extract_publication_data_enhanced(element)
                            if pub_data:
                                publications.append(pub_data)
                        
                        if publications:
                            logger.info(f"Successfully extracted {len(publications)} publications")
                            break
                            
                except Exception as e:
                    continue
            
            # Strategy 2: If no structured data, look for text patterns
            if not publications:
                publications = self._extract_from_text_patterns(content)
            
            return publications
            
        except Exception as e:
            logger.error(f"Error in enhanced extraction: {e}")
            return []
    
    def _extract_publication_data(self, element) -> Optional[Dict]:
        try:
            text_content = element.get_text(strip=True)
            
            if len(text_content) < 50:  # Skip very short entries
                return None
            
            # Extract company data using regex patterns
            company_data = self._parse_company_info(text_content)
            
            if not company_data.get('name'):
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
                'publication_date': date.today()  # Will be updated with actual date
            }
            
        except Exception as e:
            print(f"Error parsing publication data: {e}")
            return None
    
    def _parse_company_info(self, text: str) -> Dict:
        """Extract company information using regex patterns"""
        
        company_data = {}
        
        # Extract UID (Swiss company identifier)
        uid_pattern = r'CHE[- ]?(\d{3}[. ]?\d{3}[. ]?\d{3})'
        uid_match = re.search(uid_pattern, text, re.IGNORECASE)
        if uid_match:
            company_data['uid'] = uid_match.group(0).replace(' ', '').replace('.', '')
        
        # Extract company name (usually appears early in the text)
        # This is a simplified pattern - may need refinement based on actual data
        name_patterns = [
            r'^([^,]+(?:AG|GmbH|SA|Sàrl|Ltd|Inc))',
            r'^([A-Z][^,\n]+)',
        ]
        
        for pattern in name_patterns:
            name_match = re.search(pattern, text.strip(), re.MULTILINE)
            if name_match:
                company_data['name'] = name_match.group(1).strip()
                break
        
        # Extract legal form
        legal_forms = ['AG', 'GmbH', 'SA', 'Sàrl', 'Einzelfirma', 'Kollektivgesellschaft', 'Kommanditgesellschaft']
        for form in legal_forms:
            if form in text:
                company_data['legal_form'] = form
                break
        
        # Extract address components
        address_pattern = r'(\d{4})\s+([A-Za-z\s-]+)(?:,\s*([A-Z]{2}))?'
        address_match = re.search(address_pattern, text)
        if address_match:
            company_data['zip_code'] = address_match.group(1)
            company_data['city'] = address_match.group(2).strip()
            if address_match.group(3):
                company_data['canton'] = address_match.group(3)
        
        # Extract purpose (Zweck/but)
        purpose_patterns = [
            r'Zweck:\s*([^.]+)',
            r'But:\s*([^.]+)',
            r'Purpose:\s*([^.]+)',
        ]
        
        for pattern in purpose_patterns:
            purpose_match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
            if purpose_match:
                company_data['purpose'] = purpose_match.group(1).strip()
                break
        
        return company_data
    
    def _classify_announcement_type(self, text: str) -> str:
        """Classify the type of announcement based on text content"""
        
        text_lower = text.lower()
        
        # Registration keywords
        registration_keywords = [
            'gründung', 'constitution', 'création', 'new', 'neugründung',
            'incorporation', 'registration', 'eintragung'
        ]
        
        # Modification keywords  
        modification_keywords = [
            'änderung', 'modification', 'change', 'mutation', 'veränderung',
            'adressänderung', 'namensänderung', 'zweckänderung'
        ]
        
        # Dissolution keywords
        dissolution_keywords = [
            'löschung', 'dissolution', 'liquidation', 'aufhebung', 'closure'
        ]
        
        for keyword in registration_keywords:
            if keyword in text_lower:
                return 'registration'
                
        for keyword in modification_keywords:
            if keyword in text_lower:
                return 'modification'
                
        for keyword in dissolution_keywords:
            if keyword in text_lower:
                return 'dissolution'
        
        return 'other'
    
    def _extract_publication_data_enhanced(self, element) -> Optional[Dict]:
        """Enhanced data extraction with better pattern matching"""
        try:
            text_content = element.get_text(strip=True)
            
            if len(text_content) < 20:  # Skip very short entries
                return None
            
            # Look for Swiss company indicators
            swiss_indicators = ['CHE-', 'AG', 'GmbH', 'SA', 'Sàrl', 'Einzelfirma']
            if not any(indicator in text_content for indicator in swiss_indicators):
                return None
            
            # Extract company data using enhanced regex patterns
            company_data = self._parse_company_info_enhanced(text_content)
            
            if not company_data.get('name'):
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
                'announcement_type': self._classify_announcement_type_enhanced(text_content),
                'raw_content': text_content,
                'publication_date': date.today()
            }
            
        except Exception as e:
            logger.warning(f"Error parsing enhanced publication data: {e}")
            return None
    
    def _parse_company_info_enhanced(self, text: str) -> Dict:
        """Enhanced company information extraction"""
        company_data = {}
        
        # Enhanced UID extraction
        uid_patterns = [
            r'CHE[- ]?(\d{3}[. ]?\d{3}[. ]?\d{3})',
            r'UID[:\s]*CHE[- ]?(\d{3}[. ]?\d{3}[. ]?\d{3})',
            r'(\d{3}[. ]\d{3}[. ]\d{3})'
        ]
        
        for pattern in uid_patterns:
            uid_match = re.search(pattern, text, re.IGNORECASE)
            if uid_match:
                uid = uid_match.group(0).replace(' ', '').replace('.', '')
                if not uid.startswith('CHE'):
                    uid = 'CHE-' + uid
                company_data['uid'] = uid
                break
        
        # Enhanced name extraction
        name_patterns = [
            r'^([^,\n]+(?:AG|GmbH|SA|Sàrl|Ltd|Inc|Einzelfirma))',
            r'Firma:\s*([^,\n]+)',
            r'Raison sociale:\s*([^,\n]+)',
            r'^([A-Z][^,\n]{10,80})',  # Capitalized names
        ]
        
        for pattern in name_patterns:
            name_match = re.search(pattern, text.strip(), re.MULTILINE | re.IGNORECASE)
            if name_match:
                name = name_match.group(1).strip()
                # Clean up the name
                name = re.sub(r'\s+', ' ', name)
                if len(name) > 5 and len(name) < 100:
                    company_data['name'] = name
                    break
        
        # Enhanced legal form extraction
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
        
        # Enhanced address extraction
        address_patterns = [
            r'(\d{4})\s+([A-Za-zÀ-ÿ\s\-\']{2,30})(?:\s*,\s*([A-Z]{2}))?',
            r'Adresse:\s*([^,\n]+),?\s*(\d{4})\s+([A-Za-zÀ-ÿ\s\-\']{2,30})',
            r'(\d{4})\s+([A-Za-zÀ-ÿ\s\-\']{2,30})'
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
        
        # Enhanced purpose extraction
        purpose_patterns = [
            r'Zweck:\s*([^.]{10,200})',
            r'But:\s*([^.]{10,200})',
            r'Purpose:\s*([^.]{10,200})',
            r'Gegenstand:\s*([^.]{10,200})'
        ]
        
        for pattern in purpose_patterns:
            purpose_match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
            if purpose_match:
                purpose = purpose_match.group(1).strip()
                company_data['purpose'] = purpose[:300]  # Limit length
                break
        
        return company_data
    
    def _classify_announcement_type_enhanced(self, text: str) -> str:
        """Enhanced classification with more patterns"""
        text_lower = text.lower()
        
        # Registration keywords (weighted)
        registration_patterns = [
            (r'neueintragung|neue eintragung', 10),
            (r'gründung|constitution|création', 8),
            (r'eintragung.*handelsregister', 7),
            (r'incorporation|registration', 6),
            (r'new.*company', 5)
        ]
        
        # Modification keywords (weighted)
        modification_patterns = [
            (r'änderung|modification|mutation', 8),
            (r'adressänderung|adresse.*änderung', 7),
            (r'namensänderung|name.*änderung', 7),
            (r'zweckänderung|zweck.*änderung', 6),
            (r'change.*address|address.*change', 5)
        ]
        
        # Dissolution keywords
        dissolution_patterns = [
            (r'löschung|dissolution|liquidation', 10),
            (r'aufhebung|aufgelöst', 8),
            (r'closure|closed', 6)
        ]
        
        max_score = 0
        result_type = 'other'
        
        # Check registration patterns
        for pattern, weight in registration_patterns:
            if re.search(pattern, text_lower):
                if weight > max_score:
                    max_score = weight
                    result_type = 'registration'
        
        # Check modification patterns
        for pattern, weight in modification_patterns:
            if re.search(pattern, text_lower):
                if weight > max_score:
                    max_score = weight
                    result_type = 'modification'
        
        # Check dissolution patterns
        for pattern, weight in dissolution_patterns:
            if re.search(pattern, text_lower):
                if weight > max_score:
                    max_score = weight
                    result_type = 'dissolution'
        
        return result_type
    
    def _extract_from_text_patterns(self, content: str) -> List[Dict]:
        """Fallback extraction from raw text patterns"""
        publications = []
        
        try:
            # Split content into potential publication blocks
            blocks = re.split(r'\n\s*\n|\r\n\s*\r\n', content)
            
            for block in blocks:
                if len(block.strip()) > 50:  # Minimum length check
                    pub_data = self._extract_publication_data_enhanced(type('Element', (), {'get_text': lambda self, strip=False: block})())
                    if pub_data:
                        publications.append(pub_data)
            
            logger.info(f"Text pattern extraction found {len(publications)} publications")
            
        except Exception as e:
            logger.warning(f"Error in text pattern extraction: {e}")
        
        return publications

# Enhanced test function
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