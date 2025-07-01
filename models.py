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
    
    # Return credit system
    return_credit_balance = db.Column(db.Numeric(10, 2), default=0, nullable=False)
    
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
    
    def __repr__(self):
        return f'<CatalogUpload {self.filename}: {self.products_count} products>'


class ReturnRequest(db.Model):
    """Return request model for handling product returns"""
    __tablename__ = 'return_requests'
    
    id = db.Column(db.Integer, primary_key=True)
    return_id = db.Column(db.String(50), unique=True, nullable=False, index=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    customer_id = db.Column(db.Integer, db.ForeignKey('customers.id'), nullable=False)
    status = db.Column(db.String(30), default='pending_admin_review', nullable=False)  
    # pending_admin_review, admin_approved, collection_scheduled, collection_completed, return_processed
    
    reason = db.Column(db.Text, nullable=False)  # Customer's return reason
    customer_notes = db.Column(db.Text)  # Customer's additional notes
    admin_notes = db.Column(db.Text)  # Admin's internal notes
    collection_tracking_id = db.Column(db.String(100))  # Collection tracking number
    collection_notes = db.Column(db.Text)  # Collection related notes
    
    total_return_value = db.Column(db.Numeric(12, 2), nullable=False)
    
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    order = db.relationship('Order', backref='return_requests')
    customer = db.relationship('Customer', backref='return_requests')
    return_items = db.relationship('ReturnItem', backref='return_request', lazy=True, cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<ReturnRequest {self.return_id} - {self.status}>'
    
    def to_dict(self):
        """Convert return request to dictionary for JSON serialization"""
        return {
            'id': self.id,
            'return_id': self.return_id,
            'order_id': self.order_id,
            'status': self.status,
            'reason': self.reason,
            'total_return_value': float(self.total_return_value) if self.total_return_value else 0,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }


class ReturnItem(db.Model):
    """Return item model for individual products in return requests"""
    __tablename__ = 'return_items'
    
    id = db.Column(db.Integer, primary_key=True)
    return_request_id = db.Column(db.Integer, db.ForeignKey('return_requests.id'), nullable=False)
    order_item_id = db.Column(db.Integer, db.ForeignKey('order_items.id'), nullable=False)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)  # Price at time of return
    subtotal = db.Column(db.Numeric(12, 2), nullable=False)
    return_reason = db.Column(db.Text)  # Specific reason for this item
    
    # Relationships
    product = db.relationship('Product', backref='return_items')
    order_item = db.relationship('OrderItem', backref='return_items')
    
    def __repr__(self):
        return f'<ReturnItem {self.product_id} x{self.quantity}>'
    
    def to_dict(self):
        """Convert return item to dictionary for JSON serialization"""
        return {
            'id': self.id,
            'product_id': self.product_id,
            'quantity': self.quantity,
            'unit_price': float(self.unit_price) if self.unit_price else 0,
            'subtotal': float(self.subtotal) if self.subtotal else 0,
            'return_reason': self.return_reason
        }


class ReturnStatusHistory(db.Model):
    """Track return request status changes for audit trail"""
    __tablename__ = 'return_status_history'
    
    id = db.Column(db.Integer, primary_key=True)
    return_request_id = db.Column(db.Integer, db.ForeignKey('return_requests.id'), nullable=False)
    previous_status = db.Column(db.String(30))
    new_status = db.Column(db.String(30), nullable=False)
    changed_by = db.Column(db.String(100))  # 'admin' or customer email
    change_reason = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship
    return_request = db.relationship('ReturnRequest', backref='status_history')
    
    def __repr__(self):
        return f'<ReturnStatusHistory {self.return_request_id}: {self.previous_status} -> {self.new_status}>'