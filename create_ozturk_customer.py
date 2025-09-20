#!/usr/bin/env python3

"""
Create Ozturk customer account
"""

from app import app, db
from models import Customer

def create_ozturk_customer():
    with app.app_context():
        # Check if customer already exists
        existing_customer = Customer.query.filter_by(email='ozturk@homend.uk').first()
        if existing_customer:
            print("Öztürk customer already exists!")
            return
        
        # Create new Öztürk customer
        ozturk_customer = Customer(
            company_name='Öztürk Company',
            contact_person='Öztürk',
            email='ozturk@homend.uk',
            phone='+90 555 987 6543',
            is_admin=False,
            is_active=True,
            profile_completed=True,
            return_credit_balance=0.0
        )
        
        # Set password using the model's method
        ozturk_customer.set_password('ozturk123')
        
        try:
            db.session.add(ozturk_customer)
            db.session.commit()
            print("✅ Öztürk customer created successfully!")
            print("Email: ozturk@homend.uk")
            print("Password: ozturk123")
        except Exception as e:
            db.session.rollback()
            print(f"❌ Error creating Öztürk customer: {e}")

if __name__ == '__main__':
    create_ozturk_customer()