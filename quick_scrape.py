#!/usr/bin/env python3
"""Quick scraping batches"""

from app import app
from simple_batch_scraper import scrape_small_batch
from models import db, Product

def quick_scrape():
    with app.app_context():
        # Check current status
        missing = Product.query.filter(
            (Product.image_url == None) | 
            (Product.image_url == '') | 
            (Product.image_url.like('%no-image%'))
        ).count()
        
        print(f"Missing images: {missing}")
        
        if missing > 0:
            print("Running batch...")
            scrape_small_batch()
            
            # Check after
            missing_after = Product.query.filter(
                (Product.image_url == None) | 
                (Product.image_url == '') | 
                (Product.image_url.like('%no-image%'))
            ).count()
            
            print(f"After batch: {missing_after} missing")
            print(f"Progress: -{missing - missing_after}")
        else:
            print("All images complete!")

if __name__ == "__main__":
    quick_scrape()