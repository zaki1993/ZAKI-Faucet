"""Verify that all tokens have equal USD value"""
from app import create_app
from models import CryptoRate

app = create_app()
with app.app_context():
    rates = CryptoRate.query.order_by(CryptoRate.currency).all()
    
    units_per_coin = {
        'BTC': 100_000_000,
        'ETH': 1_000_000_000,
        'LTC': 100_000_000,
        'DOGE': 100_000_000,
        'BCH': 100_000_000,
        'DASH': 100_000_000,
        'DGB': 100_000_000,
        'TRX': 1_000_000,
        'ZEC': 100_000_000,
        'SOL': 1_000_000_000,
        'MATIC': 1_000_000_000_000_000_000,
        'BNB': 1_000_000_000_000_000_000,
        'USDT': 100,
        'TON': 1_000_000_000,
        'XMR': 1_000_000_000_000,
        'FEY': 1_000_000_000_000_000_000,
    }
    
    print("=" * 80)
    print("USD Value per Token (should be equal for all currencies)")
    print("=" * 80)
    
    usd_values = []
    for r in rates:
        units = units_per_coin.get(r.currency, 100_000_000)
        usd_per_token = (r.token_rate / units) * r.usd_price
        usd_values.append(usd_per_token)
        print(f"{r.currency:6} | Rate: {r.token_rate:20.2f} | USD/token: ${usd_per_token:.12f}")
    
    print("=" * 80)
    if usd_values:
        min_val = min(usd_values)
        max_val = max(usd_values)
        diff = max_val - min_val
        diff_pct = (diff / min_val) * 100 if min_val > 0 else 0
        print(f"Min USD/token: ${min_val:.12f}")
        print(f"Max USD/token: ${max_val:.12f}")
        print(f"Difference: ${diff:.12f} ({diff_pct:.4f}%)")
        if diff_pct < 1.0:
            print("✅ SUCCESS: All tokens have equal USD value!")
        else:
            print("⚠️  Some variation in USD values")

