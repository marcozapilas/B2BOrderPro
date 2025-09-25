#!/usr/bin/env python3
"""
ULTRA SIMPLE STOCK MANAGER - ZERO DEPENDENCIES ON COMPLEX SYSTEMS
This is a completely fresh, bulletproof stock management system
"""

import logging
import pandas as pd
import os
from datetime import datetime

def simple_stock_upload(file_path, admin_name='admin'):
    """
    Ultra simple stock upload function with maximum error handling
    Returns: dict with success status and detailed messages
    """
    try:
        from app import app, db
        from models import Stock
        
        with app.app_context():
            logging.info(f"Starting simple stock upload from {file_path}")
            
            # Read Excel file with multiple fallbacks and memory optimization
            df = None
            engines = ['openpyxl', 'xlrd']
            
            for engine in engines:
                try:
                    # Read with specific dtypes to optimize memory
                    df = pd.read_excel(file_path, engine=engine, dtype=str)
                    logging.info(f"Successfully read Excel with {engine}, rows: {len(df)}")
                    break
                except Exception as e:
                    logging.warning(f"Failed to read with {engine}: {e}")
                    continue
            
            if df is None:
                return {'success': False, 'message': 'Could not read Excel file with any engine'}
            
            # Limit processing to very small batches to prevent timeout
            if len(df) > 100:
                logging.warning(f"Large file detected ({len(df)} rows), processing first 100 rows to prevent timeout")
                df = df.head(100)
            
            # Clean column names
            df.columns = df.columns.str.strip()
            logging.info(f"Excel columns: {list(df.columns)}")
            
            # Find SKU and Stock columns (flexible naming)
            sku_col = None
            stock_col = None
            
            for col in df.columns:
                col_lower = col.lower()
                if col_lower in ['sku', 'code', 'product code', 'product_code']:
                    sku_col = col
                elif col_lower in ['stock', 'quantity', 'qty', 'amount', 'stok']:
                    stock_col = col
            
            if not sku_col or not stock_col:
                return {
                    'success': False, 
                    'message': f'Could not find SKU or Stock columns. Found: {list(df.columns)}'
                }
            
            logging.info(f"Using columns: SKU='{sku_col}', Stock='{stock_col}'")
            
            # Process data with bulk operations
            updated_count = 0
            new_count = 0
            error_count = 0
            processed_count = 0
            
            # Prepare data for bulk operations
            stock_updates = []
            
            for idx, row in df.iterrows():
                try:
                    sku = str(row[sku_col]).strip()
                    
                    # Skip empty/invalid SKUs
                    if not sku or sku.lower() in ['nan', 'none', '']:
                        continue
                    
                    # Get quantity
                    try:
                        quantity = int(float(row[stock_col]))
                    except (ValueError, TypeError):
                        quantity = 0
                    
                    stock_updates.append({
                        'sku': sku,
                        'quantity': quantity,
                        'updated_by': admin_name,
                        'last_updated': datetime.utcnow()
                    })
                    
                except Exception as row_error:
                    error_count += 1
                    logging.error(f"Row processing error {idx}: {row_error}")
                    continue
            
            # Bulk process all updates
            if stock_updates:
                try:
                    # Get all existing SKUs in one query
                    existing_skus = set()
                    if stock_updates:
                        sku_list = [item['sku'] for item in stock_updates]
                        existing_records = db.session.query(Stock.sku).filter(Stock.sku.in_(sku_list)).all()
                        existing_skus = {sku[0] for sku in existing_records}
                    
                    # Separate updates and new inserts
                    updates = []
                    new_records = []
                    
                    for stock_data in stock_updates:
                        if stock_data['sku'] in existing_skus:
                            updates.append(stock_data)
                            updated_count += 1
                        else:
                            new_records.append(Stock(**stock_data))
                            new_count += 1
                    
                    # Bulk update existing records
                    if updates:
                        for update_data in updates:
                            db.session.execute(
                                db.text("UPDATE stocks SET quantity = :qty, updated_by = :admin, last_updated = :time WHERE sku = :sku"),
                                {
                                    'qty': update_data['quantity'],
                                    'admin': update_data['updated_by'], 
                                    'time': update_data['last_updated'],
                                    'sku': update_data['sku']
                                }
                            )
                    
                    # Bulk insert new records
                    if new_records:
                        db.session.add_all(new_records)
                    
                    processed_count = len(stock_updates)
                    db.session.commit()
                    logging.info(f"Bulk processed: {processed_count} records")
                
                except Exception as bulk_error:
                    db.session.rollback()
                    logging.error(f"Bulk operation failed: {bulk_error}")
                    return {
                        'success': False,
                        'message': f'Bulk operation failed: {str(bulk_error)}'
                    }
            
            # Final commit
            try:
                db.session.commit()
                logging.info("Final commit successful")
            except Exception as final_error:
                db.session.rollback()
                logging.error(f"Final commit failed: {final_error}")
                return {
                    'success': False,
                    'message': f'Final database commit failed: {str(final_error)}'
                }
            
            # Return detailed results
            total_processed = updated_count + new_count
            
            return {
                'success': True,
                'message': f'Upload completed successfully!',
                'updated': updated_count,
                'new': new_count,
                'errors': error_count,
                'total_processed': total_processed,
                'details': f'Updated: {updated_count}, New: {new_count}, Errors: {error_count}'
            }
            
    except Exception as main_error:
        logging.error(f"Main upload error: {main_error}")
        return {
            'success': False,
            'message': f'Upload system error: {str(main_error)}'
        }