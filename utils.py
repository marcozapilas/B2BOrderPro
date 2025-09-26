import os
import pandas as pd
import json
import logging
from datetime import datetime
from flask import session
from models import db, Product, Customer, Order, OrderItem, CatalogUpload

def load_products():
    """Load products from database"""
    try:
        products = Product.query.all()
        if not products:
            # Load sample data if database is empty
            load_sample_data()
            products = Product.query.all()
        
        # Convert to DataFrame for compatibility with existing code
        product_data = []
        for product in products:
            product_data.append({
                'SKU': product.sku,
                'Product Name': product.product_name,
                'Product Link': product.product_link or '',
                'Image URL': product.image_url or '',
                'Suggested Selling Price': float(product.suggested_selling_price),
                'Purchase Price': float(product.purchase_price) if product.purchase_price else 0.0,
                'Markup Percentage': float(product.markup_percentage) if product.markup_percentage else 0,
                'Category': product.category,
                'Sheet': product.sheet_name
            })
        
        return pd.DataFrame(product_data)
    except Exception as e:
        logging.error(f"Error loading products from database: {e}")
        # Fallback to sample data
        return get_sample_products()

def process_excel_file(file_path):
    """Process Excel file and save to database"""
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
            'Image Link': 'Image Link',
            'Suggested Selling Price': 'Suggested Selling Price',
            'Markup Percentage': 'Markup Percentage',
            'Category/Product Group': 'Category',
            'Stock quantity if available': 'Stock',
            'Brand': 'Brand',
            'Best Seller': 'Best Seller'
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
        combined_df['Image Link'] = combined_df['Image Link'].fillna('')
        combined_df['Suggested Selling Price'] = pd.to_numeric(combined_df['Suggested Selling Price'], errors='coerce').fillna(0)
        combined_df['Markup Percentage'] = pd.to_numeric(combined_df['Markup Percentage'], errors='coerce').fillna(0)
        combined_df['Stock'] = pd.to_numeric(combined_df['Stock'], errors='coerce').fillna(0)
        
        # Handle Brand column - if not present or empty, extract from Product Name
        if 'Brand' not in combined_df.columns:
            combined_df['Brand'] = combined_df['Product Name'].str.split(' ').str[0]
        else:
            combined_df['Brand'] = combined_df['Brand'].fillna(combined_df['Product Name'].str.split(' ').str[0])
        
        # Handle Best Seller column - if 'ok' then True, otherwise False
        if 'Best Seller' not in combined_df.columns:
            combined_df['Best Seller'] = False
        else:
            combined_df['Best Seller'] = combined_df['Best Seller'].fillna('').astype(str).str.lower().str.strip() == 'ok'
        
        # Save to database
        save_products_to_database(combined_df, file_path)
        
        return combined_df
        
    except Exception as e:
        logging.error(f"Error processing Excel file: {e}")
        raise e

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

def load_sample_data():
    """Load sample data into database"""
    try:
        # Clear existing products
        Product.query.delete()
        
        sample_data = [
            {
                'sku': 'HMD-001',
                'product_name': 'Premium Kitchen Towel Set',
                'product_link': '',
                'suggested_selling_price': 24.99,
                'markup_percentage': 45,
                'category': 'Kitchen Textiles',
                'stock_quantity': 150,
                'sheet_name': 'Textiles'
            },
            {
                'sku': 'HMD-002',
                'product_name': 'Ceramic Dinner Plate Set',
                'product_link': '',
                'suggested_selling_price': 89.99,
                'markup_percentage': 50,
                'category': 'Dinnerware',
                'stock_quantity': 75,
                'sheet_name': 'General Products'
            },
            {
                'sku': 'HMD-003',
                'product_name': 'Luxury Bath Towel Collection',
                'product_link': '',
                'suggested_selling_price': 45.99,
                'markup_percentage': 40,
                'category': 'Bathroom Textiles',
                'stock_quantity': 200,
                'sheet_name': 'Textiles'
            },
            {
                'sku': 'HMD-004',
                'product_name': 'Stainless Steel Cutlery Set',
                'product_link': '',
                'suggested_selling_price': 129.99,
                'markup_percentage': 55,
                'category': 'Cutlery',
                'stock_quantity': 50,
                'sheet_name': 'General Products'
            },
            {
                'sku': 'HMD-005',
                'product_name': 'Cotton Bed Sheet Set',
                'product_link': '',
                'suggested_selling_price': 69.99,
                'markup_percentage': 42,
                'category': 'Bedroom Textiles',
                'stock_quantity': 120,
                'sheet_name': 'Textiles'
            }
        ]
        
        for product_data in sample_data:
            product = Product(**product_data)
            db.session.add(product)
        
        db.session.commit()
        logging.info(f"Loaded {len(sample_data)} sample products into database")
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error loading sample data: {e}")
        raise

