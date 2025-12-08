#!/usr/bin/env python3
"""
Daily cryptocurrency rate updater
Run this script daily to update token conversion rates based on current market prices.

For PythonAnywhere:
1. Upload this file to /home/streetzaki/freecrypto/
2. Go to Tasks tab and create a scheduled task:
   - Command: python3.10 /home/streetzaki/freecrypto/update_rates.py
   - Hour: 0 (midnight UTC)
   - Minute: 0
   - Enabled: Yes
"""

import sys
import os

# Add project directory to path
project_home = '/home/streetzaki/freecrypto'
if os.path.exists(project_home):
    sys.path.insert(0, project_home)
else:
    # Fallback for local development
    project_home = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, project_home)

# Change to project directory
os.chdir(project_home)

# Load environment variables
from dotenv import load_dotenv
load_dotenv(os.path.join(project_home, '.env'))

# Initialize Flask app and database
from app import create_app
from models import db, CryptoRate

def main():
    """Update cryptocurrency rates from CoinGecko API"""
    app = create_app()
    
    with app.app_context():
        print("=" * 60)
        print("Updating Cryptocurrency Rates")
        print("=" * 60)
        print(f"Time: {db.session.execute(db.text('SELECT datetime("now")')).scalar()}")
        print()
        
        success, message = CryptoRate.update_all_rates()
        
        if success:
            print(f"✅ {message}")
            print()
            print("Current rates:")
            rates = CryptoRate.query.order_by(CryptoRate.currency).all()
            for rate in rates:
                print(f"  {rate.currency:6} | Token Rate: {rate.token_rate:6.2f} | "
                      f"USD: ${rate.usd_price:,.2f} | Updated: {rate.last_updated}")
        else:
            print(f"❌ Error: {message}")
            print()
            print("Using fallback rates from config...")
            sys.exit(1)
        
        print()
        print("=" * 60)
        print("Rate update completed successfully!")
        print("=" * 60)

if __name__ == '__main__':
    main()

