"""
Comprehensive Cart Management System with Database Persistence
Fixes the cart persistence issue where products disappear overnight
"""

import uuid
import logging
from flask import session, current_app
from flask_login import current_user
from models import db, Cart, Product

class CartManager:
    """Advanced cart management with database persistence and session backup"""
    
    @staticmethod
    def get_session_id():
        """Get or create unique session ID for cart persistence"""
        if 'cart_session_id' not in session:
            session['cart_session_id'] = str(uuid.uuid4())
            session.permanent = True
        return session['cart_session_id']
    
    @staticmethod
    def save_cart_to_database(cart_data):
        """Save session cart data to database for persistence"""
        try:
            session_id = CartManager.get_session_id()
            customer_id = current_user.id if current_user.is_authenticated else None
            
            if customer_id:
                existing_items = db.session.query(Cart).filter(
                    db.or_(
                        Cart.session_id == session_id,
                        Cart.customer_id == customer_id
                    )
                ).all()
            else:
                existing_items = db.session.query(Cart).filter(
                    Cart.session_id == session_id
                ).all()
            
            for item in existing_items:
                db.session.delete(item)
            
            for sku, quantity in cart_data.items():
                if quantity > 0:
                    cart_item = Cart(
                        customer_id=customer_id,
                        session_id=session_id,
                        product_sku=sku,
                        quantity=quantity
                    )
                    db.session.add(cart_item)
            
            db.session.commit()
            logging.info(f"Cart saved to database for session {session_id}: {len(cart_data)} items")
            
        except Exception as e:
            db.session.rollback()
            logging.error(f"Error saving cart to database: {e}")
    
    @staticmethod
    def load_cart_from_database():
        """Load cart data from database and merge with session"""
        try:
            session_id = CartManager.get_session_id()
            customer_id = current_user.id if current_user.is_authenticated else None
            
            if customer_id:
                cart_query = db.session.query(Cart).filter(
                    db.or_(
                        Cart.session_id == session_id,
                        Cart.customer_id == customer_id
                    )
                )
            else:
                cart_query = db.session.query(Cart).filter(Cart.session_id == session_id)
            
            cart_items = cart_query.all()
            
            database_cart = {}
            needs_session_update = False
            for item in cart_items:
                database_cart[item.product_sku] = item.quantity
                if item.session_id != session_id:
                    item.session_id = session_id
                    needs_session_update = True
            
            if needs_session_update:
                db.session.commit()
                logging.info(f"Updated old cart items to new session {session_id}")
            
            if 'cart' not in session:
                session['cart'] = {}
            
            if database_cart:
                session['cart'] = database_cart
                logging.info(f"Cart loaded from database for session {session_id}: {len(database_cart)} items")
            
            return session['cart']
            
        except Exception as e:
            logging.error(f"Error loading cart from database: {e}")
            if 'cart' not in session:
                session['cart'] = {}
            return session['cart']
    
    @staticmethod
    def add_to_cart(sku, quantity=1):
        """Add item to cart with database persistence"""
        try:
            # Ensure cart exists
            if 'cart' not in session:
                session['cart'] = {}
            
            # Add to session cart
            if sku in session['cart']:
                session['cart'][sku] += quantity
            else:
                session['cart'][sku] = quantity
            
            # Save to database for persistence
            CartManager.save_cart_to_database(session['cart'])
            
            # Return cart count
            return sum(session['cart'].values())
            
        except Exception as e:
            logging.error(f"Error adding to cart: {e}")
            return 0
    
    @staticmethod
    def update_cart_item(sku, quantity):
        """Update specific item quantity with database persistence"""
        try:
            if 'cart' not in session:
                session['cart'] = {}
            
            if quantity <= 0:
                # Remove item if quantity is 0 or negative
                if sku in session['cart']:
                    del session['cart'][sku]
            else:
                # Update quantity
                session['cart'][sku] = quantity
            
            # Save to database
            CartManager.save_cart_to_database(session['cart'])
            
            return sum(session['cart'].values())
            
        except Exception as e:
            logging.error(f"Error updating cart item: {e}")
            return 0
    
    @staticmethod
    def remove_from_cart(sku):
        """Remove item from cart with database persistence"""
        try:
            if 'cart' not in session:
                session['cart'] = {}
            
            if sku in session['cart']:
                del session['cart'][sku]
            
            # Save to database
            CartManager.save_cart_to_database(session['cart'])
            
            return sum(session['cart'].values())
            
        except Exception as e:
            logging.error(f"Error removing from cart: {e}")
            return 0
    
    @staticmethod
    def clear_cart():
        """Clear entire cart with database cleanup"""
        try:
            session['cart'] = {}
            
            # Clear database cart
            session_id = CartManager.get_session_id()
            existing_items = db.session.query(Cart).filter(
                Cart.session_id == session_id
            ).all()
            
            for item in existing_items:
                db.session.delete(item)
            
            db.session.commit()
            logging.info(f"Cart cleared for session {session_id}")
            
        except Exception as e:
            logging.error(f"Error clearing cart: {e}")
            db.session.rollback()
    
    @staticmethod
    def get_cart_items_with_products():
        """Get cart items with full product details"""
        try:
            cart = CartManager.load_cart_from_database()
            cart_items = []
            
            for sku, quantity in cart.items():
                product = Product.query.filter_by(sku=sku).first()
                if product:
                    cart_items.append({
                        'product': product,
                        'quantity': quantity,
                        'subtotal': float(product.purchase_price) * quantity
                    })
            
            return cart_items
            
        except Exception as e:
            logging.error(f"Error getting cart items with products: {e}")
            return []
    
    @staticmethod
    def get_cart_total():
        """Calculate total cart value"""
        try:
            cart_items = CartManager.get_cart_items_with_products()
            total = sum(item['subtotal'] for item in cart_items)
            return total
            
        except Exception as e:
            logging.error(f"Error calculating cart total: {e}")
            return 0.0
    
    @staticmethod
    def cleanup_old_carts():
        """Clean up cart items older than 30 days"""
        try:
            from datetime import datetime, timedelta
            cutoff_date = datetime.utcnow() - timedelta(days=30)
            
            old_items = db.session.query(Cart).filter(
                Cart.created_at < cutoff_date
            ).all()
            
            for item in old_items:
                db.session.delete(item)
            
            db.session.commit()
            logging.info(f"Cleaned up {len(old_items)} old cart items")
            
        except Exception as e:
            logging.error(f"Error cleaning up old carts: {e}")
            db.session.rollback()