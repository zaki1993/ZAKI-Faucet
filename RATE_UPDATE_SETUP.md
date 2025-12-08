# Automatic Rate Update Setup Guide

This guide explains how to set up automatic daily cryptocurrency rate updates for ZAKI Faucet.

## Overview

The system uses **CoinGecko's free API** (no API key required) to fetch real-time cryptocurrency prices and automatically calculate token conversion rates. Rates are updated daily to maintain consistent USD value per token across all currencies.

## How It Works

1. **CryptoRate Model**: Stores current rates in the database
2. **CoinGecko API**: Fetches real-time prices for all supported cryptocurrencies
3. **Rate Calculation**: Calculates token rates to maintain consistent USD value per token
4. **Automatic Updates**: Scheduled task runs daily to update rates

## Setup Instructions

### For PythonAnywhere

1. **Upload the update script**:
   - Make sure `update_rates.py` is in your project directory: `/home/streetzaki/freecrypto/`

2. **Initialize rates** (first time only):
   - Open a Python console in PythonAnywhere
   - Run:
     ```python
     from app import create_app
     from models import db, CryptoRate
     app = create_app()
     with app.app_context():
         db.create_all()  # Create tables if needed
         success, msg = CryptoRate.update_all_rates()
         print(msg)
     ```

3. **Set up scheduled task**:
   - Go to **Tasks** tab in PythonAnywhere dashboard
   - Click **Create a new scheduled task**
   - Fill in:
     - **Command**: `python3.10 /home/streetzaki/freecrypto/update_rates.py`
     - **Hour**: `0` (midnight UTC)
     - **Minute**: `0`
     - **Enabled**: ✅ Yes
   - Click **Create**

4. **Test the update**:
   - You can manually run the update script from the console:
     ```bash
     python3.10 /home/streetzaki/freecrypto/update_rates.py
     ```

### For Local Development

1. **Run the local update script**:
   ```bash
   python update_rates_local.py
   ```

2. **Set up cron job** (Linux/Mac):
   ```bash
   # Edit crontab
   crontab -e
   
   # Add this line to run daily at midnight:
   0 0 * * * cd /path/to/ZAKI-Faucet && python3 update_rates_local.py >> /path/to/logs/rate_update.log 2>&1
   ```

3. **Windows Task Scheduler**:
   - Open Task Scheduler
   - Create Basic Task
   - Set trigger: Daily at midnight
   - Action: Start a program
   - Program: `python`
   - Arguments: `update_rates_local.py`
   - Start in: `D:\personal\ZAKI-Faucet`

## Rate Calculation Logic

The system maintains consistent USD value per token across all currencies:

- **Base**: 1 BTC token = 0.5 satoshi
- **Calculation**: For other currencies, rates are calculated so that 1 token has the same USD value as 1 BTC token
- **Example**: If DOGE is 100x cheaper than BTC, DOGE tokens will have a higher rate (e.g., 1 token = 50 DOGE satoshis)

## Manual Rate Update

You can manually trigger a rate update from Python:

```python
from app import create_app
from models import db, CryptoRate

app = create_app()
with app.app_context():
    success, message = CryptoRate.update_all_rates()
    print(f"Success: {success}")
    print(f"Message: {message}")
```

## Viewing Current Rates

Check current rates in the database:

```python
from app import create_app
from models import CryptoRate

app = create_app()
with app.app_context():
    rates = CryptoRate.query.all()
    for rate in rates:
        print(f"{rate.currency}: {rate.token_rate} tokens per unit")
        print(f"  USD Price: ${rate.usd_price:,.2f}")
        print(f"  Last Updated: {rate.last_updated}")
```

## Troubleshooting

### Rates not updating?
- Check PythonAnywhere Tasks tab for errors
- Verify the script path is correct
- Check that CoinGecko API is accessible (no firewall blocking)

### API rate limits?
- CoinGecko free tier: 10-50 calls/minute
- Daily updates should not hit limits
- If needed, add delays between requests

### Fallback behavior
- If API fails, system uses default rates from `config.py`
- Check logs for error messages
- Verify internet connectivity on PythonAnywhere

## Supported Currencies

All currencies supported by FaucetPay:
- BTC, ETH, LTC, DOGE, BCH, DASH, DGB, TRX, FEY, ZEC, SOL, MATIC, BNB, USDT, TON, XMR

## Notes

- Rates update automatically once per day at midnight UTC
- You can manually trigger updates anytime
- Rates are stored in the database and persist between updates
- If an update fails, previous rates continue to be used

