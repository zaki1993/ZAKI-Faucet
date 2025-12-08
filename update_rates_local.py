#!/usr/bin/env python3
"""
Local development version of rate updater
Run this manually to test rate updates on your local machine
"""

import sys
import os

# Add project directory to path
project_home = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_home)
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
        print("Updating Cryptocurrency Rates (Local)")
        print("=" * 60)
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
        
        print()
        print("=" * 60)

if __name__ == '__main__':
    main()

