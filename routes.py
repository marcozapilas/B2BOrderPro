import os
import pandas as pd
import json
import logging
import time
from datetime import datetime
from decimal import Decimal
from flask import render_template, request, session, redirect, url_for, flash, jsonify, send_file
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from app import app
from utils import load_products, process_excel_file, calculate_cart_total, save_order, save_order_for_user
from karaca_image_scraper import scrape_images_for_all_products, get_image_scraping_status
from admin_auth import admin_required, is_admin_logged_in, admin_login_route, admin_logout_route
import tempfile
from models import db, Product, Order, Customer, CatalogUpload, OrderStatusHistory, OrderItem, Banner, CustomerCatalogAssignment, Cart
from cart_manager import CartManager
from stock_manager import StockManager
from sqlalchemy import func

@app.before_request
def log_order_requests():
    if request.path in ['/checkout', '/submit_order']:
        logging.info(f"=== REQUEST === {request.method} {request.path} | "
                     f"User authenticated: {current_user.is_authenticated if hasattr(current_user, 'is_authenticated') else 'N/A'} | "
                     f"User: {current_user.email if current_user.is_authenticated else 'anonymous'}")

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
        brand_filter = request.args.get('brand', '')  # New brand filter
        search_query = request.args.get('search', '')
        bestsellers_filter = request.args.get('bestsellers', '')
        sort_by = request.args.get('sort', 'name')
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 30, type=int)
        
        # Validate per_page options
        if per_page not in [20, 30, 40, 50]:
            per_page = 30
        
        # Build database query - filter by customer's assigned catalogs
        if current_user.is_authenticated and not current_user.is_admin:
            # Get customer's assigned catalog IDs
            assigned_catalog_ids = [
                assignment.catalog_id 
                for assignment in CustomerCatalogAssignment.query.filter_by(
                    customer_id=current_user.id, 
                    is_active=True
                ).all()
            ]
            
            # Get public catalogs (Tüm Herkes - Everyone)
            public_catalog_ids = [
                catalog.id 
                for catalog in CatalogUpload.query.filter_by(is_public=True, is_active=True).all()
            ]
            
            # Combine assigned and public catalogs
            all_catalog_ids = list(set(assigned_catalog_ids + public_catalog_ids))
            
            if all_catalog_ids:
                query = Product.query.filter(Product.catalog_id.in_(all_catalog_ids))
            else:
                # Customer has no assigned catalogs and no public catalogs, show empty result
                query = Product.query.filter(Product.id == -1)  # No products
        else:
            # Admin or non-authenticated user sees all products
            query = Product.query
        
        # Apply filters
        if category_filter:
            query = query.filter(Product.category.ilike(f'%{category_filter}%'))
        
        if sheet_filter:
            query = query.filter(Product.sheet_name == sheet_filter)
            
        # Apply brand filter - from brand column
        if brand_filter:
            query = query.filter(Product.brand.ilike(f'%{brand_filter}%'))
            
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
        
        # Filter by stock - only show products with 5 or more stock
        from models import Stock
        query = query.outerjoin(Stock, Product.sku == Stock.sku).filter(
            db.or_(Stock.quantity >= 5, Stock.quantity.is_(None))  # Show products with 5+ stock or no stock record
        )
        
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
        
        # Get unique brands from brand column for filters
        brand_query = db.session.query(Product.brand).distinct().filter(Product.brand.is_not(None))
        brands_raw = brand_query.all()
        brands = sorted([brand[0] for brand in brands_raw if brand[0] and brand[0].strip()])
        brands = [brand for brand in brands if len(brand) > 1]  # Filter out single characters
        
        # Get cart count
        cart_count = sum(session.get('cart', {}).values())
        
        # Get active banners for carousel
        banners = Banner.query.filter_by(is_active=True).order_by(Banner.order_position.asc()).all()
        
        # Add stock information to each product
        for product in products:
            if hasattr(product, 'sku'):  # SQLAlchemy Product object
                sku = product.sku
            else:  # Dictionary product
                sku = product.get('sku', '')
            
            stock_info = StockManager.get_stock_display_info(sku)
            if hasattr(product, 'sku'):  # SQLAlchemy Product object
                # Convert to dict for template compatibility
                product_dict = {
                    'id': product.id,
                    'sku': product.sku,
                    'product_name': product.product_name,
                    'category': product.category,
                    'sheet_name': product.sheet_name,
                    'suggested_selling_price': float(product.suggested_selling_price),
                    'price': float(product.suggested_selling_price),
                    'purchase_price': float(product.purchase_price) if product.purchase_price else 0,
                    'markup_percentage': product.markup_percentage if product.markup_percentage else 0,
                    'image_url': product.image_url if product.image_url else '/static/no-image.svg',
                    'product_link': product.product_link if product.product_link else '#',
                    'is_best_seller': product.is_best_seller if hasattr(product, 'is_best_seller') else False,
                    'stock_info': stock_info
                }
                # Replace product in list
                products[products.index(product)] = product_dict
            else:
                product['stock_info'] = stock_info
        
        return render_template('new-index.html', 
                             products=products, 
                             pagination=pagination,
                             categories=categories,
                             sheets=sheets,
                             brands=brands,  # Add brands to template
                             banners=banners,
                             current_category=category_filter,
                             current_brand=brand_filter,  # Add current brand
                             current_sheet=sheet_filter,
                             current_type=type_filter,
                             current_search=search_query,
                             current_sort=sort_by,
                             current_per_page=per_page,
                             cart_count=cart_count,
                             admin_logged_in=is_admin_logged_in())
        
    except Exception as e:
        logging.error(f"Error loading products: {e}")
        import traceback
        logging.error(f"Traceback: {traceback.format_exc()}")
        # Fallback to simple product display
        products = Product.query.limit(30).all()
        cart_count = sum(session.get('cart', {}).values())
        # Get active banners for carousel even in fallback
        banners = Banner.query.filter_by(is_active=True).order_by(Banner.order_position.asc()).all()
        return render_template('new-index.html', 
                             products=products, 
                             pagination=None,
                             categories=[], 
                             sheets=[],
                             banners=banners,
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
        
        # Use CartManager for persistent cart operations
        cart_count = CartManager.add_to_cart(sku, quantity)
        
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
        # Use CartManager for persistent cart loading
        cart_items = CartManager.get_cart_items_with_products()
        total = CartManager.get_cart_total()
        
        # Format cart items for template compatibility
        formatted_items = []
        for item in cart_items:
            formatted_item = {
                'sku': item['product'].sku,
                'name': item['product'].product_name,
                'price': float(item['product'].purchase_price) if item['product'].purchase_price else 0.0,
                'quantity': item['quantity'],
                'subtotal': item['subtotal'],
                'category': item['product'].category or 'General',
                'product_link': item['product'].product_link  # For clickable navigation
            }
            formatted_items.append(formatted_item)
        
        cart_items = formatted_items
        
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
        
        # Use CartManager for all cart operations
        current_cart = CartManager.load_cart_from_database()
        current_quantity = current_cart.get(sku, 0)
        
        if action == 'increase':
            CartManager.update_cart_item(sku, current_quantity + 1)
        elif action == 'decrease':
            CartManager.update_cart_item(sku, max(0, current_quantity - 1))
        elif action == 'remove':
            CartManager.remove_from_cart(sku)
        
        # Return JSON for AJAX requests or redirect for regular requests
        if request.headers.get('Accept') == 'application/json':
            return jsonify({'success': True, 'message': 'Cart updated successfully'})
        
        return redirect(url_for('cart'))
        
    except Exception as e:
        logging.error(f"Error updating cart: {e}")
        if request.headers.get('Accept') == 'application/json':
            return jsonify({'success': False, 'message': 'Error updating cart'})
        flash('Error updating cart', 'error')
        return redirect(url_for('cart'))

@app.route('/checkout')
@login_required
def checkout():
    """Display checkout form"""
    # Load cart using CartManager for persistence
    cart_data = CartManager.load_cart_from_database()
    if not cart_data:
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
    """Process order submission with duplicate prevention"""
    try:
        logging.info(f"=== ORDER SUBMISSION START === User: {current_user.email} (ID: {current_user.id})")
        
        cart_data = CartManager.load_cart_from_database()
        logging.info(f"Cart data loaded: {cart_data}")
        
        if not cart_data:
            logging.warning(f"Empty cart for user {current_user.email}")
            flash('Your cart is empty', 'warning')
            return redirect(url_for('index'))
        
        from datetime import timedelta
        recent_cutoff = datetime.now() - timedelta(seconds=30)
        recent_order = Order.query.filter_by(customer_id=current_user.id).filter(
            Order.created_at > recent_cutoff,
            Order.status == 'pending'
        ).first()
        
        if recent_order:
            logging.warning(f"Duplicate order detected for user {current_user.email}: {recent_order.order_id}")
            flash('Duplicate order detected. Please wait before submitting another order.', 'warning')
            return redirect(url_for('cart'))
        
        notes = request.form.get('notes', '')
        
        cart_data = CartManager.load_cart_from_database()
        order_id = save_order_for_user(current_user, notes, cart_data)
        
        CartManager.clear_cart()
        
        logging.info(f"=== ORDER SUBMISSION SUCCESS === Order: {order_id} for user {current_user.email}")
        flash('Order submitted successfully!', 'success')
        return redirect(url_for('order_confirmation', order_id=order_id))
    
    except Exception as e:
        logging.error(f"=== ORDER SUBMISSION ERROR === User: {current_user.email if current_user.is_authenticated else 'unknown'}, Error: {e}")
        import traceback
        logging.error(f"Traceback: {traceback.format_exc()}")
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
@app.route('/admin_login', methods=['GET', 'POST'])
def admin_login():
    """Admin login page"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        if username == 'admin@homend.uk' and password == 'admin123':
            session['admin_logged_in'] = True
            session.permanent = True
            flash('Admin login successful', 'success')
            return redirect(url_for('admin_dashboard'))
        else:
            flash('Invalid admin credentials', 'error')
    
    return render_template('admin_login.html')

@app.route('/admin/logout')
def admin_logout():
    """Admin logout"""
    return admin_logout_route()

@app.route('/admin/dashboard')
@admin_required
def admin_dashboard():
    """Admin dashboard"""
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
        
        # Get customers for management
        customers = Customer.query.filter_by(is_admin=False).order_by(Customer.created_at.desc()).all()
        
        return render_template('admin_dashboard.html',
                             total_products=total_products,
                             total_orders=total_orders,
                             total_customers=total_customers,
                             categories_count=unique_categories,
                             uploads_count=len(uploads),
                             recent_orders=recent_orders,
                             uploads=uploads,
                             customers=customers)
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
            
            # Create upload record first to get catalog ID
            upload_record = CatalogUpload(
                filename=filename,
                products_count=0,  # Will be updated after processing
                catalog_name=f"Catalog-{filename}",  # Generate catalog name from filename
                uploaded_by="admin"  # Default admin user
            )
            db.session.add(upload_record)
            db.session.flush()  # Get the ID without committing yet
            
            # Process the Excel file with simple template, passing catalog_id
            from utils import process_simple_excel_file
            products_count = process_simple_excel_file(file_path, catalog_id=upload_record.id)
            
            # Update the products count
            upload_record.products_count = products_count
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
            'Brand': ['HOMEND', 'RCR'],
            'Best Seller': ['ok', ''],
            'Link': ['https://example.com/product1', 'https://example.com/product2'],
            'Image Link': ['https://cdn.shopify.com/s/files/1/0773/0718/3381/files/9770623893534.webp?v=1728573212', 'https://cdn.shopify.com/s/files/1/0773/0718/3381/files/9770623893534.webp?v=1728573212'],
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
    """Get order details for modal with pagination for large orders"""
    try:
        order = Order.query.filter_by(order_id=order_id).first()
        if not order:
            return jsonify({'success': False, 'message': 'Order not found'})
        
        # Get pagination parameters
        page = request.args.get('page', 1, type=int)
        per_page = 25  # Show 25 items per page for performance
        
        # Get total item count
        total_items = len(order.order_items)
        
        # Calculate pagination
        start_idx = (page - 1) * per_page
        end_idx = start_idx + per_page
        paginated_items = order.order_items[start_idx:end_idx]
        
        total_pages = (total_items + per_page - 1) // per_page
        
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
                    <p><strong>Subtotal (excl. VAT):</strong> £{(float(order.total_value) / 1.2):.2f}</p>
                    <p><strong>VAT (20%):</strong> £{(float(order.total_value) - (float(order.total_value) / 1.2)):.2f}</p>
                    <p><strong>Total (incl. VAT):</strong> £{float(order.total_value):.2f}</p>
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
            
            <div class="d-flex justify-content-between align-items-center mb-2">
                <h6>Order Items ({total_items} total items)</h6>
                {'<div class="text-muted">Page ' + str(page) + ' of ' + str(total_pages) + '</div>' if total_pages > 1 else ''}
            </div>
        """
        
        # Add pagination controls if needed
        if total_pages > 1:
            html += f"""
            <div class="mb-3">
                <nav>
                    <ul class="pagination pagination-sm justify-content-center">
                        {'<li class="page-item"><a class="page-link" href="#" onclick="loadOrderPage(' + str(page-1) + ')">Previous</a></li>' if page > 1 else '<li class="page-item disabled"><span class="page-link">Previous</span></li>'}
            """
            
            # Show page numbers (limit to 5 pages around current)
            start_page = max(1, page - 2)
            end_page = min(total_pages, page + 2)
            
            for p in range(start_page, end_page + 1):
                active_class = 'active' if p == page else ''
                html += f'<li class="page-item {active_class}"><a class="page-link" href="#" onclick="loadOrderPage({p})">{p}</a></li>'
            
            html += f"""
                        {'<li class="page-item"><a class="page-link" href="#" onclick="loadOrderPage(' + str(page+1) + ')">Next</a></li>' if page < total_pages else '<li class="page-item disabled"><span class="page-link">Next</span></li>'}
                    </ul>
                </nav>
            </div>
            """
        
        html += """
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
        
        # Only render current page items for performance
        for item in paginated_items:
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
        """
        
        # Add bottom pagination if needed
        if total_pages > 1:
            html += f"""
            <div class="mt-3">
                <nav>
                    <ul class="pagination pagination-sm justify-content-center">
                        {'<li class="page-item"><a class="page-link" href="#" onclick="loadOrderPage(' + str(page-1) + ')">Previous</a></li>' if page > 1 else '<li class="page-item disabled"><span class="page-link">Previous</span></li>'}
                        <li class="page-item active"><span class="page-link">{page} of {total_pages}</span></li>
                        {'<li class="page-item"><a class="page-link" href="#" onclick="loadOrderPage(' + str(page+1) + ')">Next</a></li>' if page < total_pages else '<li class="page-item disabled"><span class="page-link">Next</span></li>'}
                    </ul>
                </nav>
            </div>
            """
        
        html += "</div>"
        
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
        
        # Customer data for editing
        customer_data = {
            'company_name': customer.company_name,
            'contact_person': customer.contact_person,
            'email': customer.email,
            'phone': customer.phone,
            'vat_number': customer.vat_number,
            'address': customer.address,
            'city': customer.city,
            'postal_code': customer.postal_code,
            'country': customer.country,
            'company_registration_no': customer.company_registration_no,
            'tax_id': customer.tax_id,
            'is_active': customer.is_active
        }
        
        return jsonify({'success': True, 'html': html, 'customer': customer_data})
    except Exception as e:
        logging.error(f"Error loading customer details: {e}")
        return jsonify({'success': False, 'message': 'Error loading customer details'})

@app.route('/admin/customer/<int:customer_id>/update', methods=['POST'])
@login_required
def admin_customer_update(customer_id):
    """Update customer information"""
    try:
        if not current_user.is_admin:
            return jsonify({'success': False, 'message': 'Admin access required'})
        
        customer = Customer.query.get(customer_id)
        if not customer:
            return jsonify({'success': False, 'message': 'Customer not found'})
        
        # Update customer fields
        customer.company_name = request.form.get('company_name', '').strip()
        customer.contact_person = request.form.get('contact_person', '').strip()
        customer.email = request.form.get('email', '').strip()
        customer.phone = request.form.get('phone', '').strip()
        customer.vat_number = request.form.get('vat_number', '').strip()
        customer.address = request.form.get('address', '').strip()
        customer.city = request.form.get('city', '').strip()
        customer.postal_code = request.form.get('postal_code', '').strip()
        customer.country = request.form.get('country', '').strip()
        customer.company_registration_no = request.form.get('company_registration_no', '').strip()
        customer.tax_id = request.form.get('tax_id', '').strip()
        customer.is_active = bool(request.form.get('is_active'))
        
        # Validate required fields
        if not customer.company_name or not customer.contact_person or not customer.email:
            return jsonify({'success': False, 'message': 'Company name, contact person, and email are required'})
        
        # Check email uniqueness (excluding current customer)
        existing_customer = Customer.query.filter(
            Customer.email == customer.email,
            Customer.id != customer_id
        ).first()
        
        if existing_customer:
            return jsonify({'success': False, 'message': 'Email already exists for another customer'})
        
        db.session.commit()
        
        return jsonify({
            'success': True, 
            'message': 'Customer updated successfully',
            'customer': {
                'company_name': customer.company_name,
                'contact_person': customer.contact_person,
                'email': customer.email,
                'phone': customer.phone,
                'is_active': customer.is_active
            }
        })
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error updating customer: {e}")
        return jsonify({'success': False, 'message': f'Error updating customer: {str(e)}'})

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

@app.route('/admin/delete-product/<int:product_id>', methods=['DELETE'])
@login_required
def delete_product(product_id):
    """Delete a specific product"""
    try:
        product = Product.query.get_or_404(product_id)
        product_name = product.product_name
        
        # Delete the product
        db.session.delete(product)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Product "{product_name}" has been deleted successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error deleting product {product_id}: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/delete-all-products', methods=['DELETE'])
@login_required
def delete_all_products():
    """Delete only products and upload records - preserve orders"""
    try:
        # Only delete products - preserve orders and order history
        products_count = Product.query.count()
        Product.query.delete()
        
        # Delete upload records
        CatalogUpload.query.delete()
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Deleted all {products_count} products and upload records (orders preserved)'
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
        
        # Get active catalogs for dropdown
        catalogs = CatalogUpload.query.filter_by(is_active=True).order_by(CatalogUpload.upload_date.desc()).all()
        
        # Calculate statistics
        total_products = len(products)
        avg_markup = sum(p.markup_percentage for p in products) / total_products if total_products > 0 else 0
        
        return render_template('admin_products.html',
                             products=products,
                             categories=categories,
                             catalogs=catalogs,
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
        image_url = request.form.get('image_url')
        catalog_id = request.form.get('catalog_id')
        is_best_seller = bool(request.form.get('is_best_seller'))
        
        # Validate required fields
        if not all([product_name, sku, category, sheet_name, selling_price, catalog_id]):
            flash('Please fill in all required fields including catalog selection', 'error')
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
        new_product.image_url = image_url
        new_product.catalog_id = int(catalog_id)
        new_product.is_best_seller = is_best_seller
        
        db.session.add(new_product)
        db.session.commit()
        
        flash(f'Product "{product_name}" added successfully!', 'success')
        
        return redirect(url_for('admin_products'))
        
    except ValueError as e:
        flash('Invalid price values. Please enter valid numbers.', 'error')
        return redirect(url_for('admin_products'))
    except Exception as e:
        logging.error(f"Error adding product: {e}")
        flash('Error adding product. Please try again.', 'error')
        return redirect(url_for('admin_products'))

@app.route('/admin/products/<int:product_id>/toggle-bestseller', methods=['POST'])
def toggle_bestseller(product_id):
    """Toggle best seller status for a product"""
    if not session.get('admin_logged_in'):
        return jsonify({'success': False, 'message': 'Access denied'}), 403
    
    try:
        product = Product.query.get(product_id)
        if not product:
            return jsonify({'success': False, 'message': 'Product not found'}), 404
        
        data = request.get_json()
        is_best_seller = data.get('is_best_seller', False)
        
        product.is_best_seller = is_best_seller
        db.session.commit()
        
        return jsonify({'success': True, 'is_best_seller': is_best_seller})
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error toggling best seller: {e}")
        return jsonify({'success': False, 'message': str(e)}), 500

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

# Banner Management Routes
@app.route('/admin/banners')
def admin_banners():
    """Admin banner management page"""
    # Check admin session
    if not session.get('admin_logged_in'):
        flash('Banner yönetimi için admin girişi gerekli', 'error')
        return redirect(url_for('admin_login'))
    
    banners = Banner.query.order_by(Banner.order_position.asc()).all()
    products = Product.query.order_by(Product.product_name.asc()).all()
    
    # Get categories for dropdown
    categories = db.session.query(Product.category).distinct().order_by(Product.category).all()
    categories = [cat[0] for cat in categories if cat[0]]
    
    return render_template('admin_banners_enhanced.html', banners=banners, products=products, categories=categories)

@app.route('/admin/banners/add', methods=['POST'])
def add_banner():
    """Add new banner"""
    # Check admin session
    if not session.get('admin_logged_in'):
        flash('Banner ekleme için admin girişi gerekli', 'error')
        return redirect(url_for('admin_login'))
    
    try:
        title = request.form.get('title')
        link_type = request.form.get('link_type', 'product')
        banner_image_url = request.form.get('banner_image_url')
        order_position = int(request.form.get('order_position', 1))
        
        # Handle different link types
        product_id = None
        filter_value = None
        selected_products = None
        
        if link_type == 'product':
            product_id = request.form.get('product_id')
            if not product_id:
                flash('Ürün seçimi gerekli', 'error')
                return redirect(url_for('admin_banners'))
        elif link_type == 'category':
            filter_value = request.form.get('filter_value')
            if not filter_value:
                flash('Kategori seçimi gerekli', 'error')
                return redirect(url_for('admin_banners'))
        elif link_type == 'multiple':
            selected_products = request.form.get('selected_products')
            if not selected_products:
                flash('En az bir ürün seçimi gerekli', 'error')
                return redirect(url_for('admin_banners'))
        
        if not all([title, banner_image_url]):
            flash('Başlık ve görsel URL gerekli', 'error')
            return redirect(url_for('admin_banners'))
        
        # Create new banner
        banner = Banner(
            title=title,
            link_type=link_type,
            product_id=product_id,
            filter_value=filter_value,
            selected_products=selected_products,
            banner_image_url=banner_image_url,
            order_position=order_position,
            is_active=True
        )
        
        db.session.add(banner)
        db.session.commit()
        
        flash('Banner başarıyla eklendi', 'success')
        return redirect(url_for('admin_banners'))
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error adding banner: {e}")
        flash(f'Banner eklenirken hata oluştu: {str(e)}', 'error')
        return redirect(url_for('admin_banners'))

@app.route('/admin/banners/<int:banner_id>/toggle', methods=['POST'])
@login_required
def toggle_banner_status(banner_id):
    """Toggle banner active status"""
    if not current_user.is_admin:
        return jsonify({'success': False, 'error': 'Admin access required'})
    
    try:
        banner = Banner.query.get_or_404(banner_id)
        banner.is_active = not banner.is_active
        banner.updated_at = datetime.utcnow()
        
        db.session.commit()
        
        return jsonify({'success': True, 'is_active': banner.is_active})
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error toggling banner status: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/banners/<int:banner_id>/delete', methods=['POST', 'DELETE'])
def delete_banner(banner_id):
    """Delete banner"""
    # Check admin session
    if not session.get('admin_logged_in'):
        return jsonify({'success': False, 'error': 'Admin access required'})
    
    try:
        banner = Banner.query.get_or_404(banner_id)
        db.session.delete(banner)
        db.session.commit()
        
        return jsonify({'success': True})
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error deleting banner: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/banners/<int:banner_id>/order', methods=['POST'])
def update_banner_order(banner_id):
    """Update banner order position"""
    if not session.get('admin_logged_in'):
        return jsonify({'success': False, 'error': 'Admin access required'})
    
    try:
        data = request.get_json()
        new_order = data.get('order_position')
        
        if not new_order or new_order < 1:
            return jsonify({'success': False, 'error': 'Geçersiz sıralama değeri'})
        
        banner = Banner.query.get_or_404(banner_id)
        banner.order_position = new_order
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Sıralama güncellendi'})
    except Exception as e:
        logging.error(f"Error updating banner order: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/banners/<int:banner_id>/move-up', methods=['POST'])
def move_banner_up(banner_id):
    """Move banner up in order"""
    if not session.get('admin_logged_in'):
        return jsonify({'success': False, 'error': 'Admin access required'})
    
    try:
        banner = Banner.query.get_or_404(banner_id)
        current_order = banner.order_position
        
        if current_order <= 1:
            return jsonify({'success': False, 'error': 'Banner zaten en üstte'})
        
        # Find banner above this one
        above_banner = Banner.query.filter_by(order_position=current_order - 1).first()
        
        if above_banner:
            # Swap positions
            above_banner.order_position = current_order
            banner.order_position = current_order - 1
        else:
            # Just move up
            banner.order_position = current_order - 1
        
        db.session.commit()
        return jsonify({'success': True, 'message': 'Banner yukarı taşındı'})
        
    except Exception as e:
        logging.error(f"Error moving banner up: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/banners/<int:banner_id>/move-down', methods=['POST'])
def move_banner_down(banner_id):
    """Move banner down in order"""
    if not session.get('admin_logged_in'):
        return jsonify({'success': False, 'error': 'Admin access required'})
    
    try:
        banner = Banner.query.get_or_404(banner_id)
        current_order = banner.order_position
        
        # Find max order position
        max_order = db.session.query(db.func.max(Banner.order_position)).scalar() or 1
        
        if current_order >= max_order:
            return jsonify({'success': False, 'error': 'Banner zaten en altta'})
        
        # Find banner below this one
        below_banner = Banner.query.filter_by(order_position=current_order + 1).first()
        
        if below_banner:
            # Swap positions
            below_banner.order_position = current_order
            banner.order_position = current_order + 1
        else:
            # Just move down
            banner.order_position = current_order + 1
        
        db.session.commit()
        return jsonify({'success': True, 'message': 'Banner aşağı taşındı'})
        
    except Exception as e:
        logging.error(f"Error moving banner down: {e}")
        return jsonify({'success': False, 'error': str(e)})

# Add banner edit route
@app.route('/admin/banners/<int:banner_id>/edit', methods=['GET', 'POST'])
def admin_banners_edit(banner_id):
    """Edit banner"""
    # Check admin session
    if not session.get('admin_logged_in'):
        return jsonify({'success': False, 'error': 'Admin access required'})
    
    banner = Banner.query.get_or_404(banner_id)
    
    if request.method == 'GET':
        # Return banner data for editing
        return jsonify({
            'success': True,
            'banner': {
                'id': banner.id,
                'title': banner.title,
                'link_type': banner.link_type,
                'product_id': banner.product_id,
                'filter_value': banner.filter_value,
                'selected_products': banner.selected_products,
                'banner_image_url': banner.banner_image_url,
                'order_position': banner.order_position,
                'is_active': banner.is_active
            }
        })
    
    elif request.method == 'POST':
        # Update banner
        try:
            banner.title = request.form.get('title')
            banner.link_type = request.form.get('link_type', 'product')
            banner.banner_image_url = request.form.get('banner_image_url')
            banner.order_position = int(request.form.get('order_position', 1))
            
            # Handle different link types
            banner.product_id = None
            banner.filter_value = None
            banner.selected_products = None
            
            if banner.link_type == 'product':
                banner.product_id = request.form.get('product_id')
            elif banner.link_type == 'category':
                banner.filter_value = request.form.get('filter_value')
            elif banner.link_type == 'multiple':
                banner.selected_products = request.form.get('selected_products')
            
            db.session.commit()
            
            flash('Banner başarıyla güncellendi', 'success')
            return redirect(url_for('admin_banners'))
            
        except Exception as e:
            db.session.rollback()
            logging.error(f"Error updating banner: {e}")
            flash(f'Banner güncellenirken hata oluştu: {str(e)}', 'error')
            return redirect(url_for('admin_banners'))

# Banner Excel Upload System
@app.route('/admin/banners/excel')
@login_required
def admin_banners_excel():
    """Banner Excel upload page"""
    if not current_user.is_admin:
        flash('Bu sayfaya erişim yetkiniz yok', 'error')
        return redirect(url_for('index'))
    return render_template('admin_banners_excel.html')

@app.route('/admin/banners/template/download')
@login_required
def download_banner_template():
    """Download banner Excel template"""
    if not current_user.is_admin:
        return jsonify({'error': 'Admin access required'}), 403
    
    try:
        # Create banner template
        data = {
            'Banner Adı': ['Homend Ürünleri', 'MUG Kategorisi', 'Best Sellers', 'Öne Çıkan Ürün'],
            'Banner Türü': ['multiple', 'category', 'bestsellers', 'product'],
            'Hedef Değer': ['1,2,3,4,5', 'MUG', '', '123'],
            'Görsel URL': [
                'https://cdn.shopify.com/s/files/1/0773/0718/3381/files/banner1.jpg',
                'https://cdn.shopify.com/s/files/1/0773/0718/3381/files/banner2.jpg',
                'https://cdn.shopify.com/s/files/1/0773/0718/3381/files/banner3.jpg',
                'https://cdn.shopify.com/s/files/1/0773/0718/3381/files/banner4.jpg'
            ],
            'Sıralama': [1, 2, 3, 4]
        }
        
        df = pd.DataFrame(data)
        
        # Create Excel file in memory
        from io import BytesIO
        output = BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='Banners', index=False)
        
        output.seek(0)
        
        return send_file(
            output,
            mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
            as_attachment=True,
            download_name='banner_template.xlsx'
        )
        
    except Exception as e:
        logging.error(f"Error creating banner template: {e}")
        flash('Template oluşturulurken hata oluştu', 'error')
        return redirect(url_for('admin_banners_excel'))

# Customer-Catalog Management Routes
@app.route('/admin/catalog-management')
def admin_catalog_management():
    """Customer-Catalog assignment management page"""
    if not session.get('admin_logged_in'):
        flash('Katalog yönetimi için admin girişi gerekli', 'error')
        return redirect(url_for('admin_login'))
    
    # Get all catalogs with their assignments
    catalogs = CatalogUpload.query.order_by(CatalogUpload.upload_date.desc()).all()
    customers = Customer.query.filter_by(is_admin=False).order_by(Customer.company_name).all()
    assignments = CustomerCatalogAssignment.query.filter_by(is_active=True).all()
    
    # Calculate total products across all catalogs
    total_products = db.session.query(db.func.count(Product.id)).scalar() or 0
    
    return render_template('admin_catalog_management.html', 
                         catalogs=catalogs, 
                         customers=customers, 
                         assignments=assignments,
                         total_products=total_products)

@app.route('/admin/catalog/upload-with-name', methods=['POST'])
def upload_catalog_with_name():
    """Upload a new catalog with proper naming"""
    if not session.get('admin_logged_in'):
        return jsonify({'success': False, 'error': 'Admin access required'})
    
    try:
        catalog_name = request.form.get('catalog_name')
        notes = request.form.get('notes', '')
        
        if 'file' not in request.files:
            flash('Dosya seçilmedi', 'error')
            return redirect(url_for('admin_catalog_management'))
        
        file = request.files['file']
        if file.filename == '':
            flash('Dosya seçilmedi', 'error')
            return redirect(url_for('admin_catalog_management'))
        
        if not catalog_name:
            flash('Katalog adı gerekli', 'error')
            return redirect(url_for('admin_catalog_management'))
        
        # Process Excel file
        df = pd.read_excel(file)
        
        # Create catalog upload record
        catalog_upload = CatalogUpload(
            filename=file.filename,
            catalog_name=catalog_name,
            uploaded_by='admin',
            products_count=len(df),
            notes=notes
        )
        db.session.add(catalog_upload)
        db.session.flush()  # Get catalog ID
        
        # Process products and link to catalog
        products_added = 0
        for _, row in df.iterrows():
            try:
                # Parse product data
                sku = str(row.get('SKU NO', '')).strip()
                product_name = str(row.get('SKU ADI', '')).strip()
                category = str(row.get('Category', '')).strip()
                selling_price = float(row.get('Selling Price', 0))
                purchase_price = float(row.get('Purchase Price', 0)) if pd.notna(row.get('Purchase Price')) else None
                product_link = str(row.get('Link', '')).strip()
                image_url = str(row.get('Image Link', '')).strip()
                
                if not all([sku, product_name, category, selling_price]):
                    continue
                
                # Calculate markup
                markup_percentage = 0
                if purchase_price and purchase_price > 0:
                    markup_percentage = ((selling_price / purchase_price) - 1) * 100
                
                # Create product linked to catalog
                product = Product(
                    sku=sku + f"_{catalog_upload.id}",  # Ensure unique SKU per catalog
                    product_name=product_name,
                    category=category,
                    sheet_name='Import',
                    suggested_selling_price=selling_price,
                    purchase_price=purchase_price,
                    markup_percentage=markup_percentage,
                    product_link=product_link,
                    image_url=image_url,
                    catalog_id=catalog_upload.id
                )
                
                db.session.add(product)
                products_added += 1
                
            except Exception as e:
                logging.error(f"Error processing product {sku}: {e}")
                continue
        
        catalog_upload.products_count = products_added
        db.session.commit()
        
        flash(f'Katalog "{catalog_name}" başarıyla yüklendi. {products_added} ürün eklendi.', 'success')
        return redirect(url_for('admin_catalog_management'))
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error uploading catalog: {e}")
        flash(f'Katalog yüklenirken hata oluştu: {str(e)}', 'error')
        return redirect(url_for('admin_catalog_management'))

@app.route('/admin/catalog/assign', methods=['POST'])
def assign_catalog_to_customer():
    """Assign a catalog to a customer"""
    if not session.get('admin_logged_in'):
        return jsonify({'success': False, 'error': 'Admin access required'})
    
    try:
        catalog_id = request.form.get('catalog_id')
        customer_id = request.form.get('customer_id')
        notes = request.form.get('notes', '')
        
        if not catalog_id or not customer_id:
            flash('Katalog ve müşteri seçimi gerekli', 'error')
            return redirect(url_for('admin_catalog_management'))
        
        # Check if assignment already exists
        existing = CustomerCatalogAssignment.query.filter_by(
            customer_id=customer_id, 
            catalog_id=catalog_id
        ).first()
        
        if existing:
            if existing.is_active:
                flash('Bu müşteri-katalog ataması zaten mevcut', 'warning')
            else:
                existing.is_active = True
                existing.assigned_date = datetime.utcnow()
                existing.notes = notes
                db.session.commit()
                flash('Mevcut atama yeniden aktifleştirildi', 'success')
        else:
            assignment = CustomerCatalogAssignment(
                customer_id=customer_id,
                catalog_id=catalog_id,
                assigned_by='admin',
                notes=notes
            )
            db.session.add(assignment)
            db.session.commit()
            flash('Katalog müşteriye başarıyla atandı', 'success')
        
        return redirect(url_for('admin_catalog_management'))
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error assigning catalog: {e}")
        flash(f'Atama yapılırken hata oluştu: {str(e)}', 'error')
        return redirect(url_for('admin_catalog_management'))

@app.route('/admin/catalog/assignment/<int:assignment_id>/remove', methods=['POST'])
def remove_catalog_assignment(assignment_id):
    """Remove catalog assignment from customer"""
    if not session.get('admin_logged_in'):
        return jsonify({'success': False, 'error': 'Admin access required'})
    
    try:
        assignment = CustomerCatalogAssignment.query.get_or_404(assignment_id)
        assignment.is_active = False
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Atama başarıyla kaldırıldı'})
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error removing assignment: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/catalog/<int:catalog_id>/delete', methods=['DELETE'])
def delete_catalog(catalog_id):
    """Delete catalog and all its products"""
    if not session.get('admin_logged_in'):
        return jsonify({'success': False, 'error': 'Admin access required'})
    
    try:
        catalog = CatalogUpload.query.get_or_404(catalog_id)
        
        # First, delete all banners that reference products in this catalog
        product_ids = [p.id for p in Product.query.filter_by(catalog_id=catalog_id).all()]
        if product_ids:
            Banner.query.filter(Banner.product_id.in_(product_ids)).delete()
        
        # Delete all products belonging to this catalog
        Product.query.filter_by(catalog_id=catalog_id).delete()
        
        # Delete all assignments for this catalog
        CustomerCatalogAssignment.query.filter_by(catalog_id=catalog_id).delete()
        
        # Delete the catalog itself
        db.session.delete(catalog)
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Katalog ve tüm ürünleri başarıyla silindi'})
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error deleting catalog: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/catalog/<int:catalog_id>/edit', methods=['POST'])
def edit_catalog(catalog_id):
    """Edit catalog name"""
    if not session.get('admin_logged_in'):
        return jsonify({'success': False, 'error': 'Admin access required'})
    
    try:
        data = request.get_json()
        catalog_name = data.get('catalog_name', '').strip()
        
        if not catalog_name:
            return jsonify({'success': False, 'error': 'Katalog adı gerekli'})
        
        catalog = CatalogUpload.query.get_or_404(catalog_id)
        catalog.catalog_name = catalog_name
        db.session.commit()
        
        return jsonify({'success': True, 'message': 'Katalog adı güncellendi'})
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error editing catalog: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/banners/upload', methods=['POST'])
@login_required
def upload_banner_excel():
    """Upload banners from Excel file"""
    if not current_user.is_admin:
        flash('Bu işlem için admin yetkisi gerekli', 'error')
        return redirect(url_for('index'))
    
    try:
        if 'file' not in request.files:
            flash('Dosya seçilmedi', 'error')
            return redirect(url_for('admin_banners_excel'))
        
        file = request.files['file']
        if file.filename == '':
            flash('Dosya seçilmedi', 'error')
            return redirect(url_for('admin_banners_excel'))
        
        if not file or not allowed_file(file.filename):
            flash('Geçersiz dosya formatı. Excel dosyası yükleyin.', 'error')
            return redirect(url_for('admin_banners_excel'))
        
        # Read Excel file
        df = pd.read_excel(file)
        
        # Validate columns
        required_columns = ['Banner Adı', 'Banner Türü', 'Hedef Değer', 'Görsel URL', 'Sıralama']
        if not all(col in df.columns for col in required_columns):
            flash(f'Excel dosyasında gerekli kolonlar eksik: {required_columns}', 'error')
            return redirect(url_for('admin_banners_excel'))
        
        banners_added = 0
        
        # Process each row
        for index, row in df.iterrows():
            try:
                title = str(row['Banner Adı']).strip()
                link_type = str(row['Banner Türü']).strip().lower()
                target_value = str(row['Hedef Değer']).strip() if pd.notna(row['Hedef Değer']) else ''
                image_url = str(row['Görsel URL']).strip()
                order_position = int(row['Sıralama']) if pd.notna(row['Sıralama']) else 1
                
                if not all([title, link_type, image_url]):
                    continue
                
                # Validate link type
                if link_type not in ['product', 'category', 'bestsellers', 'multiple']:
                    continue
                
                # Set appropriate fields based on link type
                product_id = None
                filter_value = None
                selected_products = None
                
                if link_type == 'product' and target_value:
                    product_id = int(target_value)
                elif link_type == 'category' and target_value:
                    filter_value = target_value
                elif link_type == 'multiple' and target_value:
                    selected_products = target_value
                
                # Create banner
                banner = Banner(
                    title=title,
                    link_type=link_type,
                    product_id=product_id,
                    filter_value=filter_value,
                    selected_products=selected_products,
                    banner_image_url=image_url,
                    order_position=order_position,
                    is_active=True
                )
                
                db.session.add(banner)
                banners_added += 1
                
            except Exception as e:
                logging.error(f"Error processing banner row {index}: {e}")
                continue
        
        db.session.commit()
        
        flash(f'{banners_added} banner başarıyla eklendi', 'success')
        return redirect(url_for('admin_banners'))
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error uploading banner Excel: {e}")
        flash(f'Excel yükleme hatası: {str(e)}', 'error')
        return redirect(url_for('admin_banners_excel'))

# Products search API for both banner and order management

@app.route('/admin/catalog/<int:catalog_id>/toggle-public', methods=['POST'])
def toggle_catalog_public_status(catalog_id):
    """Toggle catalog public status (Tüm Herkes - Everyone)"""
    if not session.get('admin_logged_in'):
        return jsonify({'success': False, 'error': 'Admin access required'})
    
    try:
        data = request.get_json()
        is_public = data.get('is_public', False)
        
        catalog = CatalogUpload.query.get_or_404(catalog_id)
        catalog.is_public = bool(is_public)
        db.session.commit()
        
        status_text = "genel erişime açıldı" if is_public else "genel erişimden kaldırıldı"
        logging.info(f"Catalog {catalog.catalog_name} {status_text}")
        
        return jsonify({
            'success': True, 
            'is_public': catalog.is_public,
            'message': f"Katalog {status_text}"
        })
    except Exception as e:
        logging.error(f"Error toggling catalog public status: {e}")
        return jsonify({'success': False, 'error': str(e)})


@app.route('/admin/catalog/<int:catalog_id>/toggle-status', methods=['POST'])
def toggle_catalog_status(catalog_id):
    """Toggle catalog active/inactive status"""
    if not session.get('admin_logged_in'):
        return jsonify({'success': False, 'error': 'Admin access required'})
    
    try:
        data = request.get_json()
        is_active = data.get('is_active', False)
        
        catalog = CatalogUpload.query.get_or_404(catalog_id)
        old_status = catalog.is_active
        catalog.is_active = bool(is_active)
        db.session.commit()
        
        status_text = "aktifleştirildi" if is_active else "duraklatıldı"
        logging.info(f"Catalog {catalog.catalog_name} {status_text} (was: {old_status}, now: {is_active})")
        
        return jsonify({
            'success': True, 
            'is_active': catalog.is_active,
            'message': f"Katalog {status_text}"
        })
    except Exception as e:
        logging.error(f"Error toggling catalog status: {e}")
        return jsonify({'success': False, 'error': str(e)})

@app.route('/admin/customers/create', methods=['POST'])
def admin_create_customer():
    """Admin creates a new customer account"""
    if not session.get('admin_logged_in'):
        return jsonify({'success': False, 'error': 'Admin access required'})
    
    try:
        data = request.get_json()
        company_name = data.get('company_name', '').strip()
        username = data.get('username', '').strip()
        password = data.get('password', '').strip()
        
        # Validation
        if not all([company_name, username, password]):
            return jsonify({'success': False, 'error': 'Şirket adı, kullanıcı adı ve şifre gerekli'})
        
        if len(password) < 6:
            return jsonify({'success': False, 'error': 'Şifre en az 6 karakter olmalı'})
        
        # Check if temp email already exists
        temp_email = username + '@temp.local'
        existing_customer = Customer.query.filter_by(email=temp_email).first()
        if existing_customer:
            return jsonify({'success': False, 'error': 'Bu kullanıcı adı zaten kullanılıyor'})
        
        # Create customer with minimal required fields
        from werkzeug.security import generate_password_hash
        customer = Customer(
            company_name=company_name,
            email=username + '@temp.local',  # Temporary email, customer will update
            password_hash=generate_password_hash(password),
            contact_person='',  # Will be filled by customer later
            phone='',  # Will be filled by customer later
            is_admin=False,
            is_active=True,
            profile_completed=False  # Mark as incomplete so customer fills remaining fields
        )
        
        db.session.add(customer)
        db.session.commit()
        
        return jsonify({
            'success': True, 
            'message': f'Müşteri hesabı oluşturuldu: {company_name}',
            'customer_id': customer.id,
            'login_credentials': {
                'username': username,
                'password': password,
                'company_name': company_name
            }
        })
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Error creating customer: {e}")
        return jsonify({'success': False, 'error': str(e)})

        message = data.get('message', '').strip()
        sku = data.get('sku', None)
        language = data.get('language', 'tr')
        session_id = data.get('session_id', None)
        user_id = data.get('user_id', None)
        response_format = data.get('response_format', 'text')
        
        # Debug logging
        logging.info(f"Enhanced chat request: message='{message}', language='{language}', session_id='{session_id}', format='{response_format}'")
        
        if not message:
            error_msg = 'Lütfen bir mesaj girin' if language == 'tr' else 'Please provide a message'
            return jsonify({'success': False, 'response': error_msg})
        
        # Get customer profile if user is authenticated
        customer_profile = None
        if current_user.is_authenticated and not current_user.is_admin:
            customer_profile = {
                'name': current_user.contact_person,
                'company': current_user.company_name,
                'email': current_user.email,
                'language': language
            }
            # Use current user ID if not provided
            if not user_id:
                user_id = str(current_user.id)
        
        # Import enhanced chatbot service
        from chatbot_service import process_chat_request
        
        # Process with enhanced parameters
        result = process_chat_request(
            message=message,
            sku=sku,
            language=language,
            session_id=session_id,
            user_id=user_id,
            response_format=response_format,
            customer_profile=customer_profile
        )
        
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
@admin_required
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
            'dispatched': [],
            'cancelled': []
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
@admin_required
def admin_review_order(order_id):
    """Admin order review and edit page"""
    try:
        order = Order.query.filter_by(order_id=order_id).first()
        if not order:
            flash('Order not found', 'error')
            return redirect(url_for('admin_order_management'))
        
        # Explicitly load order items and their products
        order_items = db.session.query(OrderItem).filter(OrderItem.order_id == order.id).all()
        
        # For each order item, explicitly load the product data
        for item in order_items:
            if item.product_id:
                product = db.session.query(Product).filter(Product.id == item.product_id).first()
                if product:
                    item.product = product
        
        order.order_items = order_items
        
        # Calculate purchase price based total for admin view
        # If order_items exist, calculate from items; otherwise use stored total_value
        if order.order_items:
            purchase_total = 0
            for item in order.order_items:
                if item.product and item.product.purchase_price:
                    purchase_total += float(item.product.purchase_price) * item.quantity
            order.purchase_total = purchase_total
        else:
            # No items yet - use the stored total_value from when order was created
            order.purchase_total = float(order.total_value) if order.total_value else 0
        
        logging.info(f"Order {order_id} purchase_total calculated: {order.purchase_total}")
        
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
        import traceback
        logging.error(f"Traceback: {traceback.format_exc()}")
        flash('Error loading order', 'error')
        return redirect(url_for('admin_order_management'))




@app.route('/admin/order/<order_id>/proforma')
@login_required
def admin_proforma_print(order_id):
    """Generate printable proforma invoice"""
    try:
        # Check admin access
        if not current_user.is_admin:
            flash('Admin access required', 'error')
            return redirect(url_for('index'))
        
        # Get order details with safe database query to prevent encoding issues
        order = db.session.query(Order).filter(Order.order_id == order_id).first()
        if not order:
            flash('Order not found', 'error')
            return redirect(url_for('admin_order_management'))
        
        # Force load ALL related data to prevent lazy loading database issues
        order_items = db.session.query(OrderItem).filter(OrderItem.order_id == order.id).all()
        
        # For each order item, force load the product data
        for item in order_items:
            if item.product_id:
                product = db.session.query(Product).filter(Product.id == item.product_id).first()
                if product:
                    item.product = product
        
        order.order_items = order_items
        
        # Force load customer data completely
        customer = db.session.query(Customer).filter(Customer.id == order.customer_id).first()
        order.customer = customer
        
        # Convert Decimal to float for template calculations
        order.total_value = float(order.total_value) if order.total_value else 0.0
        
        # Convert order item prices to float
        for item in order.order_items:
            item.unit_price = float(item.unit_price) if item.unit_price else 0.0
            item.subtotal = float(item.subtotal) if item.subtotal else 0.0
        
        # Import timedelta for template
        from datetime import timedelta
        
        return render_template('admin/proforma_print.html', 
                             order=order, 
                             timedelta=timedelta,
                             now=datetime.now)
        
    except Exception as e:
        logging.error(f"Error generating proforma: {e}")
        flash('Error generating proforma invoice', 'error')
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

@app.route('/admin/products/search')
def admin_products_search():
    """Unified API endpoint for product search in admin panels"""
    # Check admin access
    is_admin = (session.get('admin_logged_in') == True or 
                (hasattr(current_user, 'is_authenticated') and 
                 current_user.is_authenticated and 
                 getattr(current_user, 'is_admin', False)))
    
    if not is_admin:
        return jsonify({'success': False, 'error': 'Admin access required'})
    
    try:
        # Support both 'q' and 'search' parameters for different use cases
        query_param = request.args.get('q', request.args.get('search', '')).strip()
        
        if len(query_param) < 2:
            return jsonify({'success': True, 'products': []})
        
        # Search products by name or SKU
        products = Product.query.filter(
            db.or_(
                Product.product_name.ilike(f'%{query_param}%'),
                Product.sku.ilike(f'%{query_param}%')
            )
        ).limit(50).all()
        
        products_data = []
        for product in products:
            products_data.append({
                'id': product.id,
                'product_name': product.product_name,
                'sku': product.sku,
                'category': product.category,
                'purchase_price': float(product.purchase_price) if product.purchase_price else 0.0,
                'suggested_selling_price': float(product.suggested_selling_price) if product.suggested_selling_price else 0,
                'markup_percentage': float(product.markup_percentage) if product.markup_percentage else 0,
                'stock': product.stock
            })
        
        return jsonify({'success': True, 'products': products_data})
    except Exception as e:
        print(f"Error searching products: {e}")
        return jsonify({'success': False, 'error': 'Search failed'})

@app.route('/admin/order/<order_id>/update-items', methods=['POST'])
def admin_update_order_items(order_id):
    if not session.get('admin_logged_in'):
        return jsonify({'success': False, 'error': 'Access denied'})
    
    try:
        data = request.get_json()
        order_items_data = data.get('order_items', [])
        
        # Get the order
        order = Order.query.filter_by(order_id=order_id).first()
        if not order:
            return jsonify({'success': False, 'error': 'Order not found'})
        
        try:
            # Delete existing order items with batch delete for memory efficiency
            db.session.query(OrderItem).filter_by(order_id=order.id).delete()
            db.session.flush()  # Ensure deletion is processed
            
            # Add new order items with memory optimization for large orders
            total_value = 0
            batch_size = 50  # Process items in batches to prevent memory overflow
            order_items_batch = []
            
            for i, item_data in enumerate(order_items_data):
                try:
                    # Use safe database query with proper encoding
                    product_id = int(item_data['product_id'])
                    product = db.session.query(Product).filter(Product.id == product_id).first()
                    if not product:
                        logging.error(f"Product not found: {product_id}")
                        continue
                        
                    # Use product purchase_price if unit_price not provided
                    unit_price = item_data.get('unit_price')
                    if not unit_price or unit_price <= 0:
                        unit_price = product.purchase_price
                    
                    quantity = int(item_data['quantity'])
                    if quantity <= 0:
                        continue
                        
                    subtotal = float(unit_price) * quantity
                    
                    # Create new order item
                    order_item = OrderItem(
                        order_id=order.id,
                        product_id=product.id,
                        quantity=quantity,
                        unit_price=Decimal(str(unit_price)),
                        subtotal=Decimal(str(subtotal))
                    )
                    
                    total_value += subtotal
                    order_items_batch.append(order_item)
                    
                    # Batch commit every 50 items to prevent memory issues
                    if len(order_items_batch) >= batch_size:
                        db.session.add_all(order_items_batch)
                        db.session.flush()
                        order_items_batch = []
                        logging.info(f"Processed batch of {batch_size} items for order {order_id}")
                    
                except (ValueError, TypeError) as item_error:
                    logging.error(f"Error processing item {item_data}: {item_error}")
                    continue
            
            # Add remaining items in final batch
            if order_items_batch:
                db.session.add_all(order_items_batch)
                db.session.flush()
                logging.info(f"Processed final batch of {len(order_items_batch)} items for order {order_id}")
        except Exception as delete_error:
            logging.error(f"Error deleting existing items: {delete_error}")
            db.session.rollback()
            return jsonify({'success': False, 'error': f'Delete failed: {str(delete_error)}'})
        
        # Update order metadata BEFORE commit
        order.total_value = Decimal(str(total_value))
        order.updated_at = datetime.now()
        
        # Check if we should keep current status (for draft saves)
        keep_status = data.get('keep_status', False)
        if not keep_status:
            order.status = 'customer_approval'  # Send to customer for approval
        
        try:
            
            # Commit all changes
            db.session.commit()
            logging.info(f"Order {order_id} successfully updated with {len(order_items_data)} items")
            return jsonify({'success': True, 'message': 'Order updated and sent to customer for approval'})
        except Exception as commit_error:
            logging.error(f"Database commit error: {commit_error}")
            db.session.rollback()
            return jsonify({'success': False, 'error': f'Database error: {str(commit_error)}'})
        
    except Exception as e:
        db.session.rollback()
        logging.error(f"Critical error updating order items: {e}")
        return jsonify({'success': False, 'error': f'Update failed: {str(e)}'})

@app.route('/admin/order/<order_id>/cancel', methods=['POST'])
@login_required
def admin_cancel_order(order_id):
    """Admin cancel order functionality"""
    try:
        order = Order.query.filter_by(order_id=order_id).first()
        if not order:
            return jsonify({'error': 'Order not found'}), 404
        
        # Check if order can be cancelled (not already dispatched)
        if order.status == 'dispatched':
            return jsonify({'error': 'Cannot cancel dispatched orders'}), 400
        
        data = request.get_json()
        cancel_reason = data.get('cancel_reason', 'Cancelled by admin')
        
        # Record status change in history
        status_history = OrderStatusHistory(
            order_id=order.id,
            previous_status=order.status,
            new_status='cancelled',
            changed_by='admin',
            change_reason=cancel_reason
        )
        
        # Update order status
        order.status = 'cancelled'
        order.admin_notes = f"CANCELLED: {cancel_reason}"
        order.updated_at = datetime.utcnow()
        
        db.session.add(status_history)
        db.session.commit()
        
        # Send email notification to customer about cancellation
        try:
            from brevo_email_service import send_order_status_notification
            send_order_status_notification(order, cancel_reason)
        except Exception as email_error:
            logging.error(f"Failed to send cancellation email: {email_error}")
        
        return jsonify({'success': True, 'message': 'Order cancelled successfully'})
        
    except Exception as e:
        logging.error(f"Error cancelling order: {e}")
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




@app.route("/complete-profile", methods=["GET", "POST"])
@login_required
def complete_profile():
    """Customer completes their profile after admin creation"""
    if current_user.profile_completed:
        flash("Profile already completed", "info")
        return redirect(url_for("customer_dashboard"))
    
    if request.method == "POST":
        email = request.form.get("email", "").strip()
        contact_person = request.form.get("contact_person", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        
        # Validation
        if not all([email, contact_person, phone, address]):
            flash("Lütfen tüm alanları doldurun", "error")
            return render_template("auth/complete_profile.html")
        
        # Simple email validation
        if "@" not in email or "." not in email:
            flash("Geçerli bir email adresi girin", "error")
            return render_template("auth/complete_profile.html")
        
        # Check if email already exists
        existing_customer = Customer.query.filter(
            Customer.email == email, 
            Customer.id != current_user.id
        ).first()
        if existing_customer:
            flash("Bu email adresi başka bir hesap tarafından kullanılıyor", "error")
            return render_template("auth/complete_profile.html")
        
        try:
            # Update customer profile
            current_user.email = email
            current_user.contact_person = contact_person
            current_user.phone = phone
            current_user.address = address
            current_user.profile_completed = True
            current_user.updated_at = datetime.utcnow()
            
            db.session.commit()
            flash("Profil başarıyla tamamlandı! Hoş geldiniz.", "success")
            return redirect(url_for("customer_dashboard"))
            
        except Exception as e:
            db.session.rollback()
            logging.error(f"Error completing profile: {e}")
            flash("Profil güncellenirken hata oluştu", "error")
    
    return render_template("auth/complete_profile.html")


# Stock Management Routes
@app.route('/admin/stock-upload', methods=['GET', 'POST'])
@app.route('/admin/stock_management', methods=['GET', 'POST'])  # Alternative route
@admin_required
def admin_stock_upload():
    """Stock management and upload page"""
    try:
        if request.method == 'POST':
            if 'stock_file' not in request.files:
                flash('No file selected', 'error')
                return redirect(request.url)
            
            file = request.files['stock_file']
            if file.filename == '':
                flash('No file selected', 'error')
                return redirect(request.url)
            
            if file and file.filename and file.filename.lower().endswith(('.xlsx', '.xls')):
                try:
                    from werkzeug.utils import secure_filename
                    import tempfile
                    
                    # Save to temporary file
                    filename = secure_filename(file.filename or 'uploaded_stock.xlsx')
                    
                    # Create temp file
                    with tempfile.NamedTemporaryFile(delete=False, suffix='.xlsx') as temp_file:
                        file.save(temp_file.name)
                        temp_path = temp_file.name
                    
                    # Import stock data using SIMPLE StockManager
                    from simple_stock_manager import simple_stock_upload
                    result = simple_stock_upload(temp_path, 'admin')
                    
                    # Clean up temp file
                    try:
                        os.remove(temp_path)
                    except:
                        pass
                    
                    if result['success']:
                        flash(f'Stock imported! Updated: {result["updated"]}, New: {result["new"]}, Total: {result["total_processed"]}', 'success')
                    else:
                        flash(f'Import failed: {result["message"]}', 'error')
                    
                    return redirect(url_for('admin_stock_upload'))
                    
                except Exception as e:
                    logging.error(f'Error importing stock data: {e}')
                    flash(f'Error importing stock data: {str(e)}', 'error')
                    return redirect(request.url)
            else:
                flash('Please upload an Excel file (.xlsx or .xls)', 'error')
                return redirect(request.url)
        
        # GET request - show stock management page
        try:
            from models import Stock
            from stock_manager import StockManager
            
            # Get all stocks
            stocks = Stock.query.all()
            
            # Get stock summary with error handling
            try:
                stock_summary = StockManager.get_stock_summary()
            except Exception as e:
                logging.warning(f'Error getting stock summary: {e}')
                stock_summary = {
                    'total_products': len(stocks),
                    'in_stock': 0,
                    'low_stock': 0,
                    'out_of_stock': 0
                }
            
            # Get out of stock and low stock items for alerts
            out_of_stock = Stock.query.filter_by(quantity=0).all()
            low_stock = Stock.query.filter(Stock.quantity > 0, Stock.quantity <= 5).all()
            
            return render_template('admin/stock_management.html', 
                                 stocks=stocks, 
                                 stock_summary=stock_summary,
                                 out_of_stock=out_of_stock,
                                 low_stock=low_stock)
        except Exception as inner_e:
            logging.error(f'Error preparing stock management data: {inner_e}')
            # Provide minimal data to avoid template errors
            return render_template('admin/stock_management.html', 
                                 stocks=[], 
                                 stock_summary={'total_products': 0, 'in_stock': 0, 'low_stock': 0, 'out_of_stock': 0},
                                 out_of_stock=[],
                                 low_stock=[])
    except Exception as e:
        logging.error(f'Error in stock management page: {e}')
        import traceback
        traceback.print_exc()
        flash('Error loading stock management page', 'error')
        return redirect(url_for('admin_dashboard'))

@app.route('/admin/download-stock-template')
@admin_required
def download_stock_template():
    """Download a stock template with all product SKUs and empty quantity columns"""
    try:
        import pandas as pd
        from io import BytesIO
        from flask import make_response
        
        # Get all unique SKUs from the products in the database
        all_products = []
        
        # Get all Excel files from data directory
        data_dir = 'data'
        excel_files = []
        if os.path.exists(data_dir):
            for file in os.listdir(data_dir):
                if file.endswith(('.xlsx', '.xls')):
                    excel_files.append(file)
        
        for file_name in excel_files:
            file_path = os.path.join(data_dir, file_name)
            if os.path.exists(file_path):
                try:
                    df = pd.read_excel(file_path, sheet_name=None)
                    for sheet_name, sheet_df in df.items():
                        # Find SKU column (support Turkish column names) - prioritize SKU NO over SKU ADI
                        sku_column = None
                        name_column = None
                        
                        # First pass - look for SKU NO (actual SKU codes)
                        for col in sheet_df.columns:
                            col_upper = str(col).upper()
                            if 'SKU NO' in col_upper or 'SKU_NO' in col_upper:
                                sku_column = col
                                break
                        
                        # If no SKU NO found, look for other SKU patterns
                        if not sku_column:
                            for col in sheet_df.columns:
                                col_upper = str(col).upper()
                                if any(keyword in col_upper for keyword in ['SKU', 'PRODUCT_CODE', 'CODE', 'ITEM', 'PRODUCT_ID']):
                                    sku_column = col
                                    break
                        
                        if sku_column:
                            # Get product names - prioritize SKU ADI for product names
                            for col in sheet_df.columns:
                                col_upper = str(col).upper()
                                if 'SKU ADI' in col_upper or 'SKU_ADI' in col_upper:
                                    name_column = col
                                    break
                            
                            # If no SKU ADI found, look for other name columns
                            if not name_column:
                                for col in sheet_df.columns:
                                    col_upper = str(col).upper()
                                    if any(keyword in col_upper for keyword in ['PRODUCT_NAME', 'NAME', 'TITLE', 'PRODUCT']):
                                        name_column = col
                                        break
                            
                            for _, row in sheet_df.iterrows():
                                sku = str(row[sku_column]).strip()
                                name = str(row[name_column]).strip() if name_column else ''
                                
                                if sku and sku != 'nan' and sku != '' and len(sku) > 0:
                                    all_products.append({
                                        'SKU': sku,
                                        'Product Name': name if name and name != 'nan' else '',
                                        'Quantity': ''  # Empty quantity column
                                    })
                except Exception as e:
                    logging.warning(f"Could not read {file_name}: {e}")
        
        # Remove duplicates based on SKU
        seen_skus = set()
        unique_products = []
        for product in all_products:
            if product['SKU'] not in seen_skus:
                seen_skus.add(product['SKU'])
                unique_products.append(product)
        
        # If no products found, create a sample template
        if not unique_products:
            unique_products = [
                {'SKU': 'SAMPLE-001', 'Product Name': 'Sample Product 1', 'Quantity': ''},
                {'SKU': 'SAMPLE-002', 'Product Name': 'Sample Product 2', 'Quantity': ''},
                {'SKU': 'SAMPLE-003', 'Product Name': 'Sample Product 3', 'Quantity': ''}
            ]
        
        # Create Excel file
        template_df = pd.DataFrame(unique_products)
        
        # Create a BytesIO buffer
        output = BytesIO()
        
        # Write to Excel
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            template_df.to_excel(writer, sheet_name='Stock Template', index=False)
            
            # Get the workbook and worksheet for formatting
            workbook = writer.book
            worksheet = writer.sheets['Stock Template']
            
            # Auto-adjust column widths
            for column in worksheet.columns:
                max_length = 0
                column_letter = column[0].column_letter
                
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                        
                adjusted_width = min(max_length + 2, 50)
                worksheet.column_dimensions[column_letter].width = adjusted_width
            
            # Add header formatting
            from openpyxl.styles import Font, PatternFill
            header_font = Font(bold=True, color="FFFFFF")
            header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
            
            for cell in worksheet[1]:
                cell.font = header_font
                cell.fill = header_fill
        
        output.seek(0)
        
        # Create response
        response = make_response(output.read())
        response.headers['Content-Type'] = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        response.headers['Content-Disposition'] = f'attachment; filename=stock_template_{pd.Timestamp.now().strftime("%Y%m%d")}.xlsx'
        
        flash(f'Stock template generated with {len(unique_products)} products', 'success')
        return response
        
    except Exception as e:
        logging.error(f"Error generating stock template: {e}")
        flash(f'Error generating template: {str(e)}', 'error')
        return redirect(url_for('admin_stock_upload'))

