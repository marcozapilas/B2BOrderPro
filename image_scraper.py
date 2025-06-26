"""
Image scraping functionality for Karaca UK products
"""
import requests
from bs4 import BeautifulSoup
import logging
import time
import os
from urllib.parse import urljoin, urlparse
from models import Product
from app import db
import trafilatura

class ImageScraper:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        self.scraped_count = 0
        self.failed_count = 0
        
    def scrape_product_image(self, product_link):
        """Scrape image URL from a single product page"""
        try:
            if not product_link or not product_link.strip():
                return None
                
            # Clean the URL
            url = product_link.strip()
            if not url.startswith('http'):
                url = 'https://' + url
                
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # Try multiple selectors for product images on Karaca UK
            image_selectors = [
                'img.product-image',
                'img.main-image',
                '.product-gallery img',
                '.product-images img',
                'img[src*="product"]',
                'img[alt*="product"]',
                '.gallery-image img',
                'img.zoom',
                'img[data-zoom]',
                'img.primary-image',
                '.product-photo img',
                'img[src*="karaca"]'
            ]
            
            for selector in image_selectors:
                img_tag = soup.select_one(selector)
                if img_tag:
                    img_src = img_tag.get('src') or img_tag.get('data-src') or img_tag.get('data-original')
                    if img_src:
                        # Make URL absolute
                        if img_src.startswith('//'):
                            img_src = 'https:' + img_src
                        elif img_src.startswith('/'):
                            img_src = urljoin(url, img_src)
                        elif not img_src.startswith('http'):
                            img_src = urljoin(url, img_src)
                            
                        # Validate image URL
                        if self.is_valid_image_url(img_src):
                            return img_src
            
            # Fallback: look for any large image
            all_images = soup.find_all('img')
            for img in all_images:
                img_src = img.get('src') or img.get('data-src')
                if img_src and self.is_valid_image_url(img_src):
                    if img_src.startswith('//'):
                        img_src = 'https:' + img_src
                    elif img_src.startswith('/'):
                        img_src = urljoin(url, img_src)
                    elif not img_src.startswith('http'):
                        img_src = urljoin(url, img_src)
                    return img_src
                    
            return None
            
        except Exception as e:
            logging.error(f"Error scraping image from {product_link}: {e}")
            return None
    
    def is_valid_image_url(self, url):
        """Check if URL looks like a valid image"""
        if not url:
            return False
            
        # Check file extension
        image_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.webp']
        url_lower = url.lower()
        
        # Check if it has image extension or contains image keywords
        has_extension = any(ext in url_lower for ext in image_extensions)
        has_keywords = any(keyword in url_lower for keyword in ['image', 'img', 'photo', 'picture', 'product'])
        
        # Skip icons, logos, and small images
        skip_keywords = ['icon', 'logo', 'banner', 'button', 'arrow', 'star', 'rating']
        has_skip = any(keyword in url_lower for keyword in skip_keywords)
        
        return (has_extension or has_keywords) and not has_skip
    
    def scrape_all_product_images(self, limit=None):
        """Scrape images for all products without images"""
        try:
            # Get products without images
            query = Product.query.filter(
                (Product.image_url == None) | (Product.image_url == '') | (Product.image_url == 'product image not available')
            )
            
            if limit:
                query = query.limit(limit)
                
            products = query.all()
            
            logging.info(f"Found {len(products)} products without images")
            
            for i, product in enumerate(products):
                if not product.product_link:
                    continue
                    
                logging.info(f"Scraping image {i+1}/{len(products)} for product: {product.product_name[:50]}...")
                
                image_url = self.scrape_product_image(product.product_link)
                
                if image_url:
                    product.image_url = image_url
                    self.scraped_count += 1
                    logging.info(f"✓ Found image for {product.product_name[:50]}")
                else:
                    product.image_url = 'product image not available'
                    self.failed_count += 1
                    logging.warning(f"✗ No image found for {product.product_name[:50]}")
                
                # Commit every 10 products
                if i % 10 == 0:
                    db.session.commit()
                
                # Add delay to be respectful
                time.sleep(0.5)
            
            # Final commit
            db.session.commit()
            
            logging.info(f"Image scraping completed. Success: {self.scraped_count}, Failed: {self.failed_count}")
            
            return {
                'total': len(products),
                'success': self.scraped_count,
                'failed': self.failed_count
            }
            
        except Exception as e:
            db.session.rollback()
            logging.error(f"Error in scrape_all_product_images: {e}")
            raise

def scrape_images_for_products(limit=None):
    """Convenience function to scrape images"""
    scraper = ImageScraper()
    return scraper.scrape_all_product_images(limit)

if __name__ == "__main__":
    # Test single product scraping
    logging.basicConfig(level=logging.INFO)
    scraper = ImageScraper()
    
    # Test with a sample URL
    test_url = "https://www.karaca.com.tr/mutfak/tencere-takimi"
    image_url = scraper.scrape_product_image(test_url)
    print(f"Test image URL: {image_url}")