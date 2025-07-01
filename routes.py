import os
import pandas as pd
import json
import logging
import time
from datetime import datetime
from flask import render_template, request, session, redirect, url_for, flash, jsonify, send_file
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from app import app
from utils import load_products, process_excel_file, calculate_cart_total, save_order, save_order_for_user
from karaca_image_scraper import scrape_images_for_all_products, get_image_scraping_status
from admin_auth import admin_required, is_admin_logged_in, admin_login_route, admin_logout_route
import tempfile
from models import db, Product, Order, Customer, CatalogUpload, OrderStatusHistory, OrderItem, ReturnRequest, ReturnItem, ReturnStatusHistory
from sqlalchemy import func

# Configure upload folder
UPLOAD_FOLDER = 'data'
ALLOWED_EXTENSIONS = {'xlsx', 'xls'}
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def admin_required_check():
    """Check if current user is admin, redirect if not"""
    if not current_user.is_authenticated or not current_user.is_admin:
        flash('Admin access required', 'error')
        return redirect(url_for('login'))
    return None

@app.route('/')
@login_required
def index():
    """Main product catalog page with pagination"""
    try:
        # Get filter and pagination parameters
        category_filter = request.args.get('category', '')
        sheet_filter = request.args.get('sheet', '')
        type_filter = request.args.get('type', '')
        search_query = request.args.get('search', '')
        sort_by = request.args.get('sort', 'name')
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 30, type=int)
        
        # Validate per_page options
        if per_page not in [20, 30, 40, 50]:
            per_page = 30
        
        # Build database query
        query = Product.query
        
        # Apply filters
        if category_filter:
            query = query.filter(Product.category.ilike(f'%{category_filter}%'))
        
        if sheet_filter:
            query = query.filter(Product.sheet_name == sheet_filter)
            
        # Handle type filter (Best Sellers or Product Groups)
        if type_filter:
            if type_filter == 'best_seller':
                query = query.filter(Product.is_best_seller == True)
            else:
                # Handle product group types (General Products, Textiles)
                query = query.filter(Product.sheet_name == type_filter)
        
        if search_query:
            search_filter = (
                Product.product_name.ilike(f'%{search_query}%') |
                Product.sku.ilike(f'%{search_query}%')
            )
            query = query.filter(search_filter)
        
        # Apply sorting
        if sort_by == 'price':
            query = query.order_by(Product.suggested_selling_price.asc())
        elif sort_by == 'price_desc':
            query = query.order_by(Product.suggested_selling_price.desc())
        elif sort_by == 'markup':
            query = query.order_by(Product.markup_percentage.asc())
        elif sort_by == 'markup_desc':
            query = query.order_by(Product.markup_percentage.desc())
        elif sort_by == 'name_desc':
            query = query.order_by(Product.product_name.desc())
        else:  # sort by name (default)
            query = query.order_by(Product.product_name.asc())
        
        # Apply pagination
        pagination = query.paginate(
            page=page, 
            per_page=per_page, 
            error_out=False
        )
        products = pagination.items
        
        # Get unique categories and sheets for filters
        categories = db.session.query(Product.category).distinct().order_by(Product.category).all()
        categories = [cat[0] for cat in categories if cat[0]]
        
        sheets = db.session.query(Product.sheet_name).distinct().order_by(Product.sheet_name).all()
        sheets = [sheet[0] for sheet in sheets if sheet[0]]
        
        # Get cart count
        cart_count = sum(session.get('cart', {}).values())
        
        return render_template('new-index.html', 
                             products=products, 
                             pagination=pagination,
                             categories=categories,
                             sheets=sheets,
                             current_category=category_filter,
                             current_sheet=sheet_filter,
                             current_type=type_filter,
                             current_search=search_query,
                             current_sort=sort_by,
                             current_per_page=per_page,
                             cart_count=cart_count,
                             admin_logged_in=is_admin_logged_in())
        
    except Exception as e:
        logging.error(f"Error loading products: {e}")
        # Fallback to simple product display
        products = Product.query.limit(30).all()
        cart_count = sum(session.get('cart', {}).values())
        return render_template('new-index.html', 
                             products=products, 
                             pagination=None,
                             categories=[], 
                             sheets=[],
                             current_category='',
                             current_sheet='',
                             current_search='',
                             current_sort='name',
                             current_order='asc',
                             current_per_page=30,
                             cart_count=cart_count,
                             admin_logged_in=is_admin_logged_in())

@app.route('/add_to_cart', methods=['POST'])
@login_required
def add_to_cart():
    """Add product to cart"""
    try:
        sku = request.form.get('sku')
        quantity = int(request.form.get('quantity', 1))
        
        if not sku or quantity <= 0:
            return jsonify({'success': False, 'message': 'Invalid product or quantity'})
        
        # Initialize cart if not exists
        if 'cart' not in session:
            session['cart'] = {}
        
        # Add to cart or update quantity
        if sku in session['cart']:
            session['cart'][sku] += quantity
        else:
            session['cart'][sku] = quantity
        
        session.modified = True
        cart_count = sum(session['cart'].values())
        
        return jsonify({
            'success': True, 
            'message': f'Added {quantity} item(s) to cart',
            'cart_count': cart_count
        })
        
    except Exception as e:
        logging.error(f"Error adding to cart: {e}")
        return jsonify({'success': False, 'message': 'Error adding product to cart'})

@app.route('/cart')
@login_required
def cart():
    """Display cart contents"""
    try:
        cart_data = session.get('cart', {})
        cart_items = []
        total = 0
        
        for sku, quantity in cart_data.items():
            product = Product.query.filter_by(sku=sku).first()
            if product:
                item = {
                    'sku': sku,
                    'name': product.product_name,
                    'price': float(product.suggested_selling_price),
                    'quantity': quantity,
                    'subtotal': float(product.suggested_selling_price) * quantity
                }
                cart_items.append(item)
                total += item['subtotal']
        
        return render_template('cart.html', cart_items=cart_items, total=total)
    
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
@login_required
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
@login_required
def submit_order():
    """Process order submission"""
    try:
        if not session.get('cart'):
            flash('Your cart is empty', 'warning')
            return redirect(url_for('index'))
        
        # Get order notes
        notes = request.form.get('notes', '')
        
        # Get return credit usage data
        return_credit_used = request.form.get('return_credit_used', '0') == '1'
        return_credit_amount = float(request.form.get('return_credit_amount', '0'))
        
        # Validate return credit amount
        if return_credit_used and return_credit_amount > 0:
            if return_credit_amount > current_user.return_credit_balance:
                flash('Insufficient return credits available', 'error')
                return redirect(url_for('checkout'))
        
        # Generate order with current user info and return credit data
        order_id = save_order_for_user(current_user, notes, session['cart'], 
                                       return_credit_used=return_credit_used,
                                       return_credit_amount=return_credit_amount)
        
        # Clear cart
        session['cart'] = {}
        session.modified = True
        
        if return_credit_used and return_credit_amount > 0:
            flash(f'Order submitted successfully! £{return_credit_amount:.2f} return credits applied.', 'success')
        else:
            flash('Order submitted successfully!', 'success')
        return redirect(url_for('order_confirmation', order_id=order_id))
    
    except Exception as e:
        logging.error(f"Error submitting order: {e}")
        flash('Error submitting order. Please try again.', 'error')
        return redirect(url_for('checkout'))

@app.route('/order_confirmation/<order_id>')
@login_required
def order_confirmation(order_id):
    """Display order confirmation"""
    try:
        # Load order details from database - ensure user can only see their own orders
        order = Order.query.filter_by(order_id=order_id, customer_id=current_user.id).first()
        if order:
            order_data = order.to_dict()
            return render_template('customer/order_confirmation.html', order_data=order_data, order_id=order_id)
        else:
            flash('Order not found', 'error')
            return redirect(url_for('customer_dashboard'))
    
    except Exception as e:
        logging.error(f"Error loading order confirmation: {e}")
        flash('Error loading order confirmation', 'error')
        return redirect(url_for('customer_dashboard'))



# Admin Routes
@app.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    """Admin login page - redirects to main login"""
    return redirect(url_for('login'))

@app.route('/admin/logout')
def admin_logout():
    """Admin logout"""
    return admin_logout_route()

