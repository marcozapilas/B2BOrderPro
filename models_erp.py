#!/usr/bin/env python3
"""ERP Integration Models"""

from app import db
from datetime import datetime
import json

class ERPConfiguration(db.Model):
    """ERP system configuration settings"""
    __tablename__ = 'erp_configurations'
    
    id = db.Column(db.Integer, primary_key=True)
    system_name = db.Column(db.String(100), nullable=False)  # QuickBooks, Xero, SAP, etc.
    api_endpoint = db.Column(db.String(500))
    api_key_name = db.Column(db.String(100))  # Environment variable name for API key
    webhook_url = db.Column(db.String(500))
    is_active = db.Column(db.Boolean, default=False)
    sync_orders = db.Column(db.Boolean, default=True)
    sync_customers = db.Column(db.Boolean, default=True)
    sync_inventory = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def __repr__(self):
        return f'<ERPConfiguration {self.system_name}>'

class ERPSync(db.Model):
    """Track ERP synchronization events"""
    __tablename__ = 'erp_syncs'
    
    id = db.Column(db.Integer, primary_key=True)
    erp_config_id = db.Column(db.Integer, db.ForeignKey('erp_configurations.id'), nullable=False)
    sync_type = db.Column(db.String(50), nullable=False)  # order, customer, inventory
    local_record_id = db.Column(db.Integer, nullable=False)
    external_record_id = db.Column(db.String(100))
    status = db.Column(db.String(20), default='pending')  # pending, success, failed
    error_message = db.Column(db.Text)
    sync_data = db.Column(db.JSON)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    synced_at = db.Column(db.DateTime)
    
    erp_config = db.relationship('ERPConfiguration', backref='syncs')
    
    def __repr__(self):
        return f'<ERPSync {self.sync_type} - {self.status}>'

class AccountingEntry(db.Model):
    """Track accounting entries for orders"""
    __tablename__ = 'accounting_entries'
    
    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(db.Integer, db.ForeignKey('orders.id'), nullable=False)
    entry_type = db.Column(db.String(50), nullable=False)  # invoice, payment, credit
    external_invoice_id = db.Column(db.String(100))
    amount = db.Column(db.Numeric(12, 2), nullable=False)
    currency = db.Column(db.String(3), default='GBP')
    status = db.Column(db.String(20), default='pending')  # pending, sent, paid, overdue
    due_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    order = db.relationship('Order', backref='accounting_entries')
    
    def __repr__(self):
        return f'<AccountingEntry {self.entry_type} - £{self.amount}>'

class InventorySync(db.Model):
    """Track inventory synchronization with ERP"""
    __tablename__ = 'inventory_syncs'
    
    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(db.Integer, db.ForeignKey('products.id'), nullable=False)
    erp_config_id = db.Column(db.Integer, db.ForeignKey('erp_configurations.id'), nullable=False)
    external_product_id = db.Column(db.String(100))
    current_stock = db.Column(db.Integer)
    erp_stock = db.Column(db.Integer)
    sync_status = db.Column(db.String(20), default='pending')
    last_synced = db.Column(db.DateTime)
    
    product = db.relationship('Product', backref='inventory_syncs')
    erp_config = db.relationship('ERPConfiguration', backref='inventory_syncs')
    
    def __repr__(self):
        return f'<InventorySync {self.product.sku} - {self.sync_status}>'