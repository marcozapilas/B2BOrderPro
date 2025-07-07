#!/usr/bin/env python3
"""
Kontrol 10: Manuel katalog yeniden yükleme
"""
import sys
sys.path.append('.')

from app import app, db
from models import Product, CatalogUpload
import pandas as pd

def reload_catalog():
    with app.app_context():
        # Excel dosyasını oku
        df = pd.read_excel('data/replit_katalog_upload_07.07.2025.xlsx')
        print(f"Excel dosyasından {len(df)} ürün okundu")
        
        # Catalog ID 6'yı bul
        catalog = CatalogUpload.query.get(6)
        if not catalog:
            print("Katalog bulunamadı!")
            return
        
        # Mevcut ürünleri sil
        Product.query.filter_by(catalog_id=6).delete()
        
        products_added = 0
        for _, row in df.iterrows():
            try:
                # Parse product data
                sku = str(row.get('SKU NO', '')).strip()
                product_name = str(row.get('SKU ADI', '')).strip()
                category = str(row.get('Category', '')).strip()
                selling_price = float(row.get('Selling Price', 0))
                purchase_price = float(row.get('Purchase Price', 0)) if pd.notna(row.get('Purchase Price')) else None
                product_link = str(row.get('Link', '')).strip()
                image_url = str(row.get('Image Link', '')).strip()
                
                if not all([sku, product_name, category, selling_price]):
                    continue
                
                # Calculate markup
                markup_percentage = 0
                if purchase_price and purchase_price > 0:
                    markup_percentage = ((selling_price / purchase_price) - 1) * 100
                
                # Create product
                product = Product(
                    sku=sku + "_6",  # Unique SKU with catalog ID
                    product_name=product_name,
                    category=category,
                    sheet_name='Import',
                    suggested_selling_price=selling_price,
                    purchase_price=purchase_price,
                    markup_percentage=markup_percentage,
                    product_link=product_link,
                    image_url=image_url,
                    catalog_id=6
                )
                
                db.session.add(product)
                products_added += 1
                
            except Exception as e:
                print(f"Ürün ekleme hatası {sku}: {e}")
                continue
        
        # Katalog sayısını güncelle
        catalog.products_count = products_added
        db.session.commit()
        
        print(f"Toplam {products_added} ürün başarıyla eklendi")
        return products_added

if __name__ == "__main__":
    result = reload_catalog()
    print(f"Katalog yeniden yüklendi: {result} ürün")