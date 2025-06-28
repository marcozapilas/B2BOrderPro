#!/usr/bin/env python3
"""
Run scraping with proper application context
"""

from app import app
from simple_batch_scraper import scrape_small_batch
from product_description_scraper import scrape_descriptions_batch
from models import db, Product
import time
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def run_multiple_batches():
    """Run multiple scraping batches"""
    with app.app_context():
        # Get initial status
        missing_images = Product.query.filter(
            (Product.image_url == None) | 
            (Product.image_url == '') | 
            (Product.image_url.like('%no-image%'))
        ).count()
        
        missing_descriptions = Product.query.filter(
            (Product.description_raw == None) | 
            (Product.description_raw == '')
        ).count()
        
        logger.info(f"Initial status: {missing_images} missing images, {missing_descriptions} missing descriptions")
        
        # Run image scraping batches
        for i in range(10):
            if missing_images > 0:
                logger.info(f"Running image batch {i+1}/10...")
                try:
                    scrape_small_batch()
                    time.sleep(2)
                    
                    # Update count
                    missing_images = Product.query.filter(
                        (Product.image_url == None) | 
                        (Product.image_url == '') | 
                        (Product.image_url.like('%no-image%'))
                    ).count()
                    
                    logger.info(f"After batch {i+1}: {missing_images} images remaining")
                    
                except Exception as e:
                    logger.error(f"Image batch {i+1} error: {e}")
                    
        # Run description scraping batches  
        for i in range(10):
            if missing_descriptions > 0:
                logger.info(f"Running description batch {i+1}/10...")
                try:
                    scrape_descriptions_batch()
                    time.sleep(2)
                    
                    # Update count
                    missing_descriptions = Product.query.filter(
                        (Product.description_raw == None) | 
                        (Product.description_raw == '')
                    ).count()
                    
                    logger.info(f"After batch {i+1}: {missing_descriptions} descriptions remaining")
                    
                except Exception as e:
                    logger.error(f"Description batch {i+1} error: {e}")
                    
        logger.info("Scraping batches complete!")

if __name__ == "__main__":
    run_multiple_batches()