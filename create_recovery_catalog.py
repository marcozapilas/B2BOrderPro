#!/usr/bin/env python3
"""
Create a recovery catalog for the user
"""
import sys
sys.path.append('.')

from app import app, db
from models import CatalogUpload
from datetime import datetime

def create_recovery_catalog():
    """Create a recovery catalog"""
    with app.app_context():
        # Create recovery catalog
        recovery_catalog = CatalogUpload(
            filename='recovery_catalog_backup.xlsx',
            catalog_name='Kurtarılan Katalog (Yedek)',
            uploaded_by='admin',
            products_count=0,
            notes='Silinen katalog için oluşturulan kurtarma kataloğu. Excel yükleme ile ürünler eklenebilir.',
            is_active=True
        )
        
        db.session.add(recovery_catalog)
        db.session.commit()
        
        print(f"Recovery catalog created:")
        print(f"ID: {recovery_catalog.id}")
        print(f"Name: {recovery_catalog.catalog_name}")
        print(f"Status: Active")
        
        return recovery_catalog.id

if __name__ == "__main__":
    catalog_id = create_recovery_catalog()
    print(f"\nRecovery catalog ready for use with ID: {catalog_id}")