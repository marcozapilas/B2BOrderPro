"""
Complete and reliable image scraper for Karaca UK products
Uses og:image meta tags from product page links
"""

import requests
from bs4 import BeautifulSoup
import time
import logging
from app import db
from models import Product

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class KaracaImageScraper:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        self.scraped_count = 0
        self.failed_count = 0
        self.failed_products = []

    def extract_og_image(self, product_url):
        """
        Extract og:image URL from a Karaca UK product page
        """
        try:
            if not product_url or not product_url.startswith('http'):
                logger.warning(f"Invalid URL: {product_url}")
                return None
            
            logger.info(f"Fetching: {product_url}")
            response = self.session.get(product_url, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Look for og:image meta tag
            og_image_tag = soup.find('meta', property='og:image')
            if og_image_tag and og_image_tag.get('content'):
                image_url = og_image_tag['content']
                
                # Clean up the URL
                if image_url.startswith('//'):
                    image_url = 'https:' + image_url
                elif image_url.startswith('/'):
                    image_url = 'https://www.karaca.co.uk' + image_url
                
                # Remove Shopify image parameters for cleaner URLs
                if '?' in image_url:
                    image_url = image_url.split('?')[0]
                
                logger.info(f"Found og:image: {image_url}")
                return image_url
            
            logger.warning(f"No og:image found for: {product_url}")
            return None
            
        except requests.exceptions.RequestException as e:
            logger.error(f"Request failed for {product_url}: {str(e)}")
            return None
        except Exception as e:
            logger.error(f"Error processing {product_url}: {str(e)}")
            return None

    def is_valid_image_url(self, url):
        """
        Check if URL is a valid image URL
        """
        if not url:
            return False
        
        # Check for common image extensions
        image_extensions = ['.jpg', '.jpeg', '.png', '.webp', '.gif']
        url_lower = url.lower()
        
        return any(ext in url_lower for ext in image_extensions)

    def scrape_all_missing_images(self):
        """
        Scrape images for all products that don't have valid image URLs
        """
        logger.info("Starting image scraping for all products...")
        
        # Get products without images or with empty image URLs
        products_to_scrape = Product.query.filter(
            db.or_(
                Product.image_url.is_(None),
                Product.image_url == '',
                Product.image_url == '/static/no-image.png'
            )
        ).filter(
            Product.product_link.isnot(None),
            Product.product_link != ''
        ).all()
        
        total_products = len(products_to_scrape)
        logger.info(f"Found {total_products} products needing images")
        
        if total_products == 0:
            return {"message": "No products need image scraping", "scraped": 0, "failed": 0}
        
        self.scraped_count = 0
        self.failed_count = 0
        self.failed_products = []
        
        for i, product in enumerate(products_to_scrape, 1):
            logger.info(f"Processing product {i}/{total_products}: {product.product_name}")
            
            try:
                image_url = self.extract_og_image(product.product_link)
                
                if image_url and self.is_valid_image_url(image_url):
                    # Update product with new image URL
                    product.image_url = image_url
                    db.session.commit()
                    self.scraped_count += 1
                    logger.info(f"✓ Updated image for: {product.product_name}")
                else:
                    self.failed_count += 1
                    self.failed_products.append({
                        'name': product.product_name,
                        'link': product.product_link,
                        'reason': 'No valid og:image found'
                    })
                    logger.warning(f"✗ Failed to get image for: {product.product_name}")
                
                # Be respectful - small delay between requests
                time.sleep(0.5)
                
            except Exception as e:
                self.failed_count += 1
                self.failed_products.append({
                    'name': product.product_name,
                    'link': product.product_link,
                    'reason': str(e)
                })
                logger.error(f"✗ Error processing {product.product_name}: {str(e)}")
        
        # Log summary
        logger.info(f"Scraping complete! Scraped: {self.scraped_count}, Failed: {self.failed_count}")
        
        if self.failed_products:
            logger.info("Failed products:")
            for failed in self.failed_products[:10]:  # Show first 10 failures
                logger.info(f"  - {failed['name']}: {failed['reason']}")
        
        return {
            "message": f"Scraping complete! Successfully scraped {self.scraped_count} images, {self.failed_count} failed.",
            "scraped": self.scraped_count,
            "failed": self.failed_count,
            "total": total_products,
            "failed_products": self.failed_products
        }

    def get_scraping_status(self):
        """
        Get current status of image scraping
        """
        total_products = Product.query.count()
        products_with_images = Product.query.filter(
            Product.image_url.isnot(None),
            Product.image_url != '',
            Product.image_url != '/static/no-image.png'
        ).count()
        
        products_without_images = total_products - products_with_images
        
        return {
            "total_products": total_products,
            "with_images": products_with_images,
            "without_images": products_without_images,
            "completion_percentage": round((products_with_images / total_products) * 100, 1) if total_products > 0 else 0
        }

def scrape_images_for_all_products():
    """
    Convenience function to scrape images for all products
    """
    scraper = KaracaImageScraper()
    return scraper.scrape_all_missing_images()

def get_image_scraping_status():
    """
    Convenience function to get scraping status
    """
    scraper = KaracaImageScraper()
    return scraper.get_scraping_status()