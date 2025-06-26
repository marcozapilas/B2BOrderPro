"""
Product Description Scraper for Karaca UK
Scrapes detailed product descriptions from Karaca UK product pages
"""

import requests
import logging
from bs4 import BeautifulSoup
import time
import re
from urllib.parse import urljoin
from models import Product, db
from sqlalchemy import text

# Configure logging
logging.basicConfig(level=logging.INFO)

class ProductDescriptionScraper:
    def __init__(self):
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        }
        self.session = requests.Session()
        self.session.headers.update(self.headers)
        
    def extract_product_description(self, product_url):
        """
        Extract product description from Karaca UK product page
        Priority order: ProductTabs, product-description, meta description
        """
        try:
            if not product_url or not product_url.startswith('http'):
                return None
                
            logging.info(f"Scraping description from: {product_url}")
            
            response = self.session.get(product_url, timeout=30)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Priority 1: Look for ProductTabs div
            product_tabs = soup.find('div', {'id': 'ProductTabs'})
            if product_tabs:
                description = self.clean_description_text(product_tabs.get_text())
                if description and len(description.strip()) > 50:
                    logging.info("✓ Found description in ProductTabs")
                    return description
            
            # Priority 2: Look for product-description class
            product_desc = soup.find('div', class_='product-description')
            if product_desc:
                description = self.clean_description_text(product_desc.get_text())
                if description and len(description.strip()) > 50:
                    logging.info("✓ Found description in product-description")
                    return description
            
            # Priority 3: Look for other description containers
            description_selectors = [
                '.product-details',
                '.product-info',
                '.description',
                '.product-content',
                '[data-tab="description"]',
                '.tab-content'
            ]
            
            for selector in description_selectors:
                desc_element = soup.select_one(selector)
                if desc_element:
                    description = self.clean_description_text(desc_element.get_text())
                    if description and len(description.strip()) > 50:
                        logging.info(f"✓ Found description in {selector}")
                        return description
            
            # Priority 4: Meta description as fallback
            meta_desc = soup.find('meta', attrs={'name': 'description'})
            if meta_desc and meta_desc.get('content'):
                description = self.clean_description_text(meta_desc.get('content'))
                if description and len(description.strip()) > 20:
                    logging.info("✓ Found description in meta tag")
                    return description
            
            # Priority 5: Extract from structured data
            scripts = soup.find_all('script', type='application/ld+json')
            for script in scripts:
                try:
                    import json
                    data = json.loads(script.string)
                    if isinstance(data, dict) and 'description' in data:
                        description = self.clean_description_text(data['description'])
                        if description and len(description.strip()) > 20:
                            logging.info("✓ Found description in JSON-LD")
                            return description
                except:
                    continue
            
            logging.warning(f"No description found for: {product_url}")
            return None
            
        except requests.exceptions.RequestException as e:
            logging.error(f"Request error for {product_url}: {e}")
            return None
        except Exception as e:
            logging.error(f"Error scraping description from {product_url}: {e}")
            return None
    
    def clean_description_text(self, text):
        """
        Clean and format scraped description text
        """
        if not text:
            return None
            
        # Remove extra whitespace and normalize
        text = re.sub(r'\s+', ' ', text.strip())
        
        # Remove common unwanted phrases
        unwanted_phrases = [
            'Skip to main content',
            'Skip to navigation',
            'Cookie notice',
            'Accept cookies',
            'JavaScript seems to be disabled',
            'Add to basket',
            'Add to cart',
            'Out of stock',
            'In stock'
        ]
        
        for phrase in unwanted_phrases:
            text = text.replace(phrase, '')
        
        # Clean up extra spaces again
        text = re.sub(r'\s+', ' ', text.strip())
        
        # Only return if substantial content
        if len(text.strip()) < 20:
            return None
            
        return text[:2000]  # Limit length to prevent huge descriptions
    
    def scrape_all_missing_descriptions(self, batch_size=10):
        """
        Scrape descriptions for all products that don't have description_raw
        """
        try:
            # Get products without descriptions
            products_without_desc = Product.query.filter(
                Product.product_link.isnot(None),
                Product.product_link != '',
                (Product.description_raw.is_(None) | (Product.description_raw == ''))
            ).limit(batch_size).all()
            
            if not products_without_desc:
                return {
                    'success': True,
                    'message': 'All products already have descriptions',
                    'scraped': 0,
                    'total': 0
                }
            
            scraped_count = 0
            for product in products_without_desc:
                try:
                    description = self.extract_product_description(product.product_link)
                    
                    if description:
                        product.description_raw = description
                        product.updated_at = db.func.now()
                        scraped_count += 1
                        logging.info(f"✓ Scraped description for: {product.product_name}")
                    else:
                        # Mark as attempted to avoid re-processing
                        product.description_raw = "No description available"
                        logging.warning(f"✗ No description found for: {product.product_name}")
                    
                    db.session.commit()
                    
                    # Small delay to be respectful
                    time.sleep(0.5)
                    
                except Exception as e:
                    logging.error(f"Error processing {product.product_name}: {e}")
                    db.session.rollback()
                    continue
            
            # Get remaining count
            remaining_count = Product.query.filter(
                Product.product_link.isnot(None),
                Product.product_link != '',
                (Product.description_raw.is_(None) | (Product.description_raw == ''))
            ).count()
            
            return {
                'success': True,
                'message': f'Scraped {scraped_count} descriptions',
                'scraped': scraped_count,
                'remaining': remaining_count,
                'batch_size': batch_size
            }
            
        except Exception as e:
            logging.error(f"Error in scrape_all_missing_descriptions: {e}")
            db.session.rollback()
            return {
                'success': False,
                'error': str(e),
                'scraped': 0
            }
    
    def get_description_status(self):
        """
        Get current status of product descriptions
        """
        try:
            total_products = Product.query.count()
            
            # Products with valid descriptions (not empty or "No description available")
            with_descriptions = Product.query.filter(
                Product.description_raw.isnot(None),
                Product.description_raw != '',
                Product.description_raw != 'No description available'
            ).count()
            
            # Products with links that could have descriptions
            with_links = Product.query.filter(
                Product.product_link.isnot(None),
                Product.product_link != ''
            ).count()
            
            # Products without descriptions but with links
            without_descriptions = Product.query.filter(
                Product.product_link.isnot(None),
                Product.product_link != '',
                (Product.description_raw.is_(None) | 
                 (Product.description_raw == '') |
                 (Product.description_raw == 'No description available'))
            ).count()
            
            completion_percentage = 0
            if with_links > 0:
                completion_percentage = round((with_descriptions / with_links) * 100, 1)
            
            return {
                'total_products': total_products,
                'with_descriptions': with_descriptions,
                'with_links': with_links,
                'without_descriptions': without_descriptions,
                'completion_percentage': completion_percentage
            }
            
        except Exception as e:
            logging.error(f"Error getting description status: {e}")
            return {
                'error': str(e),
                'total_products': 0,
                'with_descriptions': 0,
                'without_descriptions': 0,
                'completion_percentage': 0
            }

def scrape_descriptions_batch():
    """
    Convenience function to scrape a batch of descriptions
    """
    scraper = ProductDescriptionScraper()
    return scraper.scrape_all_missing_descriptions()

def get_description_scraping_status():
    """
    Convenience function to get scraping status
    """
    scraper = ProductDescriptionScraper()
    return scraper.get_description_status()