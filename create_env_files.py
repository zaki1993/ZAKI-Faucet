"""Script to create .env.example file"""

env_example_content = """# ZAKI FAUCET CONFIGURATION TEMPLATE
# Copy this file to .env and fill in your actual values
# NEVER commit .env to version control!

# CORE APPLICATION SETTINGS
# Generate a secure key: python -c "import secrets; print(secrets.token_hex(32))"
SECRET_KEY=your-secret-key-here
DATABASE_URL=sqlite:///zaki_faucet.db
FLASK_ENV=production
FLASK_DEBUG=False

# FAUCET SETTINGS
FAUCET_NAME=ZAKI Faucet
FAUCET_START_DATE=2025-11-27
CLAIM_COOLDOWN_MINUTES=15
TOKEN_TO_CRYPTO_RATE=0.5
MIN_WITHDRAW_TOKENS=1000
MIN_INSTANT_TOKENS=2
MAX_INSTANT_TOKENS=4
MIN_COLLECT_TOKENS=2
MAX_COLLECT_TOKENS=10
INSTANT_PAY_PERCENTAGE=50

# FAUCETPAY API (REQUIRED)
# Get your API key from: https://faucetpay.io/page/api-keys
FAUCETPAY_API_KEY=your-faucetpay-api-key-here

# GOOGLE RECAPTCHA v3 (RECOMMENDED FOR PRODUCTION)
# Get keys from: https://www.google.com/recaptcha/admin
RECAPTCHA_ENABLED=True
RECAPTCHA_SITE_KEY=your-recaptcha-site-key
RECAPTCHA_SECRET_KEY=your-recaptcha-secret-key
RECAPTCHA_SCORE_THRESHOLD=0.5

# ANTI-BOT PROTECTION
ANTIBOT_MIN_FORM_TIME=3
ANTIBOT_MAX_CLAIMS_PER_HOUR=10
ANTIBOT_HONEYPOT_ENABLED=True
ANTIBOT_BROWSER_CHECK=True

# RATE LIMITING
RATE_LIMIT_ENABLED=True
RATE_LIMIT_PER_MINUTE=30
RATE_LIMIT_PER_HOUR=200

# SECURITY
SUSPICIOUS_PATTERN_THRESHOLD=3
TEMP_BAN_DURATION_MINUTES=60
"""

with open('.env.example', 'w') as f:
    f.write(env_example_content)

print('.env.example created successfully')

