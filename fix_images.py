#!/usr/bin/env python3
"""
Fix product images by properly scraping from Karaca UK website
"""

import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse
import time
import logging
from app import app, db
from models import Product

logging.basicConfig(level=logging.INFO)

class AdvancedImageScraper:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.9,tr;q=0.8',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
            'Sec-Fetch-Dest': 'document',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-Site': 'none',
            'Cache-Control': 'no-cache'
        })

    def scrape_product_image(self, product_url, product_name=""):
        """
        Scrape actual product image from Karaca UK website
        """
        if not product_url:
            return None
        
        try:
            print(f"Scraping: {product_url}")
            
            response = self.session.get(product_url, timeout=20)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Look for Shopify product images in JSON-LD data
            json_scripts = soup.find_all('script', type='application/ld+json')
            for script in json_scripts:
                try:
                    import json
                    data = json.loads(script.string)
                    if isinstance(data, dict) and 'image' in data:
                        images = data['image']
                        if isinstance(images, list) and images:
                            image_url = images[0]
                            if self.is_valid_image_url(image_url):
                                print(f"Found JSON-LD image: {image_url}")
                                return image_url
                        elif isinstance(images, str):
                            if self.is_valid_image_url(images):
                                print(f"Found JSON-LD image: {images}")
                                return images
                except:
                    continue
            
            # Look for Open Graph image
            og_image = soup.find('meta', property='og:image')
            if og_image and og_image.get('content'):
                image_url = og_image['content']
                if self.is_valid_image_url(image_url):
                    print(f"Found OG image: {image_url}")
                    return image_url
            
            # Look for product images in various Shopify containers
            selectors = [
                # Shopify theme specific selectors
                '.product__media img[src*="cdn.shopify"]',
                '.product-single__photo[src*="cdn.shopify"]',
                '.product__photo img[src*="cdn.shopify"]',
                '.media img[src*="cdn.shopify"]',
                
                # General product image selectors
                '.product-image img',
                '.main-product-image img',
                '.product-gallery img:first-child',
                '.product-photos img:first-child',
                
                # Fallback selectors
                'img[src*="karaca-homend"]',
                'img[src*="product"]',
                'img[alt*="' + product_name.split()[0].lower() + '"]' if product_name else 'img',
            ]
            
            for selector in selectors:
                try:
                    img_elements = soup.select(selector)
                    for img in img_elements:
                        src = img.get('src') or img.get('data-src') or img.get('data-original')
                        if src and self.is_valid_image_url(src):
                            # Convert to absolute URL
                            if src.startswith('//'):
                                src = 'https:' + src
                            elif src.startswith('/'):
                                src = urljoin(product_url, src)
                            
                            # Clean Shopify URL parameters for better quality
                            if 'cdn.shopify.com' in src:
                                # Remove size constraints to get full size image
                                src = src.split('?')[0]
                                if '_' in src and any(src.endswith(ext) for ext in ['.jpg', '.png', '.webp']):
                                    # Remove Shopify size suffix
                                    parts = src.rsplit('_', 1)
                                    if len(parts) == 2 and 'x' in parts[1]:
                                        extension = parts[1].split('.')[-1]
                                        src = parts[0] + '.' + extension
                            
                            # Skip obviously generic images
                            if any(skip in src.lower() for skip in [
                                'logo', 'banner', 'icon', 'placeholder', 
                                'default', 'no-image', 'coming-soon',
                                'dinner_sets.png'  # This is the generic placeholder we keep getting
                            ]):
                                continue
                            
                            print(f"Found candidate image: {src}")
                            
                            # Verify image exists and is not too small
                            if self.verify_image(src):
                                print(f"✓ Valid image found: {src}")
                                return src
                except Exception as e:
                    print(f"Error with selector {selector}: {e}")
                    continue
            
            # Final fallback: look for any decent sized image
            all_images = soup.find_all('img')
            for img in all_images:
                src = img.get('src') or img.get('data-src')
                if not src:
                    continue
                
                # Skip small images and known non-product images
                if any(skip in src.lower() for skip in [
                    'logo', 'icon', 'banner', 'badge', 'star', 'review',
                    'payment', 'shipping', 'social', 'footer'
                ]):
                    continue
                
                # Convert to absolute URL
                if src.startswith('//'):
                    src = 'https:' + src
                elif src.startswith('/'):
                    src = urljoin(product_url, src)
                
                if self.is_valid_image_url(src) and self.verify_image(src):
                    print(f"✓ Fallback image found: {src}")
                    return src
            
            print("No suitable image found")
            return None
            
        except Exception as e:
            print(f"Error scraping {product_url}: {e}")
            return None

    def is_valid_image_url(self, url):
        """Check if URL looks like a valid image"""
        if not url or not isinstance(url, str):
            return False
        
        url = url.lower().strip()
        
        # Must be HTTP/HTTPS
        if not url.startswith(('http://', 'https://')):
            return False
        
        # Must end with image extension or be from CDN
        image_extensions = ('.jpg', '.jpeg', '.png', '.webp', '.gif')
        return url.endswith(image_extensions) or 'cdn.shopify.com' in url

    def verify_image(self, url):
        """Verify that image URL is accessible and not too small"""
        try:
            response = self.session.head(url, timeout=10)
            if response.status_code == 200:
                # Check content length if available
                content_length = response.headers.get('content-length')
                if content_length and int(content_length) < 1000:  # Skip very small images
                    return False
                return True
        except:
            pass
        return False

def fix_product_images():
    """Fix images for all products"""
    
    with app.app_context():
        scraper = AdvancedImageScraper()
        
        # Get products that need images
        products = Product.query.filter(
            Product.product_link.isnot(None)
        ).limit(50).all()  # Start with first 50
        
        print(f"Processing {len(products)} products...")
        
        success_count = 0
        
        for i, product in enumerate(products, 1):
            print(f"\n[{i}/{len(products)}] {product.sku} - {product.product_name}")
            
            if product.product_link:
                image_url = scraper.scrape_product_image(product.product_link, product.product_name)
                if image_url:
                    product.image_url = image_url
                    success_count += 1
                    print(f"✓ Image updated for {product.sku}")
                else:
                    print(f"✗ No image found for {product.sku}")
            
            # Commit every 10 products
            if i % 10 == 0:
                db.session.commit()
                print(f"Committed batch {i//10}")
                time.sleep(2)  # Be respectful to server
        
        # Final commit
        db.session.commit()
        print(f"\n✓ Completed! {success_count}/{len(products)} products now have images")

if __name__ == "__main__":
    fix_product_images()