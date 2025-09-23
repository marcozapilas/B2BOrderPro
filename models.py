from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import json
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class Product(db.Model):
    """Product model for storing catalog items"""
    __tablename__ = 'products'
    
    id = db.Column(db.Integer, primary_key=True)
    sku = db.Column(db.String(100), unique=True, nullable=False, index=True)
    product_name = db.Column(db.String(255), nullable=False)
    brand = db.Column(db.String(100), nullable=True, index=True)  # Brand name
    product_link = db.Column(db.Text)
    image_url = db.Column(db.Text)  # Store scraped product image
    suggested_selling_price = db.Column(db.Numeric(10, 2), nullable=False)
    purchase_price = db.Column(db.Numeric(10, 2))  # BP w/VAT column
    markup_percentage = db.Column(db.Numeric(5, 2))
    category = db.Column(db.String(100), nullable=False, index=True)
    stock_quantity = db.Column(db.Integer, default=0)
    sheet_name = db.Column(db.String(50), nullable=False)  # 'General Products' or 'Textiles'
    is_best_seller = db.Column(db.Boolean, default=False, nullable=False)  # Best seller status
    description_raw = db.Column(db.Text)  # Scraped product description from Karaca UK
    catalog_id = db.Column(db.Integer, db.ForeignKey('catalog_uploads.id'), nullable=True)  # Link to catalog
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def __repr__(self):
        return f'<Product {self.sku}: {self.product_name}>'
    
    def to_dict(self):
        """Convert product to dictionary for easy JSON serialization"""
        return {
            'id': self.id,
            'sku': self.sku,
            'product_name': self.product_name,
            'product_link': self.product_link,
            'suggested_selling_price': float(self.suggested_selling_price),
            'markup_percentage': float(self.markup_percentage) if self.markup_percentage else 0,
            'category': self.category,
            'stock_quantity': self.stock_quantity,
            'sheet_name': self.sheet_name,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }

class Customer(UserMixin, db.Model):
    """Customer model for storing B2B customer information with authentication"""
    __tablename__ = 'customers'
    
    id = db.Column(db.Integer, primary_key=True)
    company_name = db.Column(db.String(255), nullable=False)
    contact_person = db.Column(db.String(255), nullable=False)
    email = db.Column(db.String(255), nullable=False, unique=True, index=True)
    phone = db.Column(db.String(50))
    password_hash = db.Column(db.String(256), nullable=False)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    profile_completed = db.Column(db.Boolean, default=False, nullable=False)  # Admin creates, customer completes
    return_credit_balance = db.Column(db.Numeric(10, 2), default=0.0, nullable=False)
    
    # Company details for proforma invoice
    vat_number = db.Column(db.String(50))  # VAT registration number
    address = db.Column(db.Text)  # Company address
    city = db.Column(db.String(100))  # City
    postal_code = db.Column(db.String(20))  # Postal/ZIP code
    country = db.Column(db.String(100))  # Country
    company_registration_no = db.Column(db.String(100))  # Company registration number
    tax_id = db.Column(db.String(50))  # Tax identification number
    
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    orders = db.relationship('Order', back_populates='customer', lazy=True)
    
    def set_password(self, password):
        """Set password hash"""
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        """Check password against hash"""
        return check_password_hash(self.password_hash, password)
    
    def get_id(self):
        """Return user ID as string for Flask-Login"""
        return str(self.id)
    
    def __repr__(self):
        return f'<Customer {self.company_name}: {self.contact_person}>'

