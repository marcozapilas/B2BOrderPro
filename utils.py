import os
import pandas as pd
import json
import logging
from datetime import datetime
from flask import session

def load_products():
    """Load products from Excel file or return sample data"""
    try:
        excel_path = 'data/products.xlsx'
        if os.path.exists(excel_path):
            return process_excel_file(excel_path)
        else:
            # Return sample data if no Excel file exists
            return get_sample_products()
    except Exception as e:
        logging.error(f"Error loading products: {e}")
        return get_sample_products()

def process_excel_file(file_path):
    """Process Excel file with General Products and Textiles sheets"""
    try:
        # Read both sheets
        general_df = pd.read_excel(file_path, sheet_name='General Products')
        textiles_df = pd.read_excel(file_path, sheet_name='Textiles')
        
        # Add sheet identifier
        general_df['Sheet'] = 'General Products'
        textiles_df['Sheet'] = 'Textiles'
        
        # Combine dataframes
        combined_df = pd.concat([general_df, textiles_df], ignore_index=True)
        
        # Clean and standardize column names
        combined_df.columns = combined_df.columns.str.strip()
        
        # Map column names to standard format
        column_mapping = {
            'SKU': 'SKU',
            'Product Name': 'Product Name',
            'Product Link/URL': 'Product Link',
            'Suggested Selling Price': 'Suggested Selling Price',
            'Markup Percentage': 'Markup Percentage',
            'Category/Product Group': 'Category',
            'Stock quantity if available': 'Stock'
        }
        
        # Rename columns if they exist
        for old_name, new_name in column_mapping.items():
            if old_name in combined_df.columns:
                combined_df.rename(columns={old_name: new_name}, inplace=True)
        
        # Remove sensitive columns
        sensitive_columns = ['Internal Purchase Cost', 'Internal Cost', 'Purchase Cost']
        for col in sensitive_columns:
            if col in combined_df.columns:
                combined_df.drop(columns=[col], inplace=True)
        
        # Fill missing values
        combined_df['Product Name'] = combined_df['Product Name'].fillna('Unknown Product')
        combined_df['SKU'] = combined_df['SKU'].fillna('NO-SKU')
        combined_df['Category'] = combined_df['Category'].fillna('Uncategorized')
        combined_df['Suggested Selling Price'] = pd.to_numeric(combined_df['Suggested Selling Price'], errors='coerce').fillna(0)
        combined_df['Markup Percentage'] = pd.to_numeric(combined_df['Markup Percentage'], errors='coerce').fillna(0)
        combined_df['Stock'] = pd.to_numeric(combined_df['Stock'], errors='coerce').fillna(0)
        
        return combined_df
        
    except Exception as e:
        logging.error(f"Error processing Excel file: {e}")
        return get_sample_products()

def get_sample_products():
    """Return sample product data for testing"""
    sample_data = [
        {
            'SKU': 'HMD-001',
            'Product Name': 'Premium Kitchen Towel Set',
            'Product Link': '',
            'Suggested Selling Price': 24.99,
            'Markup Percentage': 45,
            'Category': 'Kitchen Textiles',
            'Stock': 150,
            'Sheet': 'Textiles'
        },
        {
            'SKU': 'HMD-002',
            'Product Name': 'Ceramic Dinner Plate Set',
            'Product Link': '',
            'Suggested Selling Price': 89.99,
            'Markup Percentage': 50,
            'Category': 'Dinnerware',
            'Stock': 75,
            'Sheet': 'General Products'
        },
        {
            'SKU': 'HMD-003',
            'Product Name': 'Luxury Bath Towel Collection',
            'Product Link': '',
            'Suggested Selling Price': 45.99,
            'Markup Percentage': 40,
            'Category': 'Bathroom Textiles',
            'Stock': 200,
            'Sheet': 'Textiles'
        },
        {
            'SKU': 'HMD-004',
            'Product Name': 'Stainless Steel Cutlery Set',
            'Product Link': '',
            'Suggested Selling Price': 129.99,
            'Markup Percentage': 55,
            'Category': 'Cutlery',
            'Stock': 50,
            'Sheet': 'General Products'
        },
        {
            'SKU': 'HMD-005',
            'Product Name': 'Cotton Bed Sheet Set',
            'Product Link': '',
            'Suggested Selling Price': 69.99,
            'Markup Percentage': 42,
            'Category': 'Bedroom Textiles',
            'Stock': 120,
            'Sheet': 'Textiles'
        }
    ]
    
    return pd.DataFrame(sample_data)

def calculate_cart_total():
    """Calculate total cart value"""
    try:
        products = load_products()
        total = 0
        
        for sku, quantity in session.get('cart', {}).items():
            product = products[products['SKU'] == sku]
            if not product.empty:
                price = product.iloc[0]['Suggested Selling Price']
                total += price * quantity
        
        return total
    except Exception as e:
        logging.error(f"Error calculating cart total: {e}")
        return 0

def save_order(customer_info, cart_data):
    """Save order to JSON file"""
    try:
        # Create orders directory
        orders_dir = 'data/orders'
        os.makedirs(orders_dir, exist_ok=True)
        
        # Generate order ID
        order_id = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Load product details for cart items
        products = load_products()
        order_items = []
        total_value = 0
        
        for sku, quantity in cart_data.items():
            product = products[products['SKU'] == sku]
            if not product.empty:
                product_data = product.iloc[0]
                subtotal = product_data['Suggested Selling Price'] * quantity
                order_items.append({
                    'sku': sku,
                    'product_name': product_data['Product Name'],
                    'category': product_data['Category'],
                    'unit_price': float(product_data['Suggested Selling Price']),
                    'quantity': quantity,
                    'subtotal': float(subtotal)
                })
                total_value += subtotal
        
        # Create order data
        order_data = {
            'order_id': order_id,
            'timestamp': datetime.now().isoformat(),
            'customer_info': customer_info,
            'items': order_items,
            'total_value': float(total_value),
            'status': 'pending'
        }
        
        # Save to file
        order_file = os.path.join(orders_dir, f'order_{order_id}.json')
        with open(order_file, 'w') as f:
            json.dump(order_data, f, indent=2)
        
        logging.info(f"Order {order_id} saved successfully")
        return order_id
        
    except Exception as e:
        logging.error(f"Error saving order: {e}")
        raise
