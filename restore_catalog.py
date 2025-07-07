#!/usr/bin/env python3
"""
Catalog Restore Utility for Homend B2B Platform
Creates a backup/restore system for accidentally deleted catalogs
"""
import os
import sys
sys.path.append('.')

from app import app, db
from models import CatalogUpload, Product, CustomerCatalogAssignment
from datetime import datetime
import logging

def create_sample_catalog():
    """Create a sample catalog if none exists"""
    with app.app_context():
        existing_catalogs = CatalogUpload.query.count()
        
        if existing_catalogs == 0:
            print("No catalogs found. Creating sample catalog...")
            
            # Create a sample catalog
            catalog = CatalogUpload(
                filename='restored_catalog.xlsx',
                catalog_name='Kurtarılan Katalog',
                uploaded_by='admin',
                products_count=0,
                notes='Otomatik olarak oluşturulan kurtarma kataloğu'
            )
            db.session.add(catalog)
            db.session.commit()
            
            print(f"Sample catalog created with ID: {catalog.id}")
            return catalog.id
        else:
            print(f"Found {existing_catalogs} existing catalogs")
            return None

def restore_orphaned_products():
    """Restore products that don't have a valid catalog_id"""
    with app.app_context():
        # Find products without valid catalog references
        orphaned_products = db.session.query(Product).filter(
            ~Product.catalog_id.in_(
                db.session.query(CatalogUpload.id)
            )
        ).all()
        
        if orphaned_products:
            print(f"Found {len(orphaned_products)} orphaned products")
            
            # Create a recovery catalog
            recovery_catalog = CatalogUpload(
                filename='recovery_catalog.xlsx',
                catalog_name='Kurtarılan Ürünler Kataloğu',
                uploaded_by='admin',
                products_count=len(orphaned_products),
                notes=f'Silinen kataloglardan kurtarılan {len(orphaned_products)} ürün'
            )
            db.session.add(recovery_catalog)
            db.session.flush()
            
            # Assign orphaned products to recovery catalog
            for product in orphaned_products:
                product.catalog_id = recovery_catalog.id
            
            db.session.commit()
            print(f"Recovery catalog created with ID: {recovery_catalog.id}")
            return recovery_catalog.id
        else:
            print("No orphaned products found")
            return None

def list_all_catalogs():
    """List all catalogs in the system"""
    with app.app_context():
        catalogs = CatalogUpload.query.order_by(CatalogUpload.upload_date.desc()).all()
        
        print("\n=== All Catalogs ===")
        for catalog in catalogs:
            print(f"ID: {catalog.id}")
            print(f"Name: {catalog.catalog_name}")
            print(f"Products: {catalog.products_count}")
            print(f"Upload Date: {catalog.upload_date}")
            print(f"Active: {catalog.is_active}")
            print("-" * 30)

if __name__ == "__main__":
    print("Homend B2B Catalog Restore Utility")
    print("=" * 40)
    
    list_all_catalogs()
    
    # Check for sample catalog creation
    sample_id = create_sample_catalog()
    
    # Check for orphaned products
    recovery_id = restore_orphaned_products()
    
    if sample_id or recovery_id:
        print("\nRestore operations completed!")
        list_all_catalogs()
    else:
        print("\nNo restore operations needed.")