def save_products_to_database(df, filename):
    """Save products from DataFrame to database"""
    try:
        # Clear existing products safely (preserve order history)
        # First delete order items that reference products
        from models import OrderItem
        OrderItem.query.delete()
        
        # Then delete products
        Product.query.delete()
        
        products_count = 0
        for _, row in df.iterrows():
            product = Product(
                sku=str(row.get('SKU', 'NO-SKU')),
                product_name=str(row.get('Product Name', 'Unknown Product')),
                brand=str(row.get('Brand', '')),
                product_link=str(row.get('Product Link', '')),
                image_url=str(row.get('Image Link', '')),
                suggested_selling_price=float(row.get('Suggested Selling Price', 0)),
                markup_percentage=float(row.get('Markup Percentage', 0)),
                category=str(row.get('Category', 'Uncategorized')),
                stock_quantity=int(row.get('Stock', 0)),
                sheet_name=str(row.get('Sheet', 'Unknown')),
                is_best_seller=bool(row.get('Best Seller', False))
            )
            db.session.add(product)
            products_count += 1
        
        # Record the upload
        upload_record = CatalogUpload(
            filename=os.path.basename(filename),
            products_count=products_count
        )
        db.session.add(upload_record)
        
        db.session.commit()
        logging.info(f"Saved {products_count} products to database from {filename}")
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error saving products to database: {e}")
        raise

def process_simple_excel_file(file_path, catalog_id=None):
    """Process simple Excel template file and link products to catalog"""
    try:
        # Read Excel file
        df = pd.read_excel(file_path)
        
        # Validate required columns (markup is auto-calculated)
        required_columns = ['SKU ADI', 'SKU NO', 'Category', 'Link', 'Image Link', 'Selling Price', 'Purchase Price']
        missing_columns = [col for col in required_columns if col not in df.columns]
        
        if missing_columns:
            raise ValueError(f"Missing required columns: {', '.join(missing_columns)}")
        
        # Calculate markup percentage automatically
        df['Markup'] = ((df['Selling Price'] / df['Purchase Price']) - 1) * 100
        
        # Handle Brand column - if not present or empty, extract from Product Name
        if 'Brand' not in df.columns:
            df['Brand'] = df['SKU ADI'].str.split(' ').str[0]
        else:
            df['Brand'] = df['Brand'].fillna(df['SKU ADI'].str.split(' ').str[0])
        
        # Handle Best Seller column - if 'ok' then True, otherwise False
        if 'Best Seller' not in df.columns:
            df['Best Seller'] = False
        else:
            df['Best Seller'] = df['Best Seller'].fillna('').astype(str).str.lower().str.strip() == 'ok'
        
        # Clear existing products safely (preserve order history)
        # First delete order items that reference products
        from models import OrderItem
        OrderItem.query.delete()
        
        # Then delete products
        Product.query.delete()
        
        products_added = 0
        processed_skus = set()  # Track processed SKUs to avoid duplicates
        
        for _, row in df.iterrows():
            try:
                sku = str(row['SKU NO'])
                
                # Skip duplicate SKUs within the same file
                if sku in processed_skus:
                    logging.warning(f"Skipping duplicate SKU in file: {sku}")
                    continue
                    
                processed_skus.add(sku)
                
                # Create product
                product = Product(
                    sku=sku,
                    product_name=str(row['SKU ADI']),
                    brand=str(row['Brand']) if pd.notna(row['Brand']) else None,
                    product_link=str(row['Link']) if pd.notna(row['Link']) else None,
                    image_url=str(row['Image Link']) if pd.notna(row['Image Link']) else None,
                    suggested_selling_price=float(row['Selling Price']),
                    purchase_price=float(row['Purchase Price']),
                    markup_percentage=float(row['Markup']),
                    category=str(row['Category']) if pd.notna(row['Category']) else 'General',
                    stock_quantity=0,
                    sheet_name='General Products',
                    is_best_seller=bool(row['Best Seller']),
                    catalog_id=catalog_id  # Link to catalog
                )
                
                db.session.add(product)
                products_added += 1
                
            except Exception as e:
                logging.error(f"Error processing row: {e}")
                continue
        
        db.session.commit()
        return products_added
    
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error processing simple Excel file: {e}")
        raise e

