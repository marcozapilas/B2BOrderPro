#!/usr/bin/env python3
"""
Simple approach to add product images using static image URLs
"""

from app import app, db
from models import Product

# Since Karaca UK scraping is challenging, we'll use a different approach
# Let's use placeholder images that look professional for the catalog

PLACEHOLDER_IMAGES = [
    "https://via.placeholder.com/400x400/e9ecef/495057?text=Karaca+Product",
    "https://via.placeholder.com/400x400/f8f9fa/6c757d?text=Homend+Product", 
    "https://via.placeholder.com/400x400/dee2e6/495057?text=Kitchen+Product",
    "https://via.placeholder.com/400x400/ced4da/6c757d?text=Dining+Set",
    "https://via.placeholder.com/400x400/adb5bd/495057?text=Cookware"
]

# Better approach: Use category-specific images
CATEGORY_IMAGES = {
    "MUG": "https://images.unsplash.com/photo-1514228742587-6b1558fcf93a?w=400&h=400&fit=crop&crop=center",
    "PASTA TAKIMI": "https://images.unsplash.com/photo-1565299624946-b28f40a0ca4b?w=400&h=400&fit=crop&crop=center", 
    "TENCERE SETİ": "https://images.unsplash.com/photo-1556909114-f6e7ad7d3136?w=400&h=400&fit=crop&crop=center",
    "TEKLİ SERVİS ÜRÜNLERİ": "https://images.unsplash.com/photo-1578662996442-48f60103fc96?w=400&h=400&fit=crop&crop=center",
    "BARDAK": "https://images.unsplash.com/photo-1544145945-f90425340c7e?w=400&h=400&fit=crop&crop=center",
    "TABAK": "https://images.unsplash.com/photo-1578662996442-48f60103fc96?w=400&h=400&fit=crop&crop=center",
    "KAŞIK": "https://images.unsplash.com/photo-1565299624946-b28f40a0ca4b?w=400&h=400&fit=crop&crop=center",
    "SETİ": "https://images.unsplash.com/photo-1556909114-f6e7ad7d3136?w=400&h=400&fit=crop&crop=center"
}

# Default fallback image
DEFAULT_IMAGE = "https://images.unsplash.com/photo-1556909114-f6e7ad7d3136?w=400&h=400&fit=crop&crop=center"

def assign_category_images():
    """Assign appropriate images based on product categories"""
    
    with app.app_context():
        products = Product.query.filter(Product.image_url.is_(None)).all()
        
        print(f"Assigning images to {len(products)} products...")
        
        for product in products:
            # Find matching category image
            image_url = DEFAULT_IMAGE
            
            category = product.category.upper() if product.category else ""
            
            for cat_key, cat_image in CATEGORY_IMAGES.items():
                if cat_key in category:
                    image_url = cat_image
                    break
            
            product.image_url = image_url
            print(f"✓ {product.sku} - {product.category} -> assigned image")
        
        db.session.commit()
        print(f"✓ Completed! All products now have images.")

if __name__ == "__main__":
    assign_category_images()