"""
Create Admin User Script for ZAKI Faucet
Run this script to create a test admin account
"""

from app import app, db
from models import User, UserBalance
from config import Config

def create_admin_user():
    """Create an admin user for testing"""
    with app.app_context():
        # Check if admin already exists
        admin = User.query.filter_by(username='admin').first()
        if admin:
            print("❌ Admin user already exists!")
            print(f"   Username: admin")
            print(f"   Email: {admin.email}")
            return admin
        
        # Create admin user
        admin = User(
            username='admin',
            email='admin@test.com',
            ip_address='127.0.0.1'
        )
        admin.set_password('admin123')
        
        db.session.add(admin)
        db.session.commit()
        
        # Give admin some initial tokens for testing
        for currency in Config.SUPPORTED_CURRENCIES.keys():
            balance = UserBalance(
                user_id=admin.id,
                currency=currency,
                tokens=500  # Give 500 tokens for testing
            )
            db.session.add(balance)
        
        db.session.commit()
        
        print("✅ Admin user created successfully!")
        print("=" * 40)
        print(f"   Username: admin")
        print(f"   Password: admin123")
        print(f"   Email: admin@test.com")
        print(f"   Initial Balance: 500 tokens per currency")
        print("=" * 40)
        print("\n🔗 Login at: http://127.0.0.1:5000/auth/login")
        
        return admin

def create_test_user(username, password, email):
    """Create a custom test user"""
    with app.app_context():
        # Check if user already exists
        existing = User.query.filter_by(username=username).first()
        if existing:
            print(f"❌ User '{username}' already exists!")
            return existing
        
        # Create user
        user = User(
            username=username,
            email=email,
            ip_address='127.0.0.1'
        )
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        print(f"✅ User '{username}' created successfully!")
        return user

if __name__ == '__main__':
    print("\n" + "=" * 50)
    print("   ZAKI FAUCET - Admin User Creation")
    print("=" * 50 + "\n")
    
    create_admin_user()
    
    print("\n💡 Tip: To disable reCAPTCHA for testing, set in config.py:")
    print("   RECAPTCHA_ENABLED = False")
    print("\n")


