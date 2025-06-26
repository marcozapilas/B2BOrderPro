#!/usr/bin/env python3
"""
Working image scraper for Karaca UK products
"""

import requests
from bs4 import BeautifulSoup
import json
import re
from urllib.parse import urljoin, urlparse
import time
from app import app, db
from models import Product

class WorkingImageScraper:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9',
            'Accept-Encoding': 'gzip, deflate, br',
            'Cache-Control': 'no-cache',
            'Pragma': 'no-cache'
        })

    def extract_image_from_url(self, product_url):
        """Extract product image from Karaca UK product page"""
        if not product_url:
            return None
            
        try:
            print(f"Scraping: {product_url}")
            response = self.session.get(product_url, timeout=15)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Strategy 1: Check Open Graph image
            og_image = soup.find('meta', property='og:image')
            if og_image and og_image.get('content'):
                image_url = og_image['content']
                if self.validate_image_url(image_url):
                    print(f"✓ Found OG image: {image_url}")
                    return image_url
            
            # Strategy 2: Look for JSON-LD structured data
            json_ld_scripts = soup.find_all('script', type='application/ld+json')
            for script in json_ld_scripts:
                try:
                    data = json.loads(script.string)
                    if isinstance(data, dict) and 'image' in data:
                        images = data['image']
                        if isinstance(images, list) and images:
                            image_url = images[0]
                        elif isinstance(images, str):
                            image_url = images
                        else:
                            continue
                            
                        if self.validate_image_url(image_url):
                            print(f"✓ Found JSON-LD image: {image_url}")
                            return image_url
                except:
                    continue
            
            # Strategy 3: Look for Shopify product images
            shopify_selectors = [
                '.product__media img',
                '.product-single__photo',
                '.media img',
                'img[src*="cdn.shopify.com"]',
                '.product-form__media img'
            ]
            
            for selector in shopify_selectors:
                imgs = soup.select(selector)
                for img in imgs:
                    src = img.get('src') or img.get('data-src')
                    if src and 'cdn.shopify.com' in src:
                        # Clean Shopify URL
                        if src.startswith('//'):
                            src = 'https:' + src
                        
                        # Remove size parameters for better quality
                        if '?' in src:
                            src = src.split('?')[0]
                        
                        if self.validate_image_url(src):
                            print(f"✓ Found Shopify image: {src}")
                            return src
            
            # Strategy 4: Fallback - look for any product image
            all_imgs = soup.find_all('img')
            for img in all_imgs:
                src = img.get('src') or img.get('data-src')
                if not src:
                    continue
                
                # Convert relative URLs
                if src.startswith('//'):
                    src = 'https:' + src
                elif src.startswith('/'):
                    src = urljoin(product_url, src)
                
                # Skip obvious non-product images
                if any(skip in src.lower() for skip in ['logo', 'icon', 'banner', 'payment']):
                    continue
                
                if self.validate_image_url(src):
                    print(f"✓ Found fallback image: {src}")
                    return src
            
            print("✗ No image found")
            return None
            
        except Exception as e:
            print(f"✗ Error scraping {product_url}: {e}")
            return None

    def validate_image_url(self, url):
        """Validate that URL is a proper image"""
        if not url or not isinstance(url, str):
            return False
        
        url = url.strip()
        if not url.startswith(('http://', 'https://')):
            return False
        
        # Check if it's an image file or from CDN
        return (url.lower().endswith(('.jpg', '.jpeg', '.png', '.webp', '.gif')) or 
                'cdn.shopify.com' in url or 
                'karaca' in url)

def scrape_all_product_images():
    """Scrape images for all products with links"""
    
    with app.app_context():
        scraper = WorkingImageScraper()
        
        # Get products that need images
        products = Product.query.filter(
            Product.product_link.isnot(None),
            Product.image_url.is_(None)
        ).all()
        
        print(f"Found {len(products)} products needing images")
        
        success_count = 0
        
        for i, product in enumerate(products[:20], 1):  # Process first 20
            print(f"\n[{i}/20] {product.sku} - {product.product_name}")
            
            image_url = scraper.extract_image_from_url(product.product_link)
            
            if image_url:
                product.image_url = image_url
                success_count += 1
                print(f"  ✓ Image saved")
            else:
                print(f"  ✗ No image found")
            
            # Commit every 5 products
            if i % 5 == 0:
                db.session.commit()
                print(f"  → Committed batch")
                time.sleep(1)  # Be respectful
        
        # Final commit
        db.session.commit()
        print(f"\n✅ Success: {success_count}/20 products now have images")

if __name__ == "__main__":
    scrape_all_product_images()