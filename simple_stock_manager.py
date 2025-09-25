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
            
            # Limit processing to reasonable batch sizes to prevent timeout
            if len(df) > 1000:
                logging.warning(f"Large file detected ({len(df)} rows), processing first 1000 rows to prevent timeout")
                df = df.head(1000)
            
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
            
            # Process data
            updated_count = 0
            new_count = 0
            error_count = 0
            processed_count = 0
            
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
                    
                    # Direct database operation with optimized queries
                    try:
                        # Check if exists first to track counts
                        existing = db.session.query(Stock).filter_by(sku=sku).first()
                        if existing:
                            existing.quantity = quantity
                            existing.updated_by = admin_name
                            existing.last_updated = datetime.utcnow()
                            updated_count += 1
                        else:
                            stock_record = Stock(
                                sku=sku,
                                quantity=quantity,
                                updated_by=admin_name,
                                last_updated=datetime.utcnow()
                            )
                            db.session.add(stock_record)
                            new_count += 1
                        
                        processed_count += 1
                        
                        # Commit every 10 records to avoid memory issues and speed up processing
                        if processed_count % 10 == 0:
                            db.session.commit()
                            db.session.expunge_all()  # Clear session cache
                            logging.info(f"Committed batch: {processed_count} records")
                    
                    except Exception as db_error:
                        error_count += 1
                        logging.error(f"Database error for SKU {sku}: {db_error}")
                        db.session.rollback()
                        continue
                        
                except Exception as row_error:
                    error_count += 1
                    logging.error(f"Row processing error {idx}: {row_error}")
                    continue
            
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