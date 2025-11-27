# ZAKI Faucet 🚀

A modern cryptocurrency faucet application built with Flask and Python 3.13. Users can claim free crypto tokens and receive payments via FaucetPay.

![Python](https://img.shields.io/badge/Python-3.13-blue)
![Flask](https://img.shields.io/badge/Flask-3.0-green)
![License](https://img.shields.io/badge/License-MIT-yellow)

## Features ✨

- **16+ Cryptocurrencies**: BTC, ETH, LTC, DOGE, BCH, DASH, DGB, TRX, FEY, ZEC, SOL, MATIC, BNB, USDT, TON, XMR
- **Internal Token System**: 
  - 1 Token = 0.5 Satoshi (or equivalent smallest unit)
  - Collect tokens and convert to crypto
- **Two Claim Methods**:
  - **Instant Pay**: Get 50% sent directly to FaucetPay
  - **Collect Tokens**: Store tokens and withdraw at 1000+ tokens
- **Anti-Bot Protection**: Math CAPTCHA verification for all claims
- **15-minute Claim Cooldown** with visual countdown timer
- **1000 Token Minimum Withdrawal**
- **Modern UI** with custom ZAKI logo, animations and glassmorphism
- **Top 10 Leaderboard** showing top claimers
- **Recent Claims Display** showing last 10 claims
- **User Registration** with unique username, email, and IP validation
- **FaucetPay Integration** for instant payments

## Screenshots 📸

The app features a stunning cyberpunk-themed interface with:
- Animated gradient orbs in the background
- Glass-morphism cards
- Smooth animations and transitions
- Responsive design for all devices

## Installation 🔧

### Local Development

1. **Clone the repository**:
   ```bash
   git clone https://github.com/yourusername/ZAKI-Faucet.git
   cd ZAKI-Faucet
   ```

2. **Create a virtual environment**:
   ```bash
   python -m venv venv
   
   # Windows
   venv\Scripts\activate
   
   # Linux/Mac
   source venv/bin/activate
   ```

3. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Configure the application**:
   Edit `config.py` and set:
   - `SECRET_KEY`: A secure random string
   - `FAUCETPAY_API_KEY`: Your FaucetPay API key
   - `FAUCET_START_DATE`: Your faucet start date

5. **Run the application**:
   ```bash
   python app.py
   ```

6. **Access the app** at `http://localhost:5000`

## PythonAnywhere Deployment 🌐

### Step 1: Create Account
1. Go to [PythonAnywhere.com](https://www.pythonanywhere.com)
2. Create a free account (or paid for better performance)

### Step 2: Upload Files
1. Go to the **Files** tab
2. Create a new directory: `ZAKI-Faucet`
3. Upload all project files to this directory
   - OR use Git: Open a Bash console and run:
     ```bash
     git clone https://github.com/yourusername/ZAKI-Faucet.git
     ```

### Step 3: Create Virtual Environment
1. Go to the **Consoles** tab
2. Start a new **Bash** console
3. Run:
   ```bash
   cd ZAKI-Faucet
   python3.13 -m venv venv
   source venv/bin/activate
   pip install -r requirements.txt
   ```

### Step 4: Configure WSGI
1. Go to the **Web** tab
2. Click **Add a new web app**
3. Choose **Manual configuration**
4. Select **Python 3.13**
5. In the **Code** section:
   - Source code: `/home/YOUR_USERNAME/ZAKI-Faucet`
   - Working directory: `/home/YOUR_USERNAME/ZAKI-Faucet`
6. Edit the **WSGI configuration file** and replace contents with:
   ```python
   import sys
   import os

   project_home = '/home/YOUR_USERNAME/ZAKI-Faucet'
   if project_home not in sys.path:
       sys.path.insert(0, project_home)

   os.environ['FLASK_ENV'] = 'production'
   os.environ['SECRET_KEY'] = 'your-super-secret-production-key'
   os.environ['FAUCETPAY_API_KEY'] = 'your-faucetpay-api-key'

   from app import app as application
   ```

### Step 5: Set Virtual Environment Path
1. In the **Web** tab, under **Virtualenv**
2. Enter: `/home/YOUR_USERNAME/ZAKI-Faucet/venv`

### Step 6: Configure Static Files
1. In the **Web** tab, under **Static files**
2. Add:
   - URL: `/static/`
   - Directory: `/home/YOUR_USERNAME/ZAKI-Faucet/static`

### Step 7: Reload
1. Click the **Reload** button
2. Visit your site at `YOUR_USERNAME.pythonanywhere.com`

## FaucetPay Setup 💰

1. Create account at [FaucetPay.io](https://faucetpay.io)
2. Go to **Owner Area** → **API Keys**
3. Create a new API key
4. Add the API key to your environment variables or `config.py`

## Configuration ⚙️

Edit `config.py` to customize:

```python
# Claim Settings
CLAIM_COOLDOWN_MINUTES = 15  # Time between claims

# Token System
TOKEN_TO_CRYPTO_RATE = 0.5  # 1 token = 0.5 satoshi
MIN_WITHDRAW_TOKENS = 1000  # Minimum tokens to withdraw

# Claim amounts in TOKENS
MIN_INSTANT_TOKENS = 2   # Minimum for instant claims
MAX_INSTANT_TOKENS = 4   # Maximum for instant claims
MIN_COLLECT_TOKENS = 2   # Minimum for collect claims
MAX_COLLECT_TOKENS = 10  # Maximum for collect claims
INSTANT_PAY_PERCENTAGE = 50  # 50% for instant pay

# Bot Protection
CAPTCHA_ENABLED = True
CAPTCHA_DIFFICULTY = 'medium'  # easy, medium, hard

# Add/modify cryptocurrencies (16+ supported)
SUPPORTED_CURRENCIES = {
    'BTC': {
        'name': 'Bitcoin',
        'code': 'BTC',
        'unit': 'satoshi',
        'icon': 'fab fa-bitcoin',
        'color': '#f7931a',
        'gradient': 'linear-gradient(135deg, #f7931a 0%, #ffb347 100%)'
    },
    # ... ETH, LTC, DOGE, BCH, DASH, DGB, TRX, FEY, ZEC, SOL, MATIC, BNB, USDT, TON, XMR
}
```

## Project Structure 📁

```
ZAKI-Faucet/
├── app.py              # Flask application factory
├── config.py           # Configuration settings
├── models.py           # Database models
├── routes.py           # Flask routes/views
├── wsgi.py            # WSGI entry point for deployment
├── requirements.txt    # Python dependencies
├── templates/          # HTML templates
│   ├── base.html      # Base template
│   ├── home.html      # Home page
│   ├── login.html     # Login page
│   ├── register.html  # Registration page
│   ├── dashboard.html # User dashboard
│   ├── faucet.html    # Faucet claim page
│   └── profile.html   # User profile
└── static/            # Static files
    ├── style.css      # Main stylesheet
    └── script.js      # JavaScript
```

## Database Models 📊

- **User**: User accounts with username, FaucetPay email, password, IP
- **UserBalance**: User balances for each cryptocurrency
- **Claim**: Record of all claims made
- **LastClaim**: Tracks cooldown per user per currency
- **Withdrawal**: Record of withdrawals to FaucetPay
- **FaucetStats**: Global statistics per currency

## API Endpoints 🔌

- `GET /api/check-cooldown/<currency>` - Check if user can claim
- `GET /api/recent-claims/<currency>` - Get recent claims

## Security 🔒

- Passwords are hashed using Werkzeug's secure hashing
- One account per IP address
- Unique username and email validation
- CSRF protection via Flask-WTF
- Session-based authentication

## Adding New Cryptocurrencies 🪙

1. Add currency to `SUPPORTED_CURRENCIES` in `config.py`:
   ```python
   'NEW_COIN': {
       'name': 'New Coin Name',
       'code': 'NEW',
       'unit': 'smallest_unit',
       'min_instant': 1,
       'max_instant': 2,
       'min_collect': 1,
       'max_collect': 5,
       'icon': 'fas fa-icon-name',
       'color': '#hexcolor'
   }
   ```
2. The currency will automatically appear in the UI

## Troubleshooting 🔍

### Database Issues
```bash
# Reset database
rm zaki_faucet.db
python -c "from app import app, db; app.app_context().push(); db.create_all()"
```

### PythonAnywhere Issues
- Check error logs in the **Web** tab
- Ensure virtualenv path is correct
- Verify all files are uploaded
- Check WSGI configuration

## Contributing 🤝

1. Fork the repository
2. Create a feature branch
3. Commit your changes
4. Push to the branch
5. Open a Pull Request

## License 📄

This project is licensed under the MIT License.

## Support 💬

For issues and questions, please open a GitHub issue.

---

Made with ❤️ by ZAKI Faucet Team

