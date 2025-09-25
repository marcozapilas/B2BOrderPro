#!/usr/bin/env python3

from app import app
from stock_manager import StockManager

# Test SKUs with 5-10 stock
test_skus = ["1000156953001", "1000157694001", "1000158719001", "1000010585001", "1000188285001"]

with app.app_context():
    print("Testing stock display logic...")
    
    for sku in test_skus:
        print(f"\n=== Testing SKU: {sku} ===")
        
        # Get raw stock
        stock = StockManager.get_stock_for_sku(sku)
        if stock:
            print(f"Raw stock quantity: {stock.quantity}")
        else:
            print("No stock record found")
            
        # Get display info
        display_info = StockManager.get_stock_display_info(sku)
        print(f"Display info: {display_info}")
        
        # Check logic
        if stock and 5 <= stock.quantity <= 10:
            expected_text = f"last {stock.quantity} stocks"
            print(f"Expected text: '{expected_text}'")
            print(f"Actual text: '{display_info.get('display_text', '')}'")
            print(f"Status: {display_info.get('status', '')}")
            print(f"CSS class: {display_info.get('css_class', '')}")