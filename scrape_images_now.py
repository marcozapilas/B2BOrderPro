#!/usr/bin/env python3
"""
Direct image scraping script to get product images from Karaca UK
"""
import requests
from bs4 import BeautifulSoup
import time
import logging
from app import app, db
from models import Product

logging.basicConfig(level=logging.INFO)

def scrape_single_image(url):
    """Scrape image from a single product URL"""
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        }
        
        response = requests.get(url, headers=headers, timeout=10)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Try multiple selectors for Karaca UK images
        selectors = [
            'img.ProductItem-gallery-slides-item-image',
            'img[src*="product"]',
            '.product-single__photo img',
            '.product-image img',
            'img.main-image',
            'img[alt*="product"]',
            '.gallery-image img',
            'img[data-zoom]',
            '.product-gallery img',
            'img[src*="karaca"]',
            'img[src*="cdn.shopify"]'
        ]
        
        for selector in selectors:
            img = soup.select_one(selector)
            if img:
                src = img.get('src') or img.get('data-src')
                if src:
                    # Clean up URL
                    if src.startswith('//'):
                        src = 'https:' + src
                    elif src.startswith('/'):
                        src = 'https://www.karaca.co.uk' + src
                    elif not src.startswith('http'):
                        src = 'https://www.karaca.co.uk/' + src
                    
                    # Validate it's an image
                    if any(ext in src.lower() for ext in ['.jpg', '.jpeg', '.png', '.webp', '.gif']):
                        return src
        
        # Fallback: look for any image
        all_imgs = soup.find_all('img')
        for img in all_imgs:
            src = img.get('src')
            if src and any(ext in src.lower() for ext in ['.jpg', '.jpeg', '.png', '.webp']):
                if 'product' in src.lower() or 'karaca' in src.lower():
                    if src.startswith('//'):
                        src = 'https:' + src
                    elif src.startswith('/'):
                        src = 'https://www.karaca.co.uk' + src
                    return src
                    
    except Exception as e:
        logging.error(f"Error scraping {url}: {e}")
        
    return None

def scrape_all_images():
    """Scrape images for all products"""
    with app.app_context():
        # Get products without images
        products = Product.query.filter(
            (Product.image_url == None) | 
            (Product.image_url == '') | 
            (Product.image_url == 'product image not available')
        ).limit(100).all()  # Start with first 100
        
        logging.info(f"Found {len(products)} products to process")
        
        success_count = 0
        fail_count = 0
        
        for i, product in enumerate(products):
            if not product.product_link:
                product.image_url = 'product image not available'
                fail_count += 1
                continue
                
            logging.info(f"Processing {i+1}/{len(products)}: {product.product_name[:50]}...")
            
            image_url = scrape_single_image(product.product_link)
            
            if image_url:
                product.image_url = image_url
                success_count += 1
                logging.info(f"✓ Found image: {image_url}")
            else:
                product.image_url = 'product image not available'
                fail_count += 1
                logging.warning(f"✗ No image found")
            
            # Commit every 10 products
            if i % 10 == 0:
                db.session.commit()
                logging.info(f"Committed batch {i//10 + 1}")
            
            # Be respectful with delays
            time.sleep(1)
        
        # Final commit
        db.session.commit()
        
        logging.info(f"Scraping completed! Success: {success_count}, Failed: {fail_count}")
        return {'success': success_count, 'failed': fail_count, 'total': len(products)}

if __name__ == "__main__":
    result = scrape_all_images()
    print(f"Final result: {result}")