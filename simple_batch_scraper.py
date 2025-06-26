"""
Simple and reliable batch image scraper for Karaca UK products
"""
import requests
import time
import logging
from bs4 import BeautifulSoup

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def scrape_small_batch():
    """
    Scrape images for a small batch of 5 products to prevent timeouts
    """
    from models import Product
    from app import db
    
    try:
        # Known failing products to skip
        failed_patterns = [
            'KARACA UK FLAG MUG',
            'KARACA DEXIE PINK DOUBLE COMFORTER SET 200X200+50X70',
            'KARACA CIRCUS CASTOR ÇAY TABAĞI',
            'KARACA CIRCUS RIGEL ÇAY TABAĞI', 
            'KARACA CIRCUS ALTAIR ÇAY TABAĞI',
            'KARACA CIRCUS VEGA ÇAY TABAĞI'
        ]
        
        # Query 5 products that need images, excluding known failures
        products_to_scrape = Product.query.filter(
            db.or_(
                Product.image_url.is_(None),
                Product.image_url == '',
                Product.image_url == 'product image not available'
            ),
            ~Product.product_name.in_(failed_patterns)
        ).limit(5).all()
        
        if not products_to_scrape:
            return {
                "success": True,
                "message": "All products already have images",
                "total": 0,
                "scraped": 0,
                "failed": 0
            }
        
        scraped = 0
        failed = 0
        
        for i, product in enumerate(products_to_scrape, 1):
            logger.info(f"Processing {i}/5: {product.product_name}")
            
            try:
                if not product.product_link:
                    failed += 1
                    continue
                
                # Simple request with timeout
                response = requests.get(product.product_link, timeout=8, headers={
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
                })
                
                if response.status_code == 200:
                    soup = BeautifulSoup(response.content, 'html.parser')
                    og_image = soup.find('meta', property='og:image')
                    
                    if og_image and og_image.get('content'):
                        image_url = og_image['content']
                        
                        # Clean URL
                        if image_url.startswith('//'):
                            image_url = 'https:' + image_url
                        elif not image_url.startswith('http'):
                            image_url = 'https://www.karaca.co.uk' + image_url
                        
                        product.image_url = image_url
                        scraped += 1
                        logger.info(f"✓ Updated: {product.product_name}")
                    else:
                        failed += 1
                        logger.warning(f"✗ No image found: {product.product_name}")
                else:
                    failed += 1
                    logger.warning(f"✗ Failed to fetch: {product.product_name}")
                    
            except Exception as e:
                failed += 1
                logger.error(f"✗ Error with {product.product_name}: {e}")
                
            # Short delay between requests
            time.sleep(0.5)
        
        # Commit changes
        db.session.commit()
        
        return {
            "success": True,
            "message": f"Batch complete: {scraped} images scraped, {failed} failed",
            "total": len(products_to_scrape),
            "scraped": scraped,
            "failed": failed
        }
        
    except Exception as e:
        logger.error(f"Batch error: {e}")
        return {
            "success": False,
            "error": str(e),
            "total": 0,
            "scraped": 0,
            "failed": 0
        }

def get_image_stats():
    """
    Get current image statistics
    """
    from models import Product
    
    try:
        total = Product.query.count()
        with_images = Product.query.filter(
            Product.image_url.isnot(None),
            Product.image_url != '',
            Product.image_url != 'product image not available'
        ).count()
        
        without_images = total - with_images
        percentage = round((with_images / total * 100), 1) if total > 0 else 0
        
        return {
            'total_products': total,
            'with_images': with_images,
            'without_images': without_images,
            'completion_percentage': percentage
        }
        
    except Exception as e:
        return {
            'total_products': 0,
            'with_images': 0,
            'without_images': 0,
            'completion_percentage': 0,
            'error': str(e)
        }