@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    """Admin dashboard"""
    admin_check = admin_required_check()
    if admin_check:
        return admin_check
    try:
        # Statistics
        total_products = Product.query.count()
        total_orders = Order.query.count()
        total_customers = Customer.query.count()
        
        # Product statistics
        products_with_images = Product.query.filter(Product.image_url.isnot(None)).filter(Product.image_url != '').count()
        products_with_prices = Product.query.filter(Product.purchase_price > 0).count()
        unique_categories = Product.query.with_entities(Product.category).distinct().count()
        
        # Recent orders (limit 5)
        recent_orders = Order.query.order_by(Order.created_at.desc()).limit(5).all()
        
        # Upload history
        uploads = CatalogUpload.query.order_by(CatalogUpload.upload_date.desc()).all()
        
        return render_template('admin_dashboard.html',
                             total_products=total_products,
                             total_orders=total_orders,
                             total_customers=total_customers,
                             products_with_images=products_with_images,
                             products_with_prices=products_with_prices,
                             unique_categories=unique_categories,
                             recent_orders=recent_orders,
                             uploads=uploads)
    except Exception as e:
        logging.error(f"Error in admin dashboard: {e}")
        flash('Error loading dashboard', 'error')
        return redirect(url_for('index'))

@app.route('/admin/upload_catalog', methods=['POST'])
@login_required
def admin_upload_catalog():
    """Admin upload catalog"""
    admin_check = admin_required_check()
    if admin_check:
        return admin_check
    if 'file' not in request.files:
        flash('No file selected', 'error')
        return redirect(url_for('admin_dashboard'))
    
    file = request.files['file']
    if file.filename == '':
        flash('No file selected', 'error')
        return redirect(url_for('admin_dashboard'))
    
    if file and file.filename and allowed_file(file.filename):
        try:
            filename = secure_filename(file.filename)
            file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
            file.save(file_path)
            
            # Process the Excel file with simple template
            from utils import process_simple_excel_file
            products_count = process_simple_excel_file(file_path)
            
            # Save upload record
            upload_record = CatalogUpload(
                filename=filename,
                products_count=products_count
            )
            db.session.add(upload_record)
            db.session.commit()
            
            flash(f'Catalog uploaded successfully! {products_count} products processed.', 'success')
            
        except Exception as e:
            logging.error(f"Error processing file: {e}")
            flash(f'Error processing file: {str(e)}', 'error')
    else:
        flash('Invalid file type. Please upload Excel files only.', 'error')
    
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/download_template')
@login_required
def admin_download_template():
    """Download Excel template"""
    try:
        # Create simple template without markup (auto-calculated)
        template_data = {
            'SKU ADI': ['Example Product 1', 'Example Product 2'],
            'SKU NO': ['SKU001', 'SKU002'],
            'Category': ['Kitchen', 'Dining'],
            'Link': ['https://example.com/product1', 'https://example.com/product2'],
            'Selling Price': [29.99, 39.99],
            'Purchase Price': [19.99, 29.99]
        }
        
        df = pd.DataFrame(template_data)
        
        # Create temporary file
        with tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx') as tmp:
            df.to_excel(tmp.name, index=False)
            tmp_path = tmp.name
        
        return send_file(tmp_path, 
                        as_attachment=True, 
                        download_name='catalog_template.xlsx',
                        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    
    except Exception as e:
        logging.error(f"Error creating template: {e}")
        flash('Error creating template', 'error')
        return redirect(url_for('admin_dashboard'))

@app.route('/admin/orders')
@login_required
def admin_orders():
    """View all orders"""
    try:
        orders = Order.query.order_by(Order.created_at.desc()).all()
        return render_template('admin_orders.html', orders=orders)
    except Exception as e:
        logging.error(f"Error loading orders: {e}")
        flash('Error loading orders', 'error')
        return redirect(url_for('admin_dashboard'))

@app.route('/admin/customers')
@login_required
def admin_customers():
    """View all customers"""
    try:
        customers = Customer.query.order_by(Customer.created_at.desc().nulls_last()).all()
        
        # Calculate statistics
        total_customers = len(customers)
        active_customers = len([c for c in customers if c.is_active])
        customers_with_orders = len([c for c in customers if Order.query.filter_by(customer_id=c.id).count() > 0])
        admin_customers = len([c for c in customers if c.is_admin])
        
        return render_template('admin_customers.html', 
                             customers=customers,
                             total_customers=total_customers,
                             active_customers=active_customers,
                             customers_with_orders=customers_with_orders,
                             admin_customers=admin_customers)
    except Exception as e:
        logging.error(f"Error loading admin customers: {e}")
        flash('Error loading customers', 'error')
        return redirect(url_for('admin_dashboard'))

@app.route('/admin/order/<order_id>/details')
@login_required
def admin_order_details(order_id):
    """Get order details for modal"""
    try:
        order = Order.query.filter_by(order_id=order_id).first()
        if not order:
            return jsonify({'success': False, 'message': 'Order not found'})
        
        html = f"""
        <div class="order-details">
            <div class="row mb-3">
                <div class="col-md-6">
                    <h6>Order Information</h6>
                    <p><strong>Order ID:</strong> {order.order_id}</p>
                    <p><strong>Date:</strong> {order.created_at.strftime('%Y-%m-%d %H:%M')}</p>
                    <p><strong>Status:</strong> 
                        <span class="badge bg-{'success' if order.status == 'confirmed' else 'warning'}">{order.status.title()}</span>
                    </p>
                    <p><strong>Total:</strong> £{order.total_value:.2f}</p>
                </div>
                <div class="col-md-6">
                    <h6>Customer Information</h6>
                    <p><strong>Company:</strong> {order.customer.company_name}</p>
                    <p><strong>Contact:</strong> {order.customer.contact_person}</p>
                    <p><strong>Email:</strong> {order.customer.email}</p>
                    <p><strong>Phone:</strong> {order.customer.phone or 'N/A'}</p>
                </div>
            </div>
            
            {'<div class="mb-3"><h6>Notes</h6><p>' + order.notes + '</p></div>' if order.notes else ''}
            
            <h6>Order Items</h6>
            <div class="table-responsive">
                <table class="table table-sm">
                    <thead>
                        <tr>
                            <th>Product</th>
                            <th>SKU</th>
                            <th>Quantity</th>
                            <th>Unit Price</th>
                            <th>Subtotal</th>
                        </tr>
                    </thead>
                    <tbody>
        """
        
        for item in order.order_items:
            html += f"""
                        <tr>
                            <td>{item.product.product_name}</td>
                            <td>{item.product.sku}</td>
                            <td>{item.quantity}</td>
                            <td>£{item.unit_price:.2f}</td>
                            <td>£{item.subtotal:.2f}</td>
                        </tr>
            """
        
        html += """
                    </tbody>
                </table>
            </div>
        </div>
        """
        
        return jsonify({'success': True, 'html': html})
    except Exception as e:
        logging.error(f"Error loading order details: {e}")
        return jsonify({'success': False, 'message': 'Error loading order details'})

@app.route('/admin/customer/<int:customer_id>/details')
@login_required
def admin_customer_details(customer_id):
    """Get customer details for modal"""
    try:
        customer = Customer.query.get(customer_id)
        if not customer:
            return jsonify({'success': False, 'message': 'Customer not found'})
        
        customer_orders = Order.query.filter_by(customer_id=customer.id).all()
        total_orders = len(customer_orders)
        total_spent = sum(order.total_value for order in customer_orders)
        
        html = f"""
        <div class="customer-details">
            <div class="row">
                <div class="col-md-6">
                    <h6>Personal Information</h6>
                    <p><strong>Full Name:</strong> {customer.contact_person}</p>
                    <p><strong>Email:</strong> {customer.email}</p>
                    <p><strong>Phone:</strong> {customer.phone or 'Not provided'}</p>
                    <p><strong>Status:</strong> 
                        <span class="badge bg-{'success' if customer.is_active else 'danger'}">
                            {'Active' if customer.is_active else 'Inactive'}
                        </span>
                    </p>
                </div>
                <div class="col-md-6">
                    <h6>Company Information</h6>
                    <p><strong>Company:</strong> {customer.company_name}</p>
                    <p><strong>Account Type:</strong> 
                        <span class="badge bg-{'warning' if customer.is_admin else 'primary'}">
                            {'Administrator' if customer.is_admin else 'B2B Customer'}
                        </span>
                    </p>
                    <p><strong>Member Since:</strong> {customer.created_at.strftime('%B %Y') if customer.created_at else 'Unknown'}</p>
                </div>
            </div>
            
            <div class="row mt-3">
                <div class="col-md-12">
                    <h6>Order Statistics</h6>
                    <div class="row">
                        <div class="col-md-4">
                            <div class="card bg-primary text-white">
                                <div class="card-body text-center">
                                    <h4>{total_orders}</h4>
                                    <small>Total Orders</small>
                                </div>
                            </div>
                        </div>
                        <div class="col-md-4">
                            <div class="card bg-success text-white">
                                <div class="card-body text-center">
                                    <h4>£{total_spent:.2f}</h4>
                                    <small>Total Spent</small>
                                </div>
                            </div>
                        </div>
                        <div class="col-md-4">
                            <div class="card bg-info text-white">
                                <div class="card-body text-center">
                                    <h4>£{(total_spent / total_orders) if total_orders > 0 else 0:.2f}</h4>
                                    <small>Average Order</small>
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
        </div>
        """
        
        return jsonify({'success': True, 'html': html})
    except Exception as e:
        logging.error(f"Error loading customer details: {e}")
        return jsonify({'success': False, 'message': 'Error loading customer details'})

@app.route('/admin/customer/<int:customer_id>/orders')
@login_required
def admin_customer_orders(customer_id):
    """Get customer orders for modal"""
    try:
        customer = Customer.query.get(customer_id)
        if not customer:
            return jsonify({'success': False, 'message': 'Customer not found'})
        
        orders = Order.query.filter_by(customer_id=customer.id).order_by(Order.created_at.desc()).all()
        
        html = f"""
        <div class="customer-orders">
            <div class="d-flex justify-content-between align-items-center mb-3">
                <div>
                    <h6 class="mb-1">{customer.company_name} - Order History</h6>
                    <p class="text-muted mb-0">{customer.contact_person} ({customer.email})</p>
                </div>
                <div class="d-flex gap-2">
                    <input type="text" id="customerOrderSearch" class="form-control form-control-sm" placeholder="Search Order ID..." style="width: 200px;">
                    <button class="btn btn-outline-secondary btn-sm" onclick="clearCustomerOrderSearch()">
                        <i class="fas fa-times"></i>
                    </button>
                </div>
            </div>
            
            <div class="table-responsive">
                <table class="table table-hover" id="customerOrdersTable">
                    <thead class="table-light">
                        <tr>
                            <th class="sortable-customer-order" data-column="order_id" style="cursor: pointer;">
                                Order ID <i class="fas fa-sort text-muted"></i>
                            </th>
                            <th class="sortable-customer-order" data-column="date" style="cursor: pointer;">
                                Date <i class="fas fa-sort text-muted"></i>
                            </th>
                            <th class="sortable-customer-order" data-column="items" style="cursor: pointer;">
                                Items <i class="fas fa-sort text-muted"></i>
                            </th>
                            <th class="sortable-customer-order" data-column="total" style="cursor: pointer;">
                                Total <i class="fas fa-sort text-muted"></i>
                            </th>
                            <th>Status</th>
                        </tr>
                    </thead>
                    <tbody>
        """
        
        for order in orders:
            status_color = 'success' if order.status == 'confirmed' else 'warning' if order.status == 'pending' else 'info'
            html += f"""
                        <tr>
                            <td>
                                <a href="javascript:void(0)" onclick="viewOrderDetailsFromCustomer('{order.order_id}')" class="order-id-link">
                                    <strong>{order.order_id}</strong>
                                </a>
                            </td>
                            <td>{order.created_at.strftime('%Y-%m-%d %H:%M')}</td>
                            <td>{len(order.order_items)} items</td>
                            <td><strong>£{order.total_value:.2f}</strong></td>
                            <td><span class="badge bg-{status_color}">{order.status.title()}</span></td>
                        </tr>
            """
        
        if not orders:
            html += '<tr><td colspan="5" class="text-center text-muted">No orders found</td></tr>'
        
        html += """
                    </tbody>
                </table>
            </div>
        </div>
        """
        
        return jsonify({'success': True, 'html': html})
    except Exception as e:
        logging.error(f"Error loading customer orders: {e}")
        return jsonify({'success': False, 'message': 'Error loading customer orders'})

@app.route('/admin/order/<order_id>/export-excel')
@login_required
def export_order_to_excel(order_id):
    """Export order details to Excel file"""
    try:
        from io import BytesIO
        import pandas as pd
        from flask import send_file
        
        order = Order.query.filter_by(order_id=order_id).first()
        if not order:
            return jsonify({'success': False, 'message': 'Order not found'}), 404
        
        # Create order summary data
        order_summary = {
            'Order Information': [
                ['Order ID', order.order_id],
                ['Date', order.created_at.strftime('%Y-%m-%d %H:%M')],
                ['Status', order.status.title()],
                ['Total Value', f'£{order.total_value:.2f}'],
                ['', ''],
                ['Customer Information', ''],
                ['Company', order.customer.company_name],
                ['Contact Person', order.customer.contact_person],
                ['Email', order.customer.email],
                ['Phone', order.customer.phone or 'N/A'],
            ]
        }
        
        # Create order items data
        order_items_data = []
        for item in order.order_items:
            order_items_data.append({
                'Product Name': item.product.product_name,
                'SKU': item.product.sku,
                'Category': item.product.category,
                'Quantity': item.quantity,
                'Unit Price (£)': float(item.unit_price),
                'Subtotal (£)': float(item.subtotal)
            })
        
        # Create Excel file in memory
        output = BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            # Order Summary sheet
            summary_df = pd.DataFrame(order_summary)
            summary_df.to_excel(writer, sheet_name='Order Summary', index=False, header=False)
            
            # Order Items sheet
            items_df = pd.DataFrame(order_items_data)
            items_df.to_excel(writer, sheet_name='Order Items', index=False)
            
            # Format the worksheets
            from openpyxl.styles import Font
            workbook = writer.book
            bold_font = Font(bold=True)
            
            # Format Order Summary sheet
            summary_ws = workbook['Order Summary']
            for row in summary_ws.iter_rows():
                for cell in row:
                    if cell.value and 'Information' in str(cell.value):
                        cell.font = bold_font
            
            # Format Order Items sheet
            items_ws = workbook['Order Items']
            for cell in items_ws[1]:  # Header row
                cell.font = bold_font
                
            # Auto-adjust column widths
            for ws in [summary_ws, items_ws]:
                for column in ws.columns:
                    max_length = 0
                    column_letter = column[0].column_letter
                    for cell in column:
                        try:
                            if len(str(cell.value)) > max_length:
                                max_length = len(str(cell.value))
                        except:
                            pass
                    adjusted_width = min(max_length + 2, 50)
                    ws.column_dimensions[column_letter].width = adjusted_width
        
        output.seek(0)
        
        return send_file(
            output,
            as_attachment=True,
            download_name=f'order_{order_id}.xlsx',
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )
        
    except Exception as e:
        logging.error(f"Error exporting order to Excel: {e}")
        return jsonify({'success': False, 'message': 'Error exporting order'}), 500

@app.route('/admin/delete-upload/<int:upload_id>', methods=['DELETE'])
@login_required
def delete_upload(upload_id):
    """Delete a specific upload and its associated products"""
    try:
        upload = CatalogUpload.query.get_or_404(upload_id)
        
        # Get products from this upload (we need to track this better in future)
        # For now, we'll delete products by filename pattern or date range
        upload_date = upload.upload_date
        
        # Delete products uploaded around the same time (within 1 hour)
        from datetime import timedelta
        start_time = upload_date - timedelta(hours=1)
        end_time = upload_date + timedelta(hours=1)
        
        products_deleted = Product.query.filter(
            Product.created_at.between(start_time, end_time)
        ).delete()
        
        # Delete the upload record
        db.session.delete(upload)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Deleted upload and {products_deleted} products'
        })
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error deleting upload: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/delete-all-products', methods=['DELETE'])
@login_required
def delete_all_products():
    """Delete all products and upload records"""
    try:
        # Delete all products
        products_count = Product.query.count()
        Product.query.delete()
        
        # Delete all upload records
        CatalogUpload.query.delete()
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Deleted all {products_count} products and upload records'
        })
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error deleting all products: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/products')
@login_required
def admin_products():
    """Admin product management page"""
    try:
        # Get all products
        products = Product.query.order_by(Product.category, Product.product_name).all()
        
        # Get unique categories
        categories = Product.query.with_entities(Product.category).distinct().order_by(Product.category).all()
        categories = [cat[0] for cat in categories]
        
        # Calculate statistics
        total_products = len(products)
        avg_markup = sum(p.markup_percentage for p in products) / total_products if total_products > 0 else 0
        
        return render_template('admin_products.html',
                             products=products,
                             categories=categories,
                             total_products=total_products,
                             avg_markup=f"{avg_markup:.1f}")
    except Exception as e:
        logging.error(f"Error in admin products: {e}")
        flash('Error loading products', 'error')
        return redirect(url_for('admin_dashboard'))

