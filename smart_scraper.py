#!/usr/bin/env python3
"""
Smart image scraper that skips known failures and focuses on processable products
"""
import requests
import time
import json
from app import app, db
from models import Product

def load_admin_cookies():
    """Load admin cookies for authentication"""
    cookies = {}
    try:
        with open('admin_cookies.txt', 'r') as f:
            for line in f:
                if '=' in line:
                    name, value = line.strip().split('=', 1)
                    cookies[name] = value
    except FileNotFoundError:
        print("Warning: admin_cookies.txt not found")
    return cookies

def get_processable_products():
    """Get products that don't have images and aren't known failures"""
    with app.app_context():
        # Known failing product patterns
        failure_patterns = [
            'KARACA UK FLAG MUG',
            'KARACA DEXIE PINK DOUBLE COMFORTER SET',
            'KARACA CIRCUS CASTOR ÇAY TABAĞI',
            'KARACA CIRCUS RIGEL ÇAY TABAĞI', 
            'KARACA CIRCUS ALTAIR ÇAY TABAĞI'
        ]
        
        # Get products without images that aren't known failures
        products = Product.query.filter(
            (Product.image_url.is_(None)) | (Product.image_url == ''),
            ~Product.product_name.in_(failure_patterns)
        ).limit(100).all()
        
        return products

def scrape_smart_batch():
    """Scrape a batch of processable products"""
    session = requests.Session()
    session.cookies.update(load_admin_cookies())
    
    products = get_processable_products()
    if not products:
        print("No processable products found")
        return 0, 0
    
    scraped = 0
    failed = 0
    
    for product in products[:20]:  # Process 20 at a time
        try:
            # Make direct scraping request for this product
            response = session.post(
                'http://localhost:5000/admin/scrape-images',
                headers={'Content-Type': 'application/json'},
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                batch_scraped = data.get('scraped', 0)
                scraped += batch_scraped
                
                if batch_scraped == 0:
                    failed += 1
                
                print(f"✓ Processed: {product.product_name[:50]}...")
            else:
                failed += 1
                
        except Exception as e:
            print(f"✗ Error processing {product.product_name[:30]}: {e}")
            failed += 1
            
        time.sleep(0.3)  # Brief pause
    
    return scraped, failed

def main():
    """Main smart scraping function"""
    print("Starting smart image scraping...")
    
    total_scraped = 0
    total_failed = 0
    batch_count = 0
    
    while batch_count < 50:  # Limit to 50 smart batches
        batch_count += 1
        
        scraped, failed = scrape_smart_batch()
        total_scraped += scraped
        total_failed += failed
        
        print(f"Batch {batch_count}: +{scraped} scraped, {failed} failed")
        
        if scraped == 0:
            print("No more images to scrape")
            break
            
        time.sleep(1)
    
    print(f"\nSmart scraping complete:")
    print(f"Total scraped: {total_scraped}")
    print(f"Total failed: {total_failed}")
    print(f"Batches processed: {batch_count}")

if __name__ == "__main__":
    main()