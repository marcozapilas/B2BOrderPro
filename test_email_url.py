#!/usr/bin/env python3
"""Test script for email URL functionality"""

from app import app, db
from models import Order
from brevo_email_service import send_dispatch_notification, get_base_url

def test_email_urls():
    """Test email URL generation and sending"""
    with app.app_context():
        # Test URL generation first
        base_url = get_base_url()
        print(f"Base URL: {base_url}")
        
        # Find the most recent order
        order = Order.query.order_by(Order.created_at.desc()).first()
        if not order:
            print("No orders found")
            return
            
        print(f"Testing with order: {order.order_id}")
        print(f"Customer: {order.customer.email}")
        
        # Generate the full URL
        full_url = f"{base_url}/customer/order/{order.order_id}"
        print(f"Order URL: {full_url}")
        
        # Send test dispatch email
        try:
            result = send_dispatch_notification(
                order, 
                "TEST123456789", 
                "Test dispatch notification - URL should now work correctly"
            )
            if result:
                print("✓ Test dispatch email sent successfully!")
                print("Check email for working URL")
            else:
                print("✗ Failed to send test email")
        except Exception as e:
            print(f"Error sending email: {e}")

if __name__ == "__main__":
    test_email_urls()