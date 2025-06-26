"""
Optimized image scraper for Karaca UK products with batch processing
"""
import requests
import time
import logging
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class OptimizedImageScraper:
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
        if not product_url or not isinstance(product_url, str):
            return None
            
        try:
            response = self.session.get(product_url, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Look for og:image meta tag
            og_image = soup.find('meta', property='og:image')
            if og_image and og_image.get('content'):
                image_url = og_image['content']
                
                # Clean and normalize the URL
                if image_url.startswith('//'):
                    image_url = 'https:' + image_url
                elif image_url.startswith('/'):
                    image_url = urljoin('https://www.karaca.co.uk', image_url)
                elif not image_url.startswith('http'):
                    image_url = urljoin(product_url, image_url)
                
                return image_url
            
            return None
            
        except Exception as e:
            logger.error(f"Error extracting og:image from {product_url}: {e}")
            return None

    def is_valid_image_url(self, url):
        """
        Check if URL is a valid image URL
        """
        if not url:
            return False
            
        # Check if it looks like an image URL
        image_extensions = ['.jpg', '.jpeg', '.png', '.webp', '.gif']
        parsed_url = urlparse(url.lower())
        path = parsed_url.path
        
        # Check if URL has image extension or is from a CDN
        if any(path.endswith(ext) for ext in image_extensions):
            return True
        
        # Check for CDN patterns
        if 'cdn.shop' in url or 'shopify' in url:
            return True
            
        return False

    def scrape_batch(self, batch_size=15):
        """
        Scrape images for a batch of products that don't have valid image URLs
        """
        from models import Product
        from app import db
        
        try:
            # Query products that need images - limit to batch size
            products_to_scrape = Product.query.filter(
                db.or_(
                    Product.image_url.is_(None),
                    Product.image_url == '',
                    Product.image_url == 'product image not available'
                )
            ).limit(batch_size).all()
            
            total_products = len(products_to_scrape)
            logger.info(f"Processing batch of {total_products} products")
            
            if total_products == 0:
                return {
                    "success": True,
                    "message": "All products already have images",
                    "total": 0,
                    "scraped": 0,
                    "failed": 0
                }
            
            batch_scraped = 0
            batch_failed = 0
            
            for i, product in enumerate(products_to_scrape, 1):
                logger.info(f"Processing {i}/{total_products}: {product.product_name}")
                
                try:
                    if not product.product_link:
                        logger.warning(f"No product link for: {product.product_name}")
                        batch_failed += 1
                        continue
                        
                    image_url = self.extract_og_image(product.product_link)
                    
                    if image_url and self.is_valid_image_url(image_url):
                        # Update product with new image URL
                        product.image_url = image_url
                        batch_scraped += 1
                        logger.info(f"✓ Updated image for: {product.product_name}")
                    else:
                        batch_failed += 1
                        logger.warning(f"✗ No valid image found for: {product.product_name}")
                        
                except Exception as e:
                    batch_failed += 1
                    logger.error(f"✗ Error processing {product.product_name}: {e}")
                    
                # Commit every 3 products to prevent long transactions
                if i % 3 == 0:
                    try:
                        db.session.commit()
                        logger.debug(f"Committed batch progress: {i} products")
                    except Exception as e:
                        logger.error(f"Batch commit error: {e}")
                        db.session.rollback()
                    
                # Add delay between requests
                time.sleep(0.7)
            
            # Final commit for this batch
            try:
                db.session.commit()
                logger.info(f"Batch completed: {batch_scraped} scraped, {batch_failed} failed")
            except Exception as e:
                logger.error(f"Final commit error: {e}")
                db.session.rollback()
            
            return {
                "success": True,
                "message": f"Batch completed: {batch_scraped} images scraped, {batch_failed} failed",
                "total": total_products,
                "scraped": batch_scraped,
                "failed": batch_failed
            }
            
        except Exception as e:
            logger.error(f"Batch processing error: {e}")
            return {
                "success": False,
                "error": str(e),
                "total": 0,
                "scraped": 0,
                "failed": 0
            }

def scrape_images_batch():
    """
    Convenience function to scrape a batch of images
    """
    scraper = OptimizedImageScraper()
    return scraper.scrape_batch()

def get_image_status():
    """
    Get current status of product images
    """
    from models import Product
    from app import db
    
    try:
        total_products = Product.query.count()
        products_with_images = Product.query.filter(
            Product.image_url.isnot(None),
            Product.image_url != '',
            Product.image_url != 'product image not available'
        ).count()
        products_without_images = total_products - products_with_images
        
        completion_percentage = round((products_with_images / total_products * 100), 1) if total_products > 0 else 0
        
        return {
            'total_products': total_products,
            'with_images': products_with_images,
            'without_images': products_without_images,
            'completion_percentage': completion_percentage
        }
        
    except Exception as e:
        logger.error(f"Error getting image status: {e}")
        return {
            'total_products': 0,
            'with_images': 0,
            'without_images': 0,
            'completion_percentage': 0,
            'error': str(e)
        }