def calculate_cart_total():
    """Calculate total cart value using purchase prices (buy prices)"""
    try:
        cart_data = session.get('cart', {})
        total = 0
        
        for sku, quantity in cart_data.items():
            product = Product.query.filter_by(sku=sku).first()
            if product:
                # Use purchase_price for customer calculations
                price = float(product.purchase_price) if product.purchase_price else 0.0
                total += price * quantity
        
        return total
    except Exception as e:
        logging.error(f"Error calculating cart total: {e}")
        return 0

def save_order(customer_info, cart_data):
    """Save order to database"""
    try:
        # Generate order ID
        order_id = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Create or get customer
        customer = Customer.query.filter_by(email=customer_info['email']).first()
        if not customer:
            customer = Customer(
                company_name=customer_info['company_name'],
                contact_person=customer_info['contact_person'],
                email=customer_info['email'],
                phone=customer_info.get('phone', '')
            )
            db.session.add(customer)
            db.session.flush()  # Get customer ID
        
        # Calculate total and create order items
        total_value = 0
        order_items_data = []
        
        for sku, quantity in cart_data.items():
            product = Product.query.filter_by(sku=sku).first()
            if product:
                # Use purchase_price for customer order calculations
                unit_price = float(product.purchase_price) if product.purchase_price else 0.0
                subtotal = unit_price * quantity
                order_items_data.append({
                    'product': product,
                    'quantity': quantity,
                    'unit_price': unit_price,
                    'subtotal': subtotal
                })
                total_value += subtotal
        
        # Create order
        order = Order(
            order_id=order_id,
            customer_id=customer.id,
            total_value=total_value,
            notes=customer_info.get('notes', ''),
            status='pending'
        )
        db.session.add(order)
        db.session.flush()  # Get order ID
        
        # Create order items
        for item_data in order_items_data:
            order_item = OrderItem(
                order_id=order.id,
                product_id=item_data['product'].id,
                quantity=item_data['quantity'],
                unit_price=item_data['unit_price'],
                subtotal=item_data['subtotal']
            )
            db.session.add(order_item)
        
        db.session.commit()
        logging.info(f"Order {order_id} saved successfully to database")
        return order_id
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error saving order: {e}")
        raise

def save_order_for_user(user, notes, cart_data):
    """Save order to database using authenticated user"""
    try:
        # Generate order ID
        order_id = datetime.now().strftime('%Y%m%d_%H%M%S')
        
        # Calculate total and create order items
        total_value = 0
        order_items_data = []
        
        for sku, quantity in cart_data.items():
            product = Product.query.filter_by(sku=sku).first()
            if product:
                # Use purchase_price for customer order calculations
                unit_price = float(product.purchase_price) if product.purchase_price else 0.0
                subtotal = unit_price * quantity
                order_items_data.append({
                    'product': product,
                    'quantity': quantity,
                    'unit_price': unit_price,
                    'subtotal': subtotal
                })
                total_value += subtotal
        
        # Final total is the cart total
        final_total = total_value
        
        # Create order
        order = Order(
            order_id=order_id,
            customer_id=user.id,
            total_value=final_total,  # Store the final amount after credit discount
            notes=notes,
            status='pending'
        )
        db.session.add(order)
        db.session.flush()  # Get order ID
        
        # Create order items
        for item_data in order_items_data:
            order_item = OrderItem(
                order_id=order.id,
                product_id=item_data['product'].id,
                quantity=item_data['quantity'],
                unit_price=item_data['unit_price'],
                subtotal=item_data['subtotal']
            )
            db.session.add(order_item)
        
        db.session.commit()
        
        # Send new order notification to admins
        try:
            from brevo_email_service import send_new_order_notification
            send_new_order_notification(order)
        except Exception as e:
            logging.error(f"Failed to send new order notification: {e}")
            # Don't fail order creation if email fails
        
        logging.info(f"Order {order_id} saved successfully for user {user.email}. "
                    f"Total: £{final_total:.2f}")
        return order_id
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error saving order for user: {e}")
        raise
