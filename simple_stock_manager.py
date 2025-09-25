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
            
            # Process in chunks to prevent memory/timeout issues
            chunk_size = 50  # Smaller chunks to prevent timeout
            total_rows = len(df)
            logging.info(f"Processing {total_rows} rows in chunks of {chunk_size}")
            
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
            
            # Get all existing SKUs once at the beginning for global tracking
            all_existing_skus = set()
            try:
                existing_stock_records = db.session.query(Stock.sku).all()
                all_existing_skus = {sku[0] for sku in existing_stock_records}
                logging.info(f"Found {len(all_existing_skus)} existing SKUs in database")
            except Exception as e:
                logging.warning(f"Could not load existing SKUs: {e}")
            
            # Process data in chunks to prevent timeout
            updated_count = 0
            new_count = 0
            error_count = 0
            processed_count = 0
            processed_skus = set()  # Track SKUs processed in this session
            
            # Process dataframe in chunks
            for chunk_start in range(0, total_rows, chunk_size):
                chunk_end = min(chunk_start + chunk_size, total_rows)
                chunk_df = df.iloc[chunk_start:chunk_end]
                
                logging.info(f"Processing chunk {chunk_start+1}-{chunk_end} of {total_rows}")
                
                # Prepare data for this chunk
                stock_updates = []
                
                for idx, row in chunk_df.iterrows():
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
                
                # Process this chunk
                if stock_updates:
                    try:
                        # Separate updates and new inserts using global tracking
                        updates = []
                        new_records = []
                        
                        for stock_data in stock_updates:
                            sku = stock_data['sku']
                            
                            # Skip if already processed in this session (avoid duplicates)
                            if sku in processed_skus:
                                logging.warning(f"Skipping duplicate SKU in file: {sku}")
                                continue
                            
                            # Check if exists in database or was added in previous chunks
                            if sku in all_existing_skus:
                                updates.append(stock_data)
                                updated_count += 1
                            else:
                                new_records.append(Stock(**stock_data))
                                new_count += 1
                                all_existing_skus.add(sku)  # Add to global tracking
                            
                            processed_skus.add(sku)  # Mark as processed
                        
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
                        
                        processed_count += len(stock_updates)
                        db.session.commit()
                        logging.info(f"Chunk processed: {len(stock_updates)} records (Total so far: {processed_count})")
                    
                    except Exception as chunk_error:
                        db.session.rollback()
                        logging.error(f"Chunk processing failed: {chunk_error}")
                        error_count += len(stock_updates)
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