class Order(db.Model):
    """Order model for storing customer orders"""
    __tablename__ = 'orders'
    
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.String(50), unique=True, nullable=False, index=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('customers.id'), nullable=False)
    total_value = db.Column(db.Numeric(12, 2), nullable=False)
    status = db.Column(db.String(30), default='pending', nullable=False)  # pending, admin_reviewing, customer_approval, admin_approved, proforma_uploaded, payment_received, dispatched
    notes = db.Column(db.Text)
    admin_notes = db.Column(db.Text)  # Admin'in sipariş hakkındaki notları
    proforma_file = db.Column(db.String(255))  # Proforma PDF dosya yolu
    payment_receipt = db.Column(db.String(255))  # Müşteri ödeme makbuzu
    tracking_id = db.Column(db.String(100))  # Kargo takip numarası
    dispatch_notes = db.Column(db.Text)  # Kargo ile ilgili notlar
    revision_count = db.Column(db.Integer, default=0)  # Kaç kez revize edildi
    original_order_id = db.Column(db.String(50))  # Orijinal sipariş ID'si (revizyon için)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    customer = db.relationship('Customer', back_populates='orders', lazy=True)
    order_items = db.relationship('OrderItem', backref='order', lazy=True, cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<Order {self.order_id}: ${self.total_value}>'
    
    def to_dict(self):
        """Convert order to dictionary for JSON serialization"""
        return {
            'id': self.id,
            'order_id': self.order_id,
            'customer': {
                'company_name': self.customer.company_name,
                'contact_person': self.customer.contact_person,
                'email': self.customer.email,
                'phone': self.customer.phone
            },
            'total_value': float(self.total_value),
            'status': self.status,
            'notes': self.notes,
            'items': [item.to_dict() for item in self.order_items],
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }

class OrderItem(db.Model):
    """Order item model for storing individual products in orders"""
    __tablename__ = 'order_items'
    
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)
    subtotal = db.Column(db.Numeric(12, 2), nullable=False)
    
    # Relationship
    product = db.relationship('Product', backref='order_items')
    
    def __repr__(self):
        return f'<OrderItem {self.product.sku} x{self.quantity}>'
    
    def to_dict(self):
        """Convert order item to dictionary for JSON serialization"""
        return {
            'id': self.id,
            'product': {
                'sku': self.product.sku,
                'product_name': self.product.product_name,
                'category': self.product.category
            },
            'quantity': self.quantity,
            'unit_price': float(self.unit_price),
            'subtotal': float(self.subtotal)
        }


class OrderStatusHistory(db.Model):
    """Track order status changes for audit trail"""
    __tablename__ = 'order_status_history'
    
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    previous_status = db.Column(db.String(30))
    new_status = db.Column(db.String(30), nullable=False)
    changed_by = db.Column(db.String(100))  # 'admin' or customer email
    change_reason = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    order = db.relationship('Order', backref='status_history')
    
    def __repr__(self):
        return f'<OrderStatusHistory {self.order_id}: {self.previous_status} -> {self.new_status}>'


class CatalogUpload(db.Model):
    """Track catalog uploads for audit purposes"""
    __tablename__ = 'catalog_uploads'
    
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    products_count = db.Column(db.Integer, nullable=False)
    upload_date = db.Column(db.DateTime, default=datetime.utcnow)
    catalog_name = db.Column(db.String(200), nullable=False)  # Display name for catalog
    uploaded_by = db.Column(db.String(100), nullable=False)
    is_active = db.Column(db.Boolean, default=True)
    notes = db.Column(db.Text)
    is_public = db.Column(db.Boolean, default=False)  # Tüm Herkes seçeneği
    
    # Relationships
    customer_assignments = db.relationship('CustomerCatalogAssignment', backref='catalog', lazy=True)
    products = db.relationship('Product', backref='catalog_upload', lazy=True)
    
    def __repr__(self):
        return f'<CatalogUpload {self.filename}: {self.products_count} products>'

class CustomerCatalogAssignment(db.Model):
    """Assign specific catalogs to specific customers"""
    __tablename__ = 'customer_catalog_assignments'
    
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('customers.id'), nullable=False)
    catalog_id = db.Column(db.Integer, db.ForeignKey('catalog_uploads.id'), nullable=False)
    assigned_date = db.Column(db.DateTime, default=datetime.utcnow)
    assigned_by = db.Column(db.String(100), nullable=False)  # admin who made assignment
    is_active = db.Column(db.Boolean, default=True)
    notes = db.Column(db.Text)
    
    # Relationships
    customer = db.relationship('Customer', backref='catalog_assignments', lazy=True)
    
    # Ensure unique customer-catalog combinations
    __table_args__ = (db.UniqueConstraint('customer_id', 'catalog_id', name='unique_customer_catalog'),)
    
    def __repr__(self):
        return f'<CustomerCatalogAssignment {self.customer_id}-{self.catalog_id}>'


