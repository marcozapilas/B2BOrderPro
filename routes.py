import os
import pandas as pd
import json
import logging
from datetime import datetime
from flask import render_template, request, session, redirect, url_for, flash, jsonify, send_file
from werkzeug.utils import secure_filename
from app import app
from utils import load_products, process_excel_file, calculate_cart_total, save_order
from admin_auth import admin_required, is_admin_logged_in, admin_login_route, admin_logout_route
import tempfile
from models import db, Product, Order, Customer, CatalogUpload
from sqlalchemy import func

# Configure upload folder
UPLOAD_FOLDER = 'data'
ALLOWED_EXTENSIONS = {'xlsx', 'xls'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@app.route('/')
def index():
    """Main product catalog page"""
    try:
        products = load_products()
        
        # Get filter and sort parameters
        category_filter = request.args.get('category', '')
        sheet_filter = request.args.get('sheet', '')
        search_query = request.args.get('search', '')
        sort_by = request.args.get('sort', '')
        
        # Apply filters
        filtered_products = products.copy()
        
        if category_filter:
            filtered_products = filtered_products[
                filtered_products['Category'].str.contains(category_filter, case=False, na=False)
            ]
        
        if sheet_filter:
            filtered_products = filtered_products[
                filtered_products['Sheet'] == sheet_filter
            ]
        
        if search_query:
            search_mask = (
                filtered_products['Product Name'].str.contains(search_query, case=False, na=False) |
                filtered_products['SKU'].str.contains(search_query, case=False, na=False)
            )
            filtered_products = filtered_products[search_mask]
        
        # Apply sorting
        if sort_by:
            if sort_by == 'price_asc':
                filtered_products = filtered_products.sort_values('Suggested Selling Price', ascending=True)
            elif sort_by == 'price_desc':
                filtered_products = filtered_products.sort_values('Suggested Selling Price', ascending=False)
            elif sort_by == 'markup_asc':
                filtered_products = filtered_products.sort_values('Markup Percentage', ascending=True)
            elif sort_by == 'markup_desc':
                filtered_products = filtered_products.sort_values('Markup Percentage', ascending=False)
            elif sort_by == 'name_asc':
                filtered_products = filtered_products.sort_values('Product Name', ascending=True)
            elif sort_by == 'name_desc':
                filtered_products = filtered_products.sort_values('Product Name', ascending=False)
        
        # Get unique categories and sheets for filters
        categories = sorted(products['Category'].dropna().unique())
        sheets = sorted(products['Sheet'].dropna().unique())
        
        # Convert to dict for template
        products_dict = filtered_products.to_dict('records')
        
        # Get cart count
        cart_count = sum(session.get('cart', {}).values())
        
        return render_template('index.html', 
                             products=products_dict,
                             categories=categories,
                             sheets=sheets,
                             current_category=category_filter,
                             current_sheet=sheet_filter,
                             current_search=search_query,
                             current_sort=sort_by,
                             cart_count=cart_count,
                             admin_logged_in=is_admin_logged_in())
    
    except Exception as e:
        logging.error(f"Error loading products: {e}")
        flash(f'Error loading products: {str(e)}', 'error')
        return render_template('index.html', products=[], categories=[], sheets=[], cart_count=0)

@app.route('/add_to_cart', methods=['POST'])
def add_to_cart():
    """Add product to cart"""
    try:
        sku = request.form.get('sku')
        quantity = int(request.form.get('quantity', 1))
        
        if not sku or quantity <= 0:
            flash('Invalid product or quantity', 'error')
            return redirect(url_for('index'))
        
        # Initialize cart if not exists
        if 'cart' not in session:
            session['cart'] = {}
        
        # Add to cart or update quantity
        if sku in session['cart']:
            session['cart'][sku] += quantity
        else:
            session['cart'][sku] = quantity
        
        session.modified = True
        flash(f'Added {quantity} item(s) to cart', 'success')
        
    except Exception as e:
        logging.error(f"Error adding to cart: {e}")
        flash('Error adding product to cart', 'error')
    
    return redirect(url_for('index'))

@app.route('/cart')
def cart():
    """Display cart contents"""
    try:
        products = load_products()
        cart_items = []
        cart_total = 0
        
        for sku, quantity in session.get('cart', {}).items():
            product = products[products['SKU'] == sku]
            if not product.empty:
                product_data = product.iloc[0]
                subtotal = product_data['Suggested Selling Price'] * quantity
                cart_items.append({
                    'sku': sku,
                    'product_name': product_data['Product Name'],
                    'price': product_data['Suggested Selling Price'],
                    'quantity': quantity,
                    'subtotal': subtotal,
                    'category': product_data['Category']
                })
                cart_total += subtotal
        
        return render_template('cart.html', cart_items=cart_items, cart_total=cart_total)
    
    except Exception as e:
        logging.error(f"Error loading cart: {e}")
        flash('Error loading cart', 'error')
        return render_template('cart.html', cart_items=[], cart_total=0)

@app.route('/update_cart', methods=['POST'])
def update_cart():
    """Update cart quantities"""
    try:
        sku = request.form.get('sku')
        action = request.form.get('action')
        
        if 'cart' not in session:
            session['cart'] = {}
        
        if action == 'increase':
            session['cart'][sku] = session['cart'].get(sku, 0) + 1
        elif action == 'decrease':
            if sku in session['cart'] and session['cart'][sku] > 1:
                session['cart'][sku] -= 1
            elif sku in session['cart']:
                del session['cart'][sku]
        elif action == 'remove':
            if sku in session['cart']:
                del session['cart'][sku]
        
        session.modified = True
        
    except Exception as e:
        logging.error(f"Error updating cart: {e}")
        flash('Error updating cart', 'error')
    
    return redirect(url_for('cart'))

@app.route('/checkout')
def checkout():
    """Display checkout form"""
    if not session.get('cart'):
        flash('Your cart is empty', 'warning')
        return redirect(url_for('index'))
    
    try:
        cart_total = calculate_cart_total()
        cart_count = sum(session.get('cart', {}).values())
        
        return render_template('order.html', cart_total=cart_total, cart_count=cart_count)
    
    except Exception as e:
        logging.error(f"Error loading checkout: {e}")
        flash('Error loading checkout page', 'error')
        return redirect(url_for('cart'))

@app.route('/submit_order', methods=['POST'])
def submit_order():
    """Process order submission"""
    try:
        if not session.get('cart'):
            flash('Your cart is empty', 'warning')
            return redirect(url_for('index'))
        
        # Get customer information
        customer_info = {
            'company_name': request.form.get('company_name'),
            'contact_person': request.form.get('contact_person'),
            'email': request.form.get('email'),
            'phone': request.form.get('phone', ''),
            'notes': request.form.get('notes', '')
        }
        
        # Validate required fields
        required_fields = ['company_name', 'contact_person', 'email']
        for field in required_fields:
            if not customer_info[field]:
                flash(f'{field.replace("_", " ").title()} is required', 'error')
                return redirect(url_for('checkout'))
        
        # Generate order
        order_id = save_order(customer_info, session['cart'])
        
        # Clear cart
        session['cart'] = {}
        session.modified = True
        
        flash('Order submitted successfully!', 'success')
        return redirect(url_for('order_confirmation', order_id=order_id))
    
    except Exception as e:
        logging.error(f"Error submitting order: {e}")
        flash('Error submitting order. Please try again.', 'error')
        return redirect(url_for('checkout'))

@app.route('/order_confirmation/<order_id>')
def order_confirmation(order_id):
    """Display order confirmation"""
    try:
        # Load order details from database
        order = Order.query.filter_by(order_id=order_id).first()
        if order:
            order_data = order.to_dict()
            return render_template('order_confirmation.html', order_data=order_data, order_id=order_id)
        else:
            flash('Order not found', 'error')
            return redirect(url_for('index'))
    
    except Exception as e:
        logging.error(f"Error loading order confirmation: {e}")
        flash('Error loading order confirmation', 'error')
        return redirect(url_for('index'))

@app.route('/upload_catalog', methods=['POST'])
def upload_catalog():
    """Upload new product catalog"""
    try:
        # Check if file was uploaded
        if 'file' not in request.files:
            flash('No file was selected for upload', 'error')
            return redirect(url_for('index'))
        
        file = request.files['file']
        if file.filename == '':
            flash('No file was selected for upload', 'error')
            return redirect(url_for('index'))
        
        # Validate file type
        if not file or not allowed_file(file.filename):
            flash('Invalid file type. Please upload an Excel file (.xlsx or .xls)', 'error')
            return redirect(url_for('index'))
        
        # Ensure upload directory exists
        os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
        
        # Save the uploaded file
        filename = secure_filename(file.filename)
        file_path = os.path.join(app.config['UPLOAD_FOLDER'], 'products.xlsx')
        file.save(file_path)
        
        logging.info(f"File saved to: {file_path}")
        
        # Test if file was saved correctly
        if not os.path.exists(file_path):
            flash('Error saving uploaded file', 'error')
            return redirect(url_for('index'))
        
        # Process the Excel file
        try:
            df = process_excel_file(file_path)
            if df is not None and len(df) > 0:
                flash(f'Product catalog updated successfully! Loaded {len(df)} products.', 'success')
                logging.info(f"Successfully processed {len(df)} products from uploaded file")
            else:
                flash('The uploaded file appears to be empty or has an invalid format', 'warning')
        except Exception as process_error:
            logging.error(f"Error processing Excel file: {process_error}")
            flash(f'Error processing Excel file: {str(process_error)}', 'error')
    
    except Exception as e:
        logging.error(f"Error uploading catalog: {e}")
        flash(f'Error uploading catalog: {str(e)}', 'error')
    
    return redirect(url_for('index'))

@app.route('/cart_count')
def cart_count():
    """Get current cart count for AJAX updates"""
    count = sum(session.get('cart', {}).values())
    return jsonify({'count': count})

@app.route('/admin')
def admin():
    """Admin panel with statistics and recent orders"""
    try:
        # Calculate statistics
        stats = {
            'total_products': Product.query.count(),
            'total_orders': Order.query.count(),
            'total_customers': Customer.query.count(),
            'total_value': db.session.query(func.sum(Order.total_value)).scalar() or 0
        }
        
        # Get recent orders (last 10)
        recent_orders = Order.query.order_by(Order.created_at.desc()).limit(10).all()
        
        # Get catalog upload history
        catalog_uploads = CatalogUpload.query.order_by(CatalogUpload.upload_date.desc()).limit(5).all()
        
        return render_template('admin.html', 
                             stats=stats, 
                             recent_orders=recent_orders,
                             catalog_uploads=catalog_uploads)
    
    except Exception as e:
        logging.error(f"Error loading admin panel: {e}")
        flash('Error loading admin panel', 'error')
        return redirect(url_for('index'))

@app.route('/admin/orders')
def admin_orders():
    """View all orders in admin panel"""
    try:
        orders = Order.query.order_by(Order.created_at.desc()).all()
        return render_template('admin_orders.html', orders=orders)
    
    except Exception as e:
        logging.error(f"Error loading orders: {e}")
        flash('Error loading orders', 'error')
        return redirect(url_for('admin'))
