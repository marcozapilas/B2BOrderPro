"""
Authentication routes for customer login/register system
"""
from flask import render_template, request, flash, redirect, url_for, session, jsonify
from flask_login import login_user, logout_user, login_required, current_user
from urllib.parse import urlparse
from models import db, Customer, Order, Product, CustomerCatalogAssignment
import re

def validate_email(email):
    """Simple email validation"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def register_auth_routes(app):
    """Register authentication routes"""
    
    @app.route('/login', methods=['GET', 'POST'])
    def login():
        """Customer login page"""
        if current_user.is_authenticated:
            if current_user.is_admin:
                return redirect(url_for('admin_dashboard'))
            return redirect(url_for('customer_dashboard'))
        
        if request.method == 'POST':
            email = request.form.get('email', '').strip()
            password = request.form.get('password', '')
            
            if not email or not password:
                flash('Email and password are required', 'error')
                return render_template('auth/login.html')
            
            # Customer login (including admin)
            customer = Customer.query.filter_by(email=email).first()
            
            if customer and customer.check_password(password):
                login_user(customer)
                next_page = request.args.get('next')
                
                # Check if profile is completed for non-admin users
                if not customer.is_admin and not customer.profile_completed:
                    flash(f'Welcome {customer.company_name}! Please complete your profile.', 'info')
                    return redirect(url_for('complete_profile'))
                
                if not next_page or urlparse(next_page).netloc != '':
                    if customer.is_admin:
                        next_page = url_for('admin_dashboard')
                    else:
                        next_page = url_for('customer_dashboard')
                return redirect(next_page)
            else:
                flash('Invalid email or password', 'error')
        
        return render_template('auth/login.html')
    
    @app.route('/register', methods=['GET', 'POST'])
    def register():
        """Customer registration page"""
        if current_user.is_authenticated:
            return redirect(url_for('customer_dashboard'))
        
        if request.method == 'POST':
            # Get form data
            company_name = request.form.get('company_name', '').strip()
            contact_person = request.form.get('contact_person', '').strip()
            email = request.form.get('email', '').strip().lower()
            phone = request.form.get('phone', '').strip()
            password = request.form.get('password', '')
            confirm_password = request.form.get('confirm_password', '')
            
            # Validation
            errors = []
            
            if not company_name:
                errors.append('Company name is required')
            if not contact_person:
                errors.append('Contact person is required')
            if not email:
                errors.append('Email is required')
            elif not validate_email(email):
                errors.append('Invalid email format')
            if not password:
                errors.append('Password is required')
            elif len(password) < 6:
                errors.append('Password must be at least 6 characters')
            if password != confirm_password:
                errors.append('Passwords do not match')
            
            # Check if email already exists  
            if email and Customer.query.filter_by(email=email).first():
                errors.append('Email already registered')
            
            if errors:
                for error in errors:
                    flash(error, 'error')
                return render_template('auth/register.html')
            
            # Create new customer
            try:
                customer = Customer(
                    company_name=company_name,
                    contact_person=contact_person,
                    email=email,
                    phone=phone,
                    is_admin=False,
                    profile_completed=True  # Registration means profile is complete
                )
                customer.set_password(password)
                
                db.session.add(customer)
                db.session.commit()
                
                flash('Registration successful! Please log in.', 'success')
                return redirect(url_for('login'))
                
            except Exception as e:
                db.session.rollback()
                flash('Registration failed. Please try again.', 'error')
                return render_template('auth/register.html')
        
        return render_template('auth/register.html')
    
    @app.route('/logout')
    @login_required
    def logout():
        """Logout user"""
        logout_user()
        flash('You have been logged out.', 'info')
        return redirect(url_for('login'))
    
    @app.route('/customer/dashboard')
    @login_required
    def customer_dashboard():
        """Customer personal dashboard"""
        if current_user.is_admin:
            return redirect(url_for('admin_dashboard'))
        
        # Get customer's orders
        orders = Order.query.filter_by(customer_id=current_user.id).order_by(Order.created_at.desc()).all()
        
        # Calculate statistics
        total_orders = len(orders)
        total_spent = sum(order.total_value for order in orders)
        pending_orders = len([o for o in orders if o.status == 'pending'])
        
        return render_template('customer/dashboard.html',
                             customer=current_user,
                             orders=orders,
                             total_orders=total_orders,
                             total_spent=total_spent,
                             pending_orders=pending_orders)
    
    @app.route('/customer/profile')
    @login_required
    def customer_profile():
        """Customer profile page"""
        if current_user.is_admin:
            return redirect(url_for('admin_dashboard'))
        
        return render_template('customer/profile.html', customer=current_user)
    
    @app.route('/customer/profile/edit', methods=['GET', 'POST'])
    @login_required
    def customer_profile_edit():
        """Customer profile edit page"""
        if current_user.is_admin:
            return redirect(url_for('admin_dashboard'))
        
        if request.method == 'POST':
            try:
                # Get form data
                company_name = request.form.get('company_name', '').strip()
                contact_person = request.form.get('contact_person', '').strip()
                email = request.form.get('email', '').strip().lower()
                phone = request.form.get('phone', '').strip()
                vat_number = request.form.get('vat_number', '').strip()
                company_registration_no = request.form.get('company_registration_no', '').strip()
                tax_id = request.form.get('tax_id', '').strip()
                country = request.form.get('country', '').strip()
                city = request.form.get('city', '').strip()
                postal_code = request.form.get('postal_code', '').strip()
                address = request.form.get('address', '').strip()
                
                # Validation
                errors = []
                
                if not company_name:
                    errors.append('Company name is required')
                if not contact_person:
                    errors.append('Contact person is required')
                if not email:
                    errors.append('Email is required')
                elif not validate_email(email):
                    errors.append('Invalid email format')
                
                # Check if email already exists (excluding current user)
                existing_customer = Customer.query.filter(
                    Customer.email == email,
                    Customer.id != current_user.id
                ).first()
                if existing_customer:
                    errors.append('Email already exists')
                
                if errors:
                    for error in errors:
                        flash(error, 'error')
                    return render_template('customer/profile_edit.html', customer=current_user)
                
                # Update customer
                current_user.company_name = company_name
                current_user.contact_person = contact_person
                current_user.email = email
                current_user.phone = phone or None
                current_user.vat_number = vat_number or None
                current_user.company_registration_no = company_registration_no or None
                current_user.tax_id = tax_id or None
                current_user.country = country or None
                current_user.city = city or None
                current_user.postal_code = postal_code or None
                current_user.address = address or None
                
                db.session.commit()
                flash('Profile updated successfully!', 'success')
                return redirect(url_for('customer_profile'))
                
            except Exception as e:
                db.session.rollback()
                flash(f'Error updating profile: {str(e)}', 'error')
                return render_template('customer/profile_edit.html', customer=current_user)
        
        return render_template('customer/profile_edit.html', customer=current_user)
    
    @app.route('/customer/orders')
    @login_required
    def customer_orders():
        """Customer orders page"""
        if current_user.is_admin:
            return redirect(url_for('admin_dashboard'))
        
        page = request.args.get('page', 1, type=int)
        orders = Order.query.filter_by(customer_id=current_user.id).order_by(Order.created_at.desc()).paginate(
            page=page, per_page=10, error_out=False
        )
        
        return render_template('customer/orders.html', orders=orders)
    
    @app.route('/customer/order/<order_id>')
    @login_required
    def customer_order_detail(order_id):
        """Customer order detail page"""
        if current_user.is_admin:
            return redirect(url_for('admin_dashboard'))
        
        order = Order.query.filter_by(order_id=order_id, customer_id=current_user.id).first()
        if not order:
            flash('Order not found', 'error')
            return redirect(url_for('customer_orders'))
        
        # Calculate total purchase value for customer view
        purchase_total = sum(item.product.purchase_price * item.quantity for item in order.order_items)
        
        return render_template('customer/order_detail.html', order=order, order_id=order_id, purchase_total=purchase_total)

    @app.route('/customer/products/search')
    @login_required
    def customer_products_search():
        """Return products from the customer's assigned catalogs for order editing"""
        if current_user.is_admin:
            return jsonify({'error': 'Not allowed'}), 403
        
        try:
            assignments = CustomerCatalogAssignment.query.filter_by(
                customer_id=current_user.id,
                is_active=True
            ).all()
            catalog_ids = [a.catalog_id for a in assignments]
            
            if catalog_ids:
                products = Product.query.filter(Product.catalog_id.in_(catalog_ids)).order_by(Product.product_name).all()
            else:
                products = Product.query.order_by(Product.product_name).all()
            
            products_data = []
            for p in products:
                products_data.append({
                    'id': p.id,
                    'product_name': p.product_name,
                    'sku': p.sku,
                    'category': p.category or '',
                    'purchase_price': float(p.purchase_price) if p.purchase_price else 0.0,
                    'suggested_selling_price': float(p.suggested_selling_price) if p.suggested_selling_price else 0.0
                })
            
            return jsonify({'products': products_data})
        except Exception as e:
            return jsonify({'error': str(e)}), 500