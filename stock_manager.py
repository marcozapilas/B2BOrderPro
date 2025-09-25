"""
Stock Management System for B2B Platform
Handles Excel import and stock display logic
"""

import pandas as pd
import logging
from datetime import datetime
from typing import Dict, List, Optional, Tuple
from app import db
from models import Stock

class StockManager:
    """Comprehensive stock management for B2B platform"""
    
    @staticmethod
    def import_from_excel(file_path: str, admin_name: str = "System") -> Dict:
        """
        Import stock data from Excel file
        Expected columns: SKU, Stock (or variations)
        """
        try:
            # Read Excel file
            df = pd.read_excel(file_path)
            
            # Normalize column names - find SKU and stock columns
            df.columns = df.columns.str.strip().str.upper()
            
            # Find SKU column (multiple variations)
            sku_col = None
            for col in df.columns:
                if any(term in col.upper() for term in ['SKU', 'PRODUCT_CODE', 'CODE', 'ITEM']):
                    sku_col = col
                    break
            
            # Find stock column (multiple variations)
            stock_col = None
            for col in df.columns:
                if any(term in col.upper() for term in ['STOCK', 'QUANTITY', 'QTY', 'ADET', 'MIKTAR']):
                    stock_col = col
                    break
            
            if not sku_col or not stock_col:
                return {
                    'success': False,
                    'message': f'Required columns not found. Found: {list(df.columns)}. Need SKU and Stock columns.'
                }
            
            # Clean and process data
            df = df.dropna(subset=[sku_col, stock_col])
            df[sku_col] = df[sku_col].astype(str).str.strip()
            df[stock_col] = pd.to_numeric(df[stock_col], errors='coerce').fillna(0).astype(int)
            
            # Remove invalid SKUs
            df = df[df[sku_col] != '']
            df = df[df[sku_col] != 'nan']
            
            updated_count = 0
            new_count = 0
            errors = []
            
            # Process each row
            for idx, row in df.iterrows():
                try:
                    sku = str(row[sku_col]).strip()
                    quantity = int(row[stock_col])
                    
                    if not sku or sku.lower() in ['nan', 'none', '']:
                        continue
                    
                    # Find or create stock record with better error handling
                    try:
                        stock_record = Stock.query.filter_by(sku=sku).first()
                        
                        if stock_record:
                            stock_record.quantity = quantity
                            stock_record.updated_by = admin_name
                            stock_record.last_updated = datetime.utcnow()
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
                            
                    except Exception as db_error:
                        errors.append(f"Database error for SKU {sku}: {str(db_error)}")
                        continue
                    
                except Exception as e:
                    errors.append(f"Row {idx}: {str(e)}")
                    continue
            
            # Commit changes with error handling
            try:
                db.session.commit()
            except Exception as commit_error:
                db.session.rollback()
                logging.error(f"Database commit failed: {commit_error}")
                return {
                    'success': False,
                    'message': f'Database commit failed: {str(commit_error)}'
                }
            
            return {
                'success': True,
                'message': f'Stock import completed successfully!',
                'updated': updated_count,
                'new': new_count,
                'total_processed': updated_count + new_count,
                'errors': errors[:10]  # Limit errors shown
            }
            
        except Exception as e:
            db.session.rollback()
            logging.error(f"Stock import error: {e}")
            return {
                'success': False,
                'message': f'Import failed: {str(e)}'
            }
    
    @staticmethod
    def get_stock_for_sku(sku: str) -> Optional[Stock]:
        """Get stock record for a specific SKU"""
        return Stock.query.filter_by(sku=sku).first()
    
    @staticmethod
    def get_stock_display_info(sku: str) -> Dict:
        """Get stock display information for product cards with special last stocks logic"""
        stock = StockManager.get_stock_for_sku(sku)
        
        if not stock:
            return {
                'has_stock': True,  # Default to available if no stock record
                'display_text': '',
                'css_class': 'text-success',
                'quantity': 999  # Default high quantity
            }
        
        # Special display logic for 5-10 stock range
        if 5 <= stock.quantity <= 10:
            import logging
            stock_info = {
                'has_stock': True,
                'display_text': f'last {stock.quantity} stocks',
                'css_class': 'text-warning',
                'quantity': stock.quantity,
                'status': 'low_stock'
            }
            logging.info(f"DEBUG STOCK: SKU {sku} quantity {stock.quantity} -> {stock_info}")
            return stock_info
        
        # For products with more than 10 stock - don't show stock count
        elif stock.quantity > 10:
            return {
                'has_stock': True,
                'display_text': '',
                'css_class': 'text-success',
                'quantity': stock.quantity,
                'status': 'in_stock'
            }
        
        # For products with less than 5 stock (should not appear due to catalog filter)
        else:
            return {
                'has_stock': stock.quantity > 0,
                'display_text': stock.display_text if hasattr(stock, 'display_text') else 'Out of stock',
                'css_class': stock.css_class if hasattr(stock, 'css_class') else 'text-danger',
                'quantity': stock.quantity,
                'status': stock.stock_status if hasattr(stock, 'stock_status') else 'out_of_stock'
            }
    
    @staticmethod
    def update_stock(sku: str, quantity: int, admin_name: str = "System") -> bool:
        """Update stock for a single SKU"""
        try:
            stock = Stock.query.filter_by(sku=sku).first()
            
            if stock:
                stock.quantity = quantity
                stock.updated_by = admin_name
            else:
                stock = Stock()
                stock.sku = sku
                stock.quantity = quantity
                stock.updated_by = admin_name
                db.session.add(stock)
            
            db.session.commit()
            return True
            
        except Exception as e:
            db.session.rollback()
            logging.error(f"Stock update error for {sku}: {e}")
            return False
    
    @staticmethod
    def get_low_stock_products(threshold: int = 5) -> List[Stock]:
        """Get products with low stock"""
        return Stock.query.filter(Stock.quantity <= threshold, Stock.quantity > 0).all()
    
    @staticmethod
    def get_out_of_stock_products() -> List[Stock]:
        """Get products that are out of stock"""
        return Stock.query.filter_by(quantity=0).all()
    
    @staticmethod
    def get_stock_summary() -> Dict:
        """Get overall stock summary for admin dashboard"""
        try:
            total_products = Stock.query.count()
            in_stock = Stock.query.filter(Stock.quantity > 5).count()
            low_stock = Stock.query.filter(Stock.quantity <= 5, Stock.quantity > 0).count()
            out_of_stock = Stock.query.filter_by(quantity=0).count()
            
            return {
                'total_products': total_products,
                'in_stock': in_stock,
                'low_stock': low_stock,
                'out_of_stock': out_of_stock,
                'last_updated': Stock.query.order_by(Stock.last_updated.desc()).first()
            }
            
        except Exception as e:
            logging.error(f"Stock summary error: {e}")
            return {
                'total_products': 0,
                'in_stock': 0,
                'low_stock': 0,
                'out_of_stock': 0,
                'last_updated': None
            }