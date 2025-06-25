#!/usr/bin/env python3
"""Scrape product images for all products with URLs"""

import requests
from bs4 import BeautifulSoup
import sys
import time
import random
from urllib.parse import urljoin

sys.path.append('.')
from models import db, Product
from app import app

def get_karaca_image(url):
    """Extract product image from Karaca URL"""
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
        }
        
        response = requests.get(url, headers=headers, timeout=12)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Method 1: og:image meta tag (most reliable for Shopify)
        og_image = soup.find('meta', property='og:image')
        if og_image and og_image.get('content'):
            img_url = og_image['content']
            if img_url.startswith('//'):
                img_url = 'https:' + img_url
            return img_url
        
        # Method 2: Look for main product images
        selectors = [
            'img[src*="products/"]',
            '.product-single__photo img',
            '.product__media img',
            'img[data-zoom-src]'
        ]
        
        for selector in selectors:
            img = soup.select_one(selector)
            if img:
                src = img.get('src') or img.get('data-src') or img.get('data-zoom-src')
                if src and 'products/' in src:
                    if src.startswith('//'):
                        src = 'https:' + src
                    elif src.startswith('/'):
                        src = urljoin(url, src)
                    return src
        
        return None
        
    except Exception as e:
        print(f"Error scraping {url}: {e}")
        return None

def scrape_all_images():
    """Scrape images for all products with URLs"""
    
    with app.app_context():
        # Get all products with URLs that don't have images
        products = Product.query.filter(
            Product.product_link.isnot(None),
            Product.product_link != '',
            Product.image_url.is_(None)
        ).all()
        
        print(f"Scraping images for {len(products)} products")
        
        successful = 0
        failed = 0
        
        for i, product in enumerate(products):
            try:
                print(f"[{i+1}/{len(products)}] {product.sku}")
                
                image_url = get_karaca_image(product.product_link)
                
                if image_url:
                    print(f"  ✓ Found: {image_url[:80]}...")
                    product.image_url = image_url
                    successful += 1
                    
                    # Commit every 20 successful finds
                    if successful % 20 == 0:
                        db.session.commit()
                        print(f"  Saved progress: {successful} images")
                else:
                    print(f"  ✗ No image found")
                    failed += 1
                
                # Random delay to be respectful to server
                time.sleep(random.uniform(0.8, 1.5))
                
            except Exception as e:
                print(f"  Error: {e}")
                failed += 1
                continue
        
        # Final commit
        db.session.commit()
        print(f"\nCompleted: {successful} images found, {failed} failed")
        
        # Show final count
        total_with_images = Product.query.filter(
            Product.image_url.isnot(None),
            Product.image_url != ''
        ).count()
        print(f"Total products with images: {total_with_images}")

if __name__ == "__main__":
    scrape_all_images()