@app.route('/admin/add_product', methods=['POST'])
@login_required
def admin_add_product():
    """Add a new product manually"""
    try:
        # Get form data
        product_name = request.form.get('product_name')
        sku = request.form.get('sku')
        category = request.form.get('category')
        sheet_name = request.form.get('sheet_name')
        selling_price = float(request.form.get('selling_price', 0))
        purchase_price = float(request.form.get('purchase_price', 0)) if request.form.get('purchase_price') else None
        stock_quantity = int(request.form.get('stock_quantity', 0))
        product_link = request.form.get('product_link')
        is_best_seller = bool(request.form.get('is_best_seller'))
        
        # Validate required fields
        if not all([product_name, sku, category, sheet_name, selling_price]):
            flash('Please fill in all required fields', 'error')
            return redirect(url_for('admin_products'))
        
        # Check if SKU already exists
        existing_product = Product.query.filter_by(sku=sku).first()
        if existing_product:
            flash(f'Product with SKU "{sku}" already exists', 'error')
            return redirect(url_for('admin_products'))
        
        # Calculate markup percentage
        markup_percentage = None
        if purchase_price and purchase_price > 0:
            markup_percentage = ((selling_price / purchase_price) - 1) * 100
        
        # Create new product
        new_product = Product()
        new_product.sku = sku
        new_product.product_name = product_name
        new_product.category = category
        new_product.sheet_name = sheet_name
        new_product.suggested_selling_price = selling_price
        new_product.purchase_price = purchase_price
        new_product.markup_percentage = markup_percentage
        new_product.stock_quantity = stock_quantity
        new_product.product_link = product_link
        new_product.is_best_seller = is_best_seller
        
        db.session.add(new_product)
        db.session.commit()
        
        flash(f'Product "{product_name}" added successfully!', 'success')
        
        # If product link provided, try to scrape image
        if product_link:
            try:
                from image_scraper import ImageScraper
                scraper = ImageScraper()
                image_url = scraper.scrape_product_image(product_link)
                if image_url:
                    new_product.image_url = image_url
                    db.session.commit()
                    flash('Product image scraped successfully!', 'success')
            except Exception as img_error:
                logging.warning(f"Could not scrape image for new product: {img_error}")
        
        return redirect(url_for('admin_products'))
        
    except ValueError as e:
        flash('Invalid price values. Please enter valid numbers.', 'error')
        return redirect(url_for('admin_products'))
    except Exception as e:
        logging.error(f"Error adding product: {e}")
        flash('Error adding product. Please try again.', 'error')
        return redirect(url_for('admin_products'))

