"""
Automated script to scrape all product images until completion
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import time
import logging
from app import app, db
from simple_batch_scraper import scrape_small_batch, get_image_stats

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def auto_scrape_until_complete(target_images=791):
    """
    Automatically scrape images in batches until we reach the target
    """
    with app.app_context():
        logger.info(f"Starting automated scraping to reach {target_images} images")
        
        batch_count = 0
        total_scraped = 0
        
        while True:
            # Get current status
            stats = get_image_stats()
            current_images = stats.get('with_images', 0)
            remaining = stats.get('without_images', 0)
            
            logger.info(f"Current progress: {current_images} images, {remaining} remaining")
            
            # Check if we've reached our target
            if current_images >= target_images or remaining == 0:
                logger.info(f"Scraping complete! Final count: {current_images} images")
                break
                
            # Run a batch
            batch_count += 1
            logger.info(f"Running batch {batch_count}...")
            
            try:
                result = scrape_small_batch()
                
                if result.get('success'):
                    scraped_this_batch = result.get('scraped', 0)
                    failed_this_batch = result.get('failed', 0)
                    total_scraped += scraped_this_batch
                    
                    logger.info(f"Batch {batch_count}: {scraped_this_batch} scraped, {failed_this_batch} failed")
                    logger.info(f"Total scraped so far: {total_scraped}")
                    
                    # Short delay between batches to be respectful
                    time.sleep(2)
                    
                else:
                    logger.error(f"Batch {batch_count} failed: {result.get('error', 'Unknown error')}")
                    break
                    
            except Exception as e:
                logger.error(f"Error in batch {batch_count}: {e}")
                break
        
        # Final status
        final_stats = get_image_stats()
        logger.info(f"Final results: {final_stats.get('with_images', 0)} images out of {final_stats.get('total_products', 0)} products")
        logger.info(f"Completion: {final_stats.get('completion_percentage', 0)}%")
        
        return final_stats

if __name__ == "__main__":
    auto_scrape_until_complete()