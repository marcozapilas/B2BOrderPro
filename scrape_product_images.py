#!/usr/bin/env python3
"""Improved image scraper for Karaca products"""

import requests
from bs4 import BeautifulSoup
import sys
import time
import json
from urllib.parse import urljoin

sys.path.append('.')
from models import db, Product
from app import app

def get_karaca_product_image(url):
    """Get the main product image from a Karaca product page"""
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }
        
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Look for JSON-LD structured data (common in Shopify stores)
        json_scripts = soup.find_all('script', type='application/ld+json')
        for script in json_scripts:
            try:
                data = json.loads(script.string)
                if isinstance(data, dict) and 'image' in data:
                    image_url = data['image']
                    if isinstance(image_url, list) and image_url:
                        return image_url[0]
                    elif isinstance(image_url, str):
                        return image_url
            except:
                continue
        
        # Look for meta og:image
        og_image = soup.find('meta', property='og:image')
        if og_image and og_image.get('content'):
            return og_image['content']
        
        # Look for specific Shopify product image patterns
        shopify_selectors = [
            'img[data-zoom-src]',
            '.product-single__photo img',
            '.product__media img',
            'img[src*="products/"]'
        ]
        
        for selector in shopify_selectors:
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

def scrape_sample_images():
    """Scrape images for a small sample of products"""
    
    with app.app_context():
        # Get first 10 products with URLs to test
        products = Product.query.filter(
            Product.product_link.isnot(None),
            Product.product_link != ''
        ).limit(10).all()
        
        print(f"Testing image scraping for {len(products)} products")
        
        for i, product in enumerate(products):
            print(f"Processing {i+1}/{len(products)}: {product.sku}")
            
            image_url = get_karaca_product_image(product.product_link)
            
            if image_url:
                print(f"Found image: {image_url}")
                product.image_url = image_url
                db.session.commit()
            else:
                print("No image found")
            
            time.sleep(2)  # Be respectful to the server

if __name__ == "__main__":
    scrape_sample_images()