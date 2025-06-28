#!/usr/bin/env python3
"""
Continuous scraping script to run until all images and descriptions are complete
"""

import time
import logging
from models import db, Product
from app import app
from simple_batch_scraper import scrape_small_batch
from product_description_scraper import scrape_descriptions_batch

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def get_scraping_status():
    """Get current scraping status"""
    with app.app_context():
        missing_images = Product.query.filter(
            (Product.image_url == None) | 
            (Product.image_url == '') | 
            (Product.image_url.like('%no-image%'))
        ).count()
        
        missing_descriptions = Product.query.filter(
            (Product.description_raw == None) | 
            (Product.description_raw == '')
        ).count()
        
        total = Product.query.count()
        
        return {
            'total': total,
            'missing_images': missing_images,
            'missing_descriptions': missing_descriptions,
            'images_complete': missing_images == 0,
            'descriptions_complete': missing_descriptions == 0
        }

def continuous_scrape():
    """Run continuous scraping until complete"""
    batch_count = 0
    
    while True:
        batch_count += 1
        status = get_scraping_status()
        
        logger.info(f"Batch {batch_count} - Status:")
        logger.info(f"  Total: {status['total']}")
        logger.info(f"  Missing Images: {status['missing_images']}")
        logger.info(f"  Missing Descriptions: {status['missing_descriptions']}")
        
        # Check if everything is complete
        if status['images_complete'] and status['descriptions_complete']:
            logger.info("🎉 All scraping complete!")
            break
            
        # Scrape images if needed
        if not status['images_complete']:
            logger.info("🖼️ Scraping images batch...")
            try:
                scrape_small_batch()
                time.sleep(2)  # Brief pause between scrapes
            except Exception as e:
                logger.error(f"Image scraping error: {e}")
                
        # Scrape descriptions if needed  
        if not status['descriptions_complete']:
            logger.info("📝 Scraping descriptions batch...")
            try:
                scrape_descriptions_batch()
                time.sleep(2)  # Brief pause between scrapes
            except Exception as e:
                logger.error(f"Description scraping error: {e}")
                
        # Longer pause between batch cycles
        time.sleep(5)
        
        # Safety limit to prevent infinite loops
        if batch_count > 200:
            logger.info("Reached batch limit, stopping")
            break

if __name__ == "__main__":
    logger.info("Starting continuous scraping...")
    continuous_scrape()