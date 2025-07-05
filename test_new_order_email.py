#!/usr/bin/env python3
"""Test script for new order email functionality"""

from app import app, db
from models import Order
from brevo_email_service import send_new_order_notification, get_base_url

def test_new_order_email():
    """Test new order email sending"""
    with app.app_context():
        # Test URL generation first
        base_url = get_base_url()
        print(f"Base URL: {base_url}")
        print(f"Current IP: 34.19.59.31")
        
        # Find the most recent order
        order = Order.query.order_by(Order.created_at.desc()).first()
        if not order:
            print("No orders found")
            return
            
        print(f"Testing with order: {order.order_id}")
        print(f"Customer: {order.customer.email}")
        print(f"Total: £{order.total_value}")
        print(f"Items count: {len(order.order_items)}")
        
        # Send test new order email
        try:
            result = send_new_order_notification(order)
            if result:
                print("✓ Test new order email sent successfully!")
                print("Check Fatih and Hakan's email inbox")
            else:
                print("✗ Failed to send test email")
        except Exception as e:
            print(f"Error sending email: {e}")

if __name__ == "__main__":
    test_new_order_email()