class Banner(db.Model):
    """Enhanced Banner management for catalog page carousel"""
    __tablename__ = 'banners'
    
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(255), nullable=False)
    # Link types: 'product', 'category', 'bestsellers', 'custom'
    link_type = db.Column(db.String(50), default='product', nullable=False)
    # Single product reference (for product type)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=True)
    # Filter value (for category/bestsellers type)
    filter_value = db.Column(db.String(200), nullable=True)
    # Selected products (for multiple type) - comma-separated product IDs
    selected_products = db.Column(db.Text, nullable=True)
    # Custom URL (for custom type)
    custom_url = db.Column(db.Text, nullable=True)
    # Banner image
    banner_image_url = db.Column(db.Text, nullable=False)
    # Status and ordering
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    order_position = db.Column(db.Integer, default=0, nullable=False)
    # Timestamps
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationship
    product = db.relationship('Product', backref='banners')
    
    def get_banner_link(self):
        """Generate appropriate link based on banner type"""
        if self.link_type == 'product' and self.product:
            return self.product.product_link
        elif self.link_type == 'category' and self.filter_value:
            return f"/?category={self.filter_value}"
        elif self.link_type == 'bestsellers':
            return "/?bestsellers=true"
        elif self.link_type == 'custom' and self.custom_url:
            return self.custom_url
        return "#"
    
    def __repr__(self):
        return f'<Banner {self.title}>'
    
    def to_dict(self):
        """Convert banner to dictionary for JSON serialization"""
        return {
            'id': self.id,
            'title': self.title,
            'product_id': self.product_id,
            'product_name': self.product.product_name if self.product else None,
            'banner_image_url': self.banner_image_url,
            'is_active': self.is_active,
            'order_position': self.order_position,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class Cart(db.Model):
    """Persistent cart storage for customer sessions"""
    __tablename__ = 'carts'
    
    id = db.Column(db.Integer, primary_key=True)
    customer_id = db.Column(db.Integer, db.ForeignKey('customers.id'), nullable=True)
    session_id = db.Column(db.String(255), nullable=False, index=True)  # For anonymous users
    product_sku = db.Column(db.String(100), nullable=False)
    quantity = db.Column(db.Integer, nullable=False, default=1)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    customer = db.relationship('Customer', backref='cart_items')
    
    def __repr__(self):
        return f'<Cart {self.session_id}: {self.product_sku} x{self.quantity}>'

class Stock(db.Model):
    """Stock management for products"""
    __tablename__ = 'stocks'
    
    id = db.Column(db.Integer, primary_key=True)
    sku = db.Column(db.String(255), unique=True, nullable=False, index=True)
    quantity = db.Column(db.Integer, nullable=False, default=0)
    last_updated = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    updated_by = db.Column(db.String(255), nullable=True)  # Admin who updated
    
    @property
    def stock_status(self):
        """Return stock status for display"""
        if self.quantity == 0:
            return 'stock_out'
        elif self.quantity <= 5:
            return f'last_{self.quantity}_stock'
        else:
            return 'in_stock'
    
    @property
    def display_text(self):
        """Return display text for stock status in Turkish"""
        if self.quantity == 0:
            return 'STOCK OUT'
        elif self.quantity <= 5:
            return f'Last {self.quantity} stock'
        else:
            return ''  # Don't show stock for 6+
    
    @property
    def css_class(self):
        """Return CSS class for styling"""
        if self.quantity == 0:
            return 'text-danger fw-bold'
        elif self.quantity <= 5:
            return 'text-warning fw-bold'
        else:
            return 'text-success'
    
    def __repr__(self):
        return f'<Stock {self.sku}: {self.quantity} units>'