@app.route('/admin/update-product/<int:product_id>', methods=['POST'])
@login_required
def update_product(product_id):
    """Update a single product's prices"""
    try:
        product = Product.query.get_or_404(product_id)
        data = request.get_json()
        
        selling_price = float(data.get('selling_price', 0))
        purchase_price = float(data.get('purchase_price', 0))
        
        if purchase_price <= 0:
            return jsonify({'success': False, 'error': 'Purchase price must be greater than 0'})
        
        # Update prices
        product.suggested_selling_price = selling_price
        product.purchase_price = purchase_price
        product.markup_percentage = ((selling_price / purchase_price) - 1) * 100
        
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Product updated successfully'})
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error updating product: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/update-products-bulk', methods=['POST'])
@login_required
def update_products_bulk():
    """Update multiple products' prices"""
    try:
        data = request.get_json()
        products_data = data.get('products', [])
        
        updated_count = 0
        
        for product_data in products_data:
            product_id = product_data.get('id')
            selling_price = float(product_data.get('selling_price', 0))
            purchase_price = float(product_data.get('purchase_price', 0))
            
            if purchase_price <= 0:
                continue
                
            product = Product.query.get(product_id)
            if product:
                product.suggested_selling_price = selling_price
                product.purchase_price = purchase_price
                product.markup_percentage = ((selling_price / purchase_price) - 1) * 100
                updated_count += 1
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'updated': updated_count,
            'message': f'Updated {updated_count} products'
        })
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error bulk updating products: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/scrape-images', methods=['POST'])
@login_required
def scrape_images():
    """Scrape product images from Karaca UK website using og:image tags"""
    try:
        # Use simple reliable batch processing
        from simple_batch_scraper import scrape_small_batch
        result = scrape_small_batch()
        
        return jsonify(result)
        
    except Exception as e:
        logging.error(f"Error in scrape_images: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/scrape-images-status')
@login_required  
def scrape_images_status():
    """Get status of image scraping"""
    try:
        from simple_batch_scraper import get_image_stats
        status = get_image_stats()
        return jsonify(status)
        
    except Exception as e:
        logging.error(f"Error getting image status: {e}")
        return jsonify({'error': str(e)})

@app.route('/cart_count')
def cart_count():
    """Get current cart count for AJAX updates"""
    count = sum(session.get('cart', {}).values())
    return jsonify({'count': count})

@app.route('/admin/products/<int:product_id>/toggle-bestseller', methods=['POST'])
@login_required
def toggle_product_bestseller(product_id):
    """Toggle Best Seller status for a product"""
    try:
        data = request.get_json()
        is_best_seller = data.get('is_best_seller', False)
        
        product = Product.query.get(product_id)
        if not product:
            return jsonify({'success': False, 'message': 'Product not found'})
        
        # Update the best seller status
        product.is_best_seller = is_best_seller
        product.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        status_text = "marked as Best Seller" if is_best_seller else "removed from Best Sellers"
        flash(f'Product "{product.product_name}" {status_text}', 'success')
        
        return jsonify({
            'success': True, 
            'message': f'Product {status_text}',
            'is_best_seller': is_best_seller
        })
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error toggling best seller status: {e}")
        return jsonify({'success': False, 'message': str(e)})

@app.route('/chat', methods=['POST'])
def chat():
    """Handle chatbot requests"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({'success': False, 'response': 'Invalid request format'})
        
        message = data.get('message', '').strip()
        sku = data.get('sku', None)
        language = data.get('language', 'tr')  # Default to Turkish
        
        # Debug logging for language parameter
        logging.info(f"Chat request: message='{message}', language='{language}'")
        
        if not message:
            error_msg = 'Lütfen bir mesaj girin' if language == 'tr' else 'Please provide a message'
            return jsonify({'success': False, 'response': error_msg})
        
        # Import here to avoid circular imports
        from chatbot_service import process_chat_request
        
        # Process the chat request with language support
        result = process_chat_request(message, sku, language)
        
        # Enhanced product card detection - show cards for any product query
        if result.get('success'):
            try:
                products = []
                
                # Check for Best Seller requests
                if any(word in message.lower() for word in ['best seller', 'bestseller', 'en çok satan', 'popüler']):
                    products = Product.query.filter(Product.is_best_seller == True).order_by(Product.markup_percentage.desc()).limit(5).all()
                    
                    # Override ChatGPT response for Best Seller requests
                    if products:
                        best_seller_text = "Here are our ⭐ BEST SELLER products with the highest profit margins:" if language == 'en' else "İşte en yüksek kar marjlı ⭐ BEST SELLER ürünlerimiz:"
                        result['response'] = best_seller_text
                    else:
                        no_best_seller_text = "Currently no Best Seller products are available." if language == 'en' else "Şu anda Best Seller ürün bulunmamaktadır."
                        result['response'] = no_best_seller_text
                
                # Check for specific category requests
                elif any(word in message.lower() for word in ['tencere', 'pot', 'cooking', 'pişirme']):
                    products = Product.query.filter(Product.category.like('%TENCERE%')).order_by(Product.markup_percentage.desc()).limit(5).all()
                    category_text = "Here are our cooking pot recommendations:" if language == 'en' else "Tencere önerilerimiz:"
                    result['response'] = category_text
                
                elif any(word in message.lower() for word in ['mug', 'fincan', 'kupa', 'kahve']):
                    products = Product.query.filter(Product.category.like('%MUG%')).order_by(Product.markup_percentage.desc()).limit(5).all()
                    category_text = "Here are our mug recommendations:" if language == 'en' else "Fincan önerilerimiz:"
                    result['response'] = category_text
                
                elif any(word in message.lower() for word in ['pasta', 'yemek', 'tabak', 'dining']):
                    products = Product.query.filter(Product.category.like('%PASTA%')).order_by(Product.markup_percentage.desc()).limit(5).all()
                    category_text = "Here are our dining set recommendations:" if language == 'en' else "Pasta takımı önerilerimiz:"
                    result['response'] = category_text
                
                elif any(word in message.lower() for word in ['bardak', 'glass', 'cup', 'içecek']):
                    products = Product.query.filter(Product.category.like('%BARDAK%')).order_by(Product.markup_percentage.desc()).limit(5).all()
                    category_text = "Here are our glass recommendations:" if language == 'en' else "Bardak önerilerimiz:"
                    result['response'] = category_text
                
                # General product recommendations
                elif any(word in message.lower() for word in ['product', 'recommend', 'öner', 'ürün', 'suggestion', 'öneri']):
                    products = Product.query.filter(Product.markup_percentage > 100).order_by(Product.markup_percentage.desc()).limit(5).all()
                    general_text = "Here are our high-margin product recommendations:" if language == 'en' else "Yüksek kar marjlı ürün önerilerimiz:"
                    result['response'] = general_text
                
                # Convert to dict format for frontend
                products_data = []
                for product in products:
                    products_data.append({
                        'sku': product.sku,
                        'product_name': product.product_name,
                        'suggested_selling_price': float(product.suggested_selling_price),
                        'markup_percentage': float(product.markup_percentage) if product.markup_percentage else 0,
                        'category': product.category,
                        'image_url': product.image_url,
                        'product_link': product.product_link,
                        'is_best_seller': product.is_best_seller
                    })
                
                result['products'] = products_data
            except Exception as e:
                logging.error(f"Error getting products for cards: {e}")
        
        return jsonify(result)
        
    except Exception as e:
        logging.error(f"Error in chat endpoint: {e}")
        return jsonify({
            'success': False, 
            'response': 'I apologize, but I\'m experiencing technical difficulties. Please try again later.'
        })

@app.route('/admin/scrape-descriptions', methods=['POST'])
@login_required
def admin_scrape_descriptions():
    """Admin endpoint to scrape product descriptions"""
    try:
        # Import here to avoid circular imports
        from product_description_scraper import scrape_descriptions_batch
        
        result = scrape_descriptions_batch()
        
        if result.get('success'):
            flash(f'Description scraping completed: {result.get("scraped", 0)} descriptions scraped', 'success')
        else:
            flash(f'Description scraping failed: {result.get("error", "Unknown error")}', 'error')
        
        return jsonify(result)
        
    except Exception as e:
        logging.error(f"Error in admin_scrape_descriptions: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/scrape-descriptions-status')
@login_required
def admin_scrape_descriptions_status():
    """Get status of description scraping"""
    try:
        # Import here to avoid circular imports
        from product_description_scraper import get_description_scraping_status
        
        status = get_description_scraping_status()
        return jsonify(status)
        
    except Exception as e:
        logging.error(f"Error getting description status: {e}")
        return jsonify({'error': str(e)})


# ================ ORDER MANAGEMENT SYSTEM ================

@app.route('/admin/order_management')
@login_required  
def admin_order_management():
    """Advanced order management dashboard"""
    try:
        # Get orders by status
        orders = Order.query.order_by(Order.created_at.desc()).all()
        
        # Group orders by status for easier management
        orders_by_status = {
            'pending': [],
            'admin_reviewing': [],
            'customer_approval': [],
            'admin_approved': [],
            'proforma_uploaded': [],
            'payment_received': [],
            'dispatched': []
        }
        
        for order in orders:
            if order.status in orders_by_status:
                orders_by_status[order.status].append(order)
        
        return render_template('admin/order_management.html', orders_by_status=orders_by_status)
        
    except Exception as e:
        logging.error(f"Error in admin order management: {e}")
        flash('Error loading orders', 'error')
        return redirect(url_for('admin_dashboard'))


@app.route('/admin/order/<order_id>/review')
@login_required
def admin_review_order(order_id):
    """Admin order review and edit page"""
    try:
        order = Order.query.filter_by(order_id=order_id).first()
        if not order:
            flash('Order not found', 'error')
            return redirect(url_for('admin_order_management'))
        
        # Calculate purchase price based total for admin view
        purchase_total = sum(item.product.purchase_price * item.quantity for item in order.order_items)
        order.purchase_total = purchase_total
        
        # Get all products for adding new items and convert to dict
        products = Product.query.order_by(Product.product_name).all()
        products_dict = []
        for product in products:
            products_dict.append({
                'id': product.id,
                'product_name': product.product_name,
                'sku': product.sku,
                'category': product.category,
                'suggested_selling_price': float(product.suggested_selling_price),
                'purchase_price': float(product.purchase_price)
            })
        
        return render_template('admin/order_review.html', order=order, products=products_dict)
        
    except Exception as e:
        logging.error(f"Error in admin order review: {e}")
        flash('Error loading order', 'error')
        return redirect(url_for('admin_order_management'))


@app.route('/admin/order/<order_id>/update_status', methods=['POST'])
@login_required
def admin_update_order_status(order_id):
    """Update order status with admin action"""
    try:
        order = Order.query.filter_by(order_id=order_id).first()
        if not order:
            return jsonify({'error': 'Order not found'}), 404
        
        data = request.get_json()
        new_status = data.get('status')
        admin_notes = data.get('admin_notes', '')
        
        # Valid status transitions
        valid_statuses = ['pending', 'admin_reviewing', 'customer_approval', 'admin_approved', 
                         'proforma_uploaded', 'payment_received', 'dispatched']
        
        if new_status not in valid_statuses:
            return jsonify({'error': 'Invalid status'}), 400
        
        # Record status change in history
        status_history = OrderStatusHistory(
            order_id=order.id,
            previous_status=order.status,
            new_status=new_status,
            changed_by='admin',
            change_reason=admin_notes
        )
        
        # Update order
        order.status = new_status
        if admin_notes:
            order.admin_notes = admin_notes
        order.updated_at = datetime.utcnow()
        
        db.session.add(status_history)
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Order status updated successfully'})
        
    except Exception as e:
        logging.error(f"Error updating order status: {e}")
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/admin/order/<order_id>/edit_items', methods=['POST'])
@login_required
def admin_edit_order_items(order_id):
    """Admin edit order items (add/remove/update quantities)"""
    try:
        order = Order.query.filter_by(order_id=order_id).first()
        if not order:
            return jsonify({'error': 'Order not found'}), 404
        
        data = request.get_json()
        items = data.get('items', [])
        admin_notes = data.get('admin_notes', '')
        
        # Remove all existing items
        OrderItem.query.filter_by(order_id=order.id).delete()
        
        # Add new items
        total_value = 0
        for item_data in items:
            product = Product.query.get(item_data['product_id'])
            if not product:
                continue
                
            quantity = int(item_data['quantity'])
            unit_price = float(product.suggested_selling_price)
            subtotal = quantity * unit_price
            
            order_item = OrderItem(
                order_id=order.id,
                product_id=product.id,
                quantity=quantity,
                unit_price=unit_price,
                subtotal=subtotal
            )
            db.session.add(order_item)
            total_value += subtotal
        
        # Update order total and status
        order.total_value = total_value
        order.status = 'customer_approval'  # Requires customer approval after admin edit
        order.revision_count += 1
        if admin_notes:
            order.admin_notes = admin_notes
        order.updated_at = datetime.utcnow()
        
        # Record status change
        status_history = OrderStatusHistory(
            order_id=order.id,
            previous_status='admin_reviewing',
            new_status='customer_approval',
            changed_by='admin',
            change_reason='Order items modified by admin'
        )
        db.session.add(status_history)
        
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Order items updated successfully'})
        
    except Exception as e:
        logging.error(f"Error editing order items: {e}")
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/customer/order/<order_id>/approve', methods=['POST'])
@login_required
def customer_approve_order(order_id):
    """Customer approve revised order"""
    try:
        order = Order.query.filter_by(order_id=order_id, customer_id=current_user.id).first()
        if not order:
            return jsonify({'error': 'Order not found'}), 404
        
        if order.status != 'customer_approval':
            return jsonify({'error': 'Order is not pending customer approval'}), 400
        
        # Record status change
        status_history = OrderStatusHistory(
            order_id=order.id,
            previous_status=order.status,
            new_status='admin_approved',
            changed_by=current_user.email,
            change_reason='Customer approved revised order'
        )
        
        # Update order status
        order.status = 'admin_approved'
        order.updated_at = datetime.utcnow()
        
        db.session.add(status_history)
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Order approved successfully'})
        
    except Exception as e:
        logging.error(f"Error approving order: {e}")
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route('/customer/order/<order_id>/request_changes', methods=['POST'])
@login_required
def customer_request_changes(order_id):
    """Customer request changes to order"""
    try:
        order = Order.query.filter_by(order_id=order_id, customer_id=current_user.id).first()
        if not order:
            return jsonify({'error': 'Order not found'}), 404
        
        data = request.get_json()
        change_notes = data.get('notes', '')
        
        # Record status change
        status_history = OrderStatusHistory(
            order_id=order.id,
            previous_status=order.status,
            new_status='admin_reviewing',
            changed_by=current_user.email,
            change_reason=f'Customer requested changes: {change_notes}'
        )
        
        # Update order status
        order.status = 'admin_reviewing'
        order.notes = change_notes
        order.updated_at = datetime.utcnow()
        
        db.session.add(status_history)
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Change request submitted successfully'})
        
    except Exception as e:
        logging.error(f"Error requesting changes: {e}")
        db.session.rollback()
        return jsonify({'error': str(e)}), 500


@app.route("/customer/order/<order_id>/edit", methods=["POST"])
@login_required
def customer_edit_order(order_id):
    """Customer edit order items during approval stage"""
    try:
        if current_user.is_admin:
            return jsonify({"error": "Access denied"}), 403
        
        order = Order.query.filter_by(order_id=order_id, customer_id=current_user.id).first()
        if not order:
            return jsonify({"error": "Order not found"}), 404
        
        if order.status != "customer_approval":
            return jsonify({"error": "Order is not in editable state"}), 400
        
        data = request.get_json()
        items = data.get("items", [])
        
        if not items:
            return jsonify({"error": "Order must have at least one item"}), 400
        
        # Remove all existing items
        OrderItem.query.filter_by(order_id=order.id).delete()
        
        # Add new items
        total_value = 0
        for item_data in items:
            product_id = item_data.get("product_id")
            quantity = item_data.get("quantity", 1)
            
            product = Product.query.get(product_id)
            if not product:
                return jsonify({"error": f"Product {product_id} not found"}), 400
            
            subtotal = quantity * product.suggested_selling_price
            
            order_item = OrderItem(
                order_id=order.id,
                product_id=product_id,
                quantity=quantity,
                unit_price=product.suggested_selling_price,
                subtotal=subtotal
            )
            db.session.add(order_item)
            total_value += subtotal
        
        # Update order
        order.total_value = total_value
        order.status = "admin_reviewing"  # Send back to admin for review
        order.revision_count += 1
        order.updated_at = datetime.utcnow()
        
        # Add status history
        status_history = OrderStatusHistory(
            order_id=order.id,
            previous_status="customer_approval",
            new_status="admin_reviewing",
            changed_by=current_user.email,
            change_reason="Customer edited order items"
        )
        db.session.add(status_history)
        db.session.commit()
        
        return jsonify({"success": True})
        
    except Exception as e:
        db.session.rollback()
        print(f"Error in customer edit order: {e}")
        return jsonify({"error": str(e)}), 500

@app.route("/admin/products/api")
@login_required
def admin_products_api():
    """API endpoint for products data"""
    try:
        products = Product.query.order_by(Product.product_name).all()
        products_data = []
        for product in products:
            products_data.append({
                "id": product.id,
                "product_name": product.product_name,
                "sku": product.sku,
                "category": product.category,
                "suggested_selling_price": float(product.suggested_selling_price)
            })
        
        return jsonify({"products": products_data})
        
    except Exception as e:
        print(f"Error in products API: {e}")
        return jsonify({"error": str(e)}), 500


@app.route('/admin/order/<order_id>/upload-proforma', methods=['POST'])
@login_required
def upload_proforma(order_id):
    """Upload proforma invoice for an order"""
    try:
        order = Order.query.filter_by(order_id=order_id).first()
        if not order:
            flash('Order not found.', 'error')
            return redirect(url_for('admin_orders'))
        
        # Check if order is in correct status
        if order.status != 'admin_approved':
            flash('Proforma can only be uploaded for admin approved orders.', 'error')
            return redirect(url_for('admin_review_order', order_id=order_id))
        
        # Check if file was uploaded
        if 'proforma_file' not in request.files:
            flash('No file uploaded.', 'error')
            return redirect(url_for('admin_review_order', order_id=order_id))
        
        file = request.files['proforma_file']
        if file.filename == '':
            flash('No file selected.', 'error')
            return redirect(url_for('admin_review_order', order_id=order_id))
        
        # Validate file type (PDF only)
        if not file.filename.lower().endswith('.pdf'):
            flash('Only PDF files are allowed for proforma invoices.', 'error')
            return redirect(url_for('admin_review_order', order_id=order_id))
        
        # Create uploads directory if it doesn't exist
        upload_dir = os.path.join(app.root_path, 'static', 'proformas')
        os.makedirs(upload_dir, exist_ok=True)
        
        # Generate secure filename
        filename = f"proforma_{order_id}_{int(time.time())}.pdf"
        file_path = os.path.join(upload_dir, filename)
        
        # Save file
        file.save(file_path)
        
        # Update order
        order.proforma_file = filename
        order.status = 'proforma_uploaded'
        order.updated_at = datetime.utcnow()
        
        # Add status history
        status_history = OrderStatusHistory(
            order_id=order.id,
            previous_status='admin_approved',
            new_status='proforma_uploaded',
            changed_by='admin',
            change_reason='Proforma invoice uploaded'
        )
        db.session.add(status_history)
        
        # Get customer email notification preference
        customer_notes = request.form.get('customer_notes', '')
        send_email = request.form.get('send_email') == 'on'
        
        db.session.commit()
        
        # Send email notification if requested
        if send_email:
            try:
                from brevo_email_service import send_proforma_notification
                send_proforma_notification(order, customer_notes)
                flash(f'Proforma uploaded successfully and email sent to {order.customer.email}!', 'success')
            except Exception as e:
                print(f"Email sending failed: {e}")
                flash('Proforma uploaded successfully, but email notification failed.', 'warning')
        else:
            flash('Proforma uploaded successfully!', 'success')
        
        return redirect(url_for('admin_review_order', order_id=order_id))
        
    except Exception as e:
        db.session.rollback()
        print(f"Error uploading proforma: {e}")
        flash('Error uploading proforma. Please try again.', 'error')
        return redirect(url_for('admin_review_order', order_id=order_id))


@app.route('/customer/order/<order_id>/upload-payment', methods=['POST'])
@login_required
def upload_payment_receipt(order_id):
    """Customer upload payment receipt"""
    try:
        order = Order.query.filter_by(order_id=order_id).first()
        if not order:
            flash('Order not found.', 'error')
            return redirect(url_for('customer_orders'))
        
        # Check if order belongs to current customer
        if order.customer_id != current_user.id:
            flash('Access denied.', 'error')
            return redirect(url_for('customer_orders'))
        
        # Check if order is in correct status
        if order.status != 'proforma_uploaded':
            flash('Payment receipt can only be uploaded for orders with uploaded proforma.', 'error')
            return redirect(url_for('customer_order_detail', order_id=order_id))
        
        # Check if file was uploaded
        if 'payment_receipt' not in request.files:
            flash('No file uploaded.', 'error')
            return redirect(url_for('customer_order_detail', order_id=order_id))
        
        file = request.files['payment_receipt']
        if file.filename == '':
            flash('No file selected.', 'error')
            return redirect(url_for('customer_order_detail', order_id=order_id))
        
        # Validate file type (PDF, JPG, PNG)
        allowed_extensions = ['.pdf', '.jpg', '.jpeg', '.png']
        if not any(file.filename.lower().endswith(ext) for ext in allowed_extensions):
            flash('Only PDF, JPG, and PNG files are allowed for payment receipts.', 'error')
            return redirect(url_for('customer_order_detail', order_id=order_id))
        
        # Create uploads directory if it doesn't exist
        upload_dir = os.path.join(app.root_path, 'static', 'payment_receipts')
        os.makedirs(upload_dir, exist_ok=True)
        
        # Generate secure filename
        file_extension = os.path.splitext(file.filename)[1].lower()
        filename = f"payment_{order_id}_{int(time.time())}{file_extension}"
        file_path = os.path.join(upload_dir, filename)
        
        # Save file
        file.save(file_path)
        
        # Update order
        order.payment_receipt = filename
        order.status = 'payment_received'
        order.updated_at = datetime.utcnow()
        
        # Add status history
        status_history = OrderStatusHistory(
            order_id=order.id,
            previous_status='proforma_uploaded',
            new_status='payment_received',
            changed_by=current_user.email,
            change_reason='Payment receipt uploaded by customer'
        )
        db.session.add(status_history)
        
        # Get customer notes
        customer_notes = request.form.get('payment_notes', '')
        if customer_notes:
            order.notes = customer_notes
        
        db.session.commit()
        
        flash('Payment receipt uploaded successfully! Your order will be processed for dispatch.', 'success')
        return redirect(url_for('customer_order_detail', order_id=order_id))
        
    except Exception as e:
        db.session.rollback()
        print(f"Error uploading payment receipt: {e}")
        flash('Error uploading payment receipt. Please try again.', 'error')
        return redirect(url_for('customer_order_detail', order_id=order_id))


@app.route('/admin/order/<order_id>/dispatch', methods=['POST'])
@login_required
def admin_dispatch_order(order_id):
    """Admin dispatch order with tracking ID"""
    try:
        data = request.get_json()
        tracking_id = data.get('tracking_id', '').strip()
        dispatch_notes = data.get('dispatch_notes', '').strip()
        
        if not tracking_id:
            return jsonify({'success': False, 'error': 'Tracking ID is required'})
            
        # Find the order
        order = Order.query.filter_by(order_id=order_id).first()
        if not order:
            return jsonify({'success': False, 'error': 'Order not found'})
            
        # Admin can dispatch from admin_approved, proforma_uploaded, or payment_received statuses
        allowed_statuses = ['admin_approved', 'proforma_uploaded', 'payment_received']
        if order.status not in allowed_statuses:
            return jsonify({'success': False, 'error': f'Order must be in one of these statuses to dispatch: {", ".join(allowed_statuses)}'})
            
        # Update order with tracking information
        previous_status = order.status
        order.status = 'dispatched'
        order.tracking_id = tracking_id
        order.dispatch_notes = dispatch_notes
        order.updated_at = datetime.utcnow()
        
        # Add status history
        status_history = OrderStatusHistory(
            order_id=order.id,
            previous_status=previous_status,
            new_status='dispatched',
            changed_by='admin',
            change_reason=f'Order dispatched with tracking ID: {tracking_id}'
        )
        
        db.session.add(status_history)
        db.session.commit()
        
        # Send dispatch notification email (optional)
        try:
            from brevo_email_service import send_dispatch_notification
            send_dispatch_notification(order, tracking_id, dispatch_notes)
        except Exception as e:
            print(f"Email notification failed: {e}")
        
        return jsonify({'success': True, 'message': 'Order dispatched successfully'})
        
    except Exception as e:
        db.session.rollback()
        print(f"Error dispatching order: {e}")
        return jsonify({'success': False, 'error': 'Failed to dispatch order'})


@app.route('/admin/test-email-url')
@login_required
def test_email_url():
    """Test email URL functionality"""
    try:
        from brevo_email_service import get_base_url, send_dispatch_notification
        
        # Get base URL
        base_url = get_base_url()
        
        # Find the most recent order
        order = Order.query.order_by(Order.created_at.desc()).first()
        if not order:
            return jsonify({'error': 'No orders found'}), 404
            
        full_url = f"{base_url}/customer/order/{order.order_id}"
        
        # Send test email
        try:
            result = send_dispatch_notification(order, "TEST123456789", "Test email - URL should work correctly")
            if result:
                return jsonify({
                    'success': True, 
                    'message': f'Test email sent to {order.customer.email}',
                    'url': full_url,
                    'base_url': base_url
                })
            else:
                return jsonify({'error': 'Failed to send email'}), 500
        except Exception as e:
            return jsonify({'error': f'Email error: {str(e)}'}), 500
            
    except Exception as e:
        return jsonify({'error': f'Test error: {str(e)}'}), 500


# ==================== RETURN MANAGEMENT ROUTES ====================

@app.route('/customer/order/<order_id>/create-return', methods=['GET', 'POST'])
@login_required
def create_return_request(order_id):
    """Create return request for dispatched order"""
    # Verify order belongs to customer and is dispatched
    order = Order.query.filter_by(order_id=order_id, customer_id=current_user.id).first()
    if not order:
        flash('Order not found', 'error')
        return redirect(url_for('customer_orders'))
    
    if order.status != 'dispatched':
        flash('Returns can only be created for dispatched orders', 'error')
        return redirect(url_for('customer_order_detail', order_id=order_id))
    
    if request.method == 'POST':
        try:
            # Generate unique return ID
            from datetime import datetime
            return_id = f"RET{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}"
            
            # Create return request
            return_request = ReturnRequest(
                return_id=return_id,
                order_id=order.id,
                customer_id=current_user.id,
                reason=request.form.get('reason', ''),
                customer_notes=request.form.get('customer_notes', ''),
                status='pending_admin_review',
                total_return_value=0
            )
            
            db.session.add(return_request)
            db.session.flush()  # Get the ID
            
            # Process return items
            total_return_value = 0
            selected_items = request.form.getlist('selected_items')
            
            for item_data in selected_items:
                parts = item_data.split('|')
                if len(parts) == 3:
                    order_item_id = int(parts[0])
                    quantity = int(parts[1])
                    unit_price = float(parts[2])
                    
                    # Verify order item belongs to this order
                    order_item = OrderItem.query.filter_by(id=order_item_id, order_id=order.id).first()
                    if order_item and quantity <= order_item.quantity:
                        return_item = ReturnItem(
                            return_request_id=return_request.id,
                            order_item_id=order_item_id,
                            product_id=order_item.product_id,
                            quantity=quantity,
                            unit_price=unit_price,
                            subtotal=quantity * unit_price
                        )
                        
                        db.session.add(return_item)
                        total_return_value += quantity * unit_price
            
            # Update total return value
            return_request.total_return_value = total_return_value
            
            # Create status history
            status_history = ReturnStatusHistory(
                return_request_id=return_request.id,
                new_status='pending_admin_review',
                changed_by=str(current_user.id),
                change_reason='Return request created by customer'
            )
            
            db.session.add(status_history)
            db.session.commit()
            
            flash('Return request created successfully', 'success')
            return redirect(url_for('customer_returns'))
            
        except Exception as e:
            db.session.rollback()
            print(f"Error creating return request: {e}")
            flash('Error creating return request', 'error')
    
    # Calculate available quantities for return (original quantity - already returned quantity)
    for item in order.order_items:
        # Get total quantity already requested for return for this item
        returned_quantity = db.session.query(db.func.sum(ReturnItem.quantity))\
            .join(ReturnRequest)\
            .filter(ReturnItem.order_item_id == item.id)\
            .filter(ReturnRequest.status.in_(['pending_admin_review', 'collection_scheduled', 'return_processed']))\
            .scalar() or 0
        
        # Calculate available quantity for return
        item.available_for_return = max(0, item.quantity - returned_quantity)
    
    return render_template('customer/create_return.html', order=order)


@app.route('/customer/returns')
@login_required
def customer_returns():
    """Customer's return requests list"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = 10
        
        returns = ReturnRequest.query.filter_by(customer_id=current_user.id)\
                    .order_by(ReturnRequest.created_at.desc())\
                    .paginate(page=page, per_page=per_page, error_out=False)
        
        return render_template('customer/returns.html', returns=returns)
        
    except Exception as e:
        print(f"Error loading customer returns: {e}")
        flash('An error occurred while loading your return requests.', 'error')
        return redirect(url_for('customer_dashboard'))


@app.route('/customer/return/<return_id>')
@login_required
def customer_return_detail(return_id):
    """Customer return request detail page"""
    try:
        # Get return request that belongs to current customer
        return_request = ReturnRequest.query.filter_by(
            return_id=return_id, 
            customer_id=current_user.id
        ).first_or_404()
        
        # Get related order and return items
        order = return_request.order
        return_items = return_request.return_items
        
        return render_template('customer/return_detail.html', 
                             return_request=return_request,
                             order=order,
                             return_items=return_items)
        
    except Exception as e:
        print(f"Error loading customer return detail: {e}")
        flash('Error loading return details', 'error')
        return redirect(url_for('customer_returns'))


@app.route('/admin/return/<return_id>/approve', methods=['POST'])
@login_required
def approve_return(return_id):
    """Approve return request and set collection_scheduled status"""
    try:
        if not current_user.is_admin:
            return jsonify({'success': False, 'message': 'Access denied'}), 403
        
        return_request = ReturnRequest.query.filter_by(return_id=return_id).first_or_404()
        
        if return_request.status != 'pending_admin_review':
            return jsonify({'success': False, 'message': 'Return request is not in pending review status'}), 400
        
        # Update status to collection_scheduled
        return_request.status = 'collection_scheduled'
        return_request.updated_at = datetime.utcnow()
        
        # Add status history
        status_history = ReturnStatusHistory(
            return_request_id=return_request.id,
            previous_status='pending_admin_review',
            new_status='collection_scheduled',
            changed_by='admin',
            change_reason='Return request approved by admin'
        )
        
        db.session.add(status_history)
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Return request approved successfully'})
        
    except Exception as e:
        db.session.rollback()
        print(f"Error approving return: {e}")
        return jsonify({'success': False, 'message': 'Error approving return request'}), 500


@app.route('/admin/return/<return_id>/complete-collection', methods=['POST'])
@login_required  
def complete_collection(return_id):
    """Complete return collection with tracking ID and process return credit"""
    try:
        if not current_user.is_admin:
            return jsonify({'success': False, 'message': 'Access denied'}), 403
        
        return_request = ReturnRequest.query.filter_by(return_id=return_id).first_or_404()
        
        if return_request.status != 'collection_scheduled':
            return jsonify({'success': False, 'message': 'Return request is not in collection scheduled status'}), 400
        
        # Get data from request
        data = request.get_json()
        tracking_id = data.get('tracking_id', '').strip()
        collection_notes = data.get('collection_notes', '').strip()
        
        if not tracking_id:
            return jsonify({'success': False, 'message': 'Collection tracking ID is required'}), 400
        
        # Update return request
        return_request.status = 'return_processed'
        return_request.collection_tracking_id = tracking_id
        return_request.collection_notes = collection_notes
        return_request.updated_at = datetime.utcnow()
        
        # Add status history
        status_history = ReturnStatusHistory(
            return_request_id=return_request.id,
            previous_status='collection_scheduled',
            new_status='return_processed',
            changed_by='admin',
            change_reason=f'Return processed. Collection tracking: {tracking_id}'
        )
        
        # Add return credit to customer balance
        customer = return_request.customer
        if not hasattr(customer, 'return_credit_balance'):
            customer.return_credit_balance = 0
        
        customer.return_credit_balance += float(return_request.total_return_value)
        
        db.session.add(status_history)
        db.session.commit()
        
        return jsonify({
            'success': True, 
            'message': f'Return processed successfully. Customer credited £{return_request.total_return_value}'
        })
        
    except Exception as e:
        db.session.rollback()
        print(f"Error completing collection: {e}")
        return jsonify({'success': False, 'message': 'Error processing return collection'}), 500


@app.route('/admin/returns')
@login_required
def admin_returns():
    """Admin return requests management"""
    try:
        if not current_user.is_admin:
            flash('Access denied.', 'error')
            return redirect(url_for('index'))
        
        status_filter = request.args.get('status', 'all')
        page = request.args.get('page', 1, type=int)
        per_page = 20
        
        query = ReturnRequest.query
        
        if status_filter != 'all':
            query = query.filter(ReturnRequest.status == status_filter)
        
        returns = query.order_by(ReturnRequest.created_at.desc())\
                      .paginate(page=page, per_page=per_page, error_out=False)
        
        return render_template('admin/returns.html', returns=returns, current_status=status_filter)
        
    except Exception as e:
        print(f"Error loading admin returns: {e}")
        flash('An error occurred while loading return requests.', 'error')
        return redirect(url_for('admin_dashboard'))


@app.route('/admin/return/<path:return_id>')
@login_required
def admin_return_detail(return_id):
    """Admin return request detail page"""
    if not current_user.is_admin:
        flash('Access denied.', 'error')
        return redirect(url_for('index'))
    
    print(f"=== RETURN DETAIL FUNCTION CALLED ===")
    print(f"Loading return detail for return_id: {return_id}")
    print(f"Request URL: {request.url}")
    print(f"Request path: {request.path}")
    print(f"User authenticated: {current_user.is_authenticated}")
    print(f"User is admin: {current_user.is_admin if current_user.is_authenticated else 'N/A'}")
    
    return_request = ReturnRequest.query.filter_by(return_id=return_id).first()
    if not return_request:
        print(f"Return request not found: {return_id}")
        flash('Return request not found.', 'error')
        return redirect(url_for('admin_returns'))
    
    print(f"Found return request: {return_request.id}")
    
    # Load related objects step by step with error checking
    order = None
    customer = None
    return_items = []
    
    try:
        order = Order.query.get(return_request.order_id)
        print(f"Loaded order: {order.order_id if order else 'Not found'}")
    except Exception as e:
        print(f"Error loading order: {e}")
        
    try:
        customer = Customer.query.get(return_request.customer_id) 
        print(f"Loaded customer: {customer.company_name if customer else 'Not found'}")
    except Exception as e:
        print(f"Error loading customer: {e}")
        
    try:
        return_items = ReturnItem.query.filter_by(return_request_id=return_request.id).all()
        print(f"Loaded {len(return_items)} return items")
        
        # Load products for return items
        for item in return_items:
            try:
                item.product = Product.query.get(item.product_id)
                print(f"Loaded product for item: {item.product.sku if item.product else 'Not found'}")
            except Exception as e:
                print(f"Error loading product for item {item.id}: {e}")
                item.product = None
                
    except Exception as e:
        print(f"Error loading return items: {e}")
    
    return render_template('admin/return_detail.html', 
                         return_request=return_request,
                         order=order,
                         customer=customer,
                         return_items=return_items)


@app.route('/admin/return/<return_id>/approve', methods=['POST'])
@login_required
def approve_return_request(return_id):
    """Admin approves return request and schedules collection"""
    try:
        if not current_user.is_admin:
            return jsonify({'success': False, 'error': 'Access denied'}), 403
        
        return_request = ReturnRequest.query.filter_by(return_id=return_id).first()
        if not return_request:
            return jsonify({'success': False, 'error': 'Return request not found'}), 404
        
        if return_request.status != 'pending_admin_review':
            return jsonify({'success': False, 'error': 'Return request is not in pending status'}), 400
        
        # Get form data
        admin_notes = request.form.get('admin_notes', '').strip()
        collection_tracking_id = request.form.get('collection_tracking_id', '').strip()
        collection_notes = request.form.get('collection_notes', '').strip()
        
        if not collection_tracking_id:
            return jsonify({'success': False, 'error': 'Collection tracking ID is required'}), 400
        
        # Update return request
        return_request.status = 'collection_scheduled'
        return_request.admin_notes = admin_notes
        return_request.collection_tracking_id = collection_tracking_id
        return_request.collection_notes = collection_notes
        
        # Create status history
        from models import ReturnStatusHistory
        status_history = ReturnStatusHistory(
            return_request_id=return_request.id,
            previous_status='pending_admin_review',
            new_status='collection_scheduled',
            changed_by='admin',
            change_reason=f'Return approved by admin. Collection tracking: {collection_tracking_id}'
        )
        
        db.session.add(status_history)
        db.session.commit()
        
        # TODO: Send email notification to customer about collection
        
        return jsonify({'success': True, 'message': 'Return request approved and collection scheduled'})
        
    except Exception as e:
        db.session.rollback()
        print(f"Error approving return request: {e}")
        return jsonify({'success': False, 'error': 'Failed to approve return request'}), 500


@app.route('/admin/return/<return_id>/complete', methods=['POST'])
@login_required
def complete_return_processing(return_id):
    """Admin completes return processing after collection"""
    try:
        if not current_user.is_admin:
            return jsonify({'success': False, 'error': 'Access denied'}), 403
        
        return_request = ReturnRequest.query.filter_by(return_id=return_id).first()
        if not return_request:
            return jsonify({'success': False, 'error': 'Return request not found'}), 404
        
        if return_request.status != 'collection_scheduled':
            return jsonify({'success': False, 'error': 'Return is not ready for completion'}), 400
        
        # Get completion notes
        completion_notes = request.form.get('completion_notes', '').strip()
        
        # Update return request
        return_request.status = 'return_processed'
        if completion_notes:
            return_request.admin_notes = (return_request.admin_notes or '') + f'\n\nCompletion: {completion_notes}'
        
        # Create status history
        from models import ReturnStatusHistory
        status_history = ReturnStatusHistory(
            return_request_id=return_request.id,
            previous_status='collection_scheduled',
            new_status='return_processed',
            changed_by='admin',
            change_reason='Return processing completed by admin'
        )
        
        db.session.add(status_history)
        db.session.commit()
        
        # TODO: Send completion notification email to customer
        
        return jsonify({'success': True, 'message': 'Return processing completed successfully'})
        
    except Exception as e:
        db.session.rollback()
        print(f"Error completing return processing: {e}")
        return jsonify({'success': False, 'error': 'Failed to complete return processing'}), 500




