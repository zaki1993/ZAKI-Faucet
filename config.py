import os
from datetime import timedelta
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

def get_bool(key, default=False):
    """Get boolean from environment variable"""
    value = os.environ.get(key, str(default)).lower()
    return value in ('true', '1', 'yes', 'on')

def get_int(key, default=0):
    """Get integer from environment variable"""
    try:
        return int(os.environ.get(key, default))
    except (ValueError, TypeError):
        return default

def get_float(key, default=0.0):
    """Get float from environment variable"""
    try:
        return float(os.environ.get(key, default))
    except (ValueError, TypeError):
        return default

class Config:
    # ===========================================
    # CORE APPLICATION SETTINGS
    # ===========================================
    SECRET_KEY = os.environ.get('SECRET_KEY', 'zaki-faucet-change-in-production')
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL', 'sqlite:///zaki_faucet.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Flask environment
    FLASK_ENV = os.environ.get('FLASK_ENV', 'development')
    DEBUG = get_bool('FLASK_DEBUG', True)
    
    # ===========================================
    # FAUCET SETTINGS
    # ===========================================
    FAUCET_NAME = os.environ.get('FAUCET_NAME', 'ZAKI Faucet')
    FAUCET_START_DATE = os.environ.get('FAUCET_START_DATE', '2025-11-27')
    
    # Claim Settings
    CLAIM_COOLDOWN_MINUTES = get_int('CLAIM_COOLDOWN_MINUTES', 15)
    
    # Token System: Internal tokens that convert to crypto
    # 1 token = 0.5 satoshi (or equivalent smallest unit)
    TOKEN_TO_CRYPTO_RATE = get_float('TOKEN_TO_CRYPTO_RATE', 0.5)
    MIN_WITHDRAW_TOKENS = get_int('MIN_WITHDRAW_TOKENS', 1000)
    
    # Claim amounts in TOKENS (not satoshi)
    MIN_INSTANT_TOKENS = get_int('MIN_INSTANT_TOKENS', 2)
    MAX_INSTANT_TOKENS = get_int('MAX_INSTANT_TOKENS', 4)
    MIN_COLLECT_TOKENS = get_int('MIN_COLLECT_TOKENS', 2)
    MAX_COLLECT_TOKENS = get_int('MAX_COLLECT_TOKENS', 10)
    INSTANT_PAY_PERCENTAGE = get_int('INSTANT_PAY_PERCENTAGE', 50)
    
    # ===========================================
    # FAUCETPAY API
    # ===========================================
    FAUCETPAY_API_KEY = os.environ.get('FAUCETPAY_API_KEY', '')
    
    # ===========================================
    # GOOGLE RECAPTCHA v3
    # ===========================================
    RECAPTCHA_ENABLED = get_bool('RECAPTCHA_ENABLED', False)
    RECAPTCHA_SITE_KEY = os.environ.get('RECAPTCHA_SITE_KEY', '6LeIxAcTAAAAAJcZVRqyHh71UMIEGNQ_MXjiZKhI')
    RECAPTCHA_SECRET_KEY = os.environ.get('RECAPTCHA_SECRET_KEY', '6LeIxAcTAAAAAGG-vFI1TnRWxMZNFuojJ4WifJWe')
    RECAPTCHA_SCORE_THRESHOLD = get_float('RECAPTCHA_SCORE_THRESHOLD', 0.5)
    
    # ===========================================
    # ANTI-BOT PROTECTION
    # ===========================================
    ANTIBOT_MIN_FORM_TIME = get_int('ANTIBOT_MIN_FORM_TIME', 3)
    ANTIBOT_MAX_CLAIMS_PER_HOUR = get_int('ANTIBOT_MAX_CLAIMS_PER_HOUR', 10)
    ANTIBOT_HONEYPOT_ENABLED = get_bool('ANTIBOT_HONEYPOT_ENABLED', True)
    ANTIBOT_BROWSER_CHECK = get_bool('ANTIBOT_BROWSER_CHECK', True)
    
    # ===========================================
    # RATE LIMITING
    # ===========================================
    RATE_LIMIT_ENABLED = get_bool('RATE_LIMIT_ENABLED', True)
    RATE_LIMIT_PER_MINUTE = get_int('RATE_LIMIT_PER_MINUTE', 30)
    RATE_LIMIT_PER_HOUR = get_int('RATE_LIMIT_PER_HOUR', 200)
    
    # ===========================================
    # SECURITY & BANNING
    # ===========================================
    SUSPICIOUS_FAST_CLAIMS = get_int('SUSPICIOUS_FAST_CLAIMS', 5)
    SUSPICIOUS_PATTERN_THRESHOLD = get_int('SUSPICIOUS_PATTERN_THRESHOLD', 10)  # Increased from 3 to 10 attempts
    TEMP_BAN_DURATION_MINUTES = get_int('TEMP_BAN_DURATION_MINUTES', 60)
    PASSWORD_RESET_TOKEN_EXPIRY_MINUTES = get_int('PASSWORD_RESET_TOKEN_EXPIRY_MINUTES', 30)
    
    # ===========================================
    # LEVELING SYSTEM
    # ===========================================
    # XP rewards for actions
    XP_PER_CLAIM = get_int('XP_PER_CLAIM', 10)  # Base XP per claim
    XP_PER_WITHDRAWAL = get_int('XP_PER_WITHDRAWAL', 50)  # XP per withdrawal
    
    # Level bonuses configuration (level: {bonuses})
    LEVEL_BONUSES = {
        # Early levels (1-10): Small bonuses
        1: {'cooldown_reduction': 0, 'token_multiplier': 1.0, 'instant_pay_bonus': 0, 'withdrawal_reduction': 0},
        5: {'cooldown_reduction': 5, 'token_multiplier': 1.05, 'instant_pay_bonus': 2, 'withdrawal_reduction': 0},
        10: {'cooldown_reduction': 10, 'token_multiplier': 1.10, 'instant_pay_bonus': 5, 'withdrawal_reduction': 5},
        
        # Mid levels (15-50): Moderate bonuses
        15: {'cooldown_reduction': 15, 'token_multiplier': 1.15, 'instant_pay_bonus': 7, 'withdrawal_reduction': 10},
        20: {'cooldown_reduction': 20, 'token_multiplier': 1.20, 'instant_pay_bonus': 10, 'withdrawal_reduction': 15},
        25: {'cooldown_reduction': 25, 'token_multiplier': 1.25, 'instant_pay_bonus': 12, 'withdrawal_reduction': 20},
        30: {'cooldown_reduction': 30, 'token_multiplier': 1.30, 'instant_pay_bonus': 15, 'withdrawal_reduction': 25},
        35: {'cooldown_reduction': 35, 'token_multiplier': 1.35, 'instant_pay_bonus': 17, 'withdrawal_reduction': 30},
        40: {'cooldown_reduction': 40, 'token_multiplier': 1.40, 'instant_pay_bonus': 20, 'withdrawal_reduction': 35},
        45: {'cooldown_reduction': 45, 'token_multiplier': 1.45, 'instant_pay_bonus': 22, 'withdrawal_reduction': 40},
        50: {'cooldown_reduction': 50, 'token_multiplier': 1.50, 'instant_pay_bonus': 25, 'withdrawal_reduction': 45},
        
        # High levels (55-90): Great bonuses
        55: {'cooldown_reduction': 52, 'token_multiplier': 1.55, 'instant_pay_bonus': 27, 'withdrawal_reduction': 47},
        60: {'cooldown_reduction': 54, 'token_multiplier': 1.60, 'instant_pay_bonus': 30, 'withdrawal_reduction': 50},
        65: {'cooldown_reduction': 56, 'token_multiplier': 1.65, 'instant_pay_bonus': 32, 'withdrawal_reduction': 52},
        70: {'cooldown_reduction': 58, 'token_multiplier': 1.70, 'instant_pay_bonus': 35, 'withdrawal_reduction': 55},
        75: {'cooldown_reduction': 60, 'token_multiplier': 1.75, 'instant_pay_bonus': 37, 'withdrawal_reduction': 57},
        80: {'cooldown_reduction': 62, 'token_multiplier': 1.80, 'instant_pay_bonus': 40, 'withdrawal_reduction': 60},
        85: {'cooldown_reduction': 64, 'token_multiplier': 1.85, 'instant_pay_bonus': 42, 'withdrawal_reduction': 62},
        90: {'cooldown_reduction': 66, 'token_multiplier': 1.90, 'instant_pay_bonus': 45, 'withdrawal_reduction': 65},
        
        # Max level (100): Ultimate bonuses
        95: {'cooldown_reduction': 68, 'token_multiplier': 1.95, 'instant_pay_bonus': 47, 'withdrawal_reduction': 67},
        100: {'cooldown_reduction': 70, 'token_multiplier': 2.0, 'instant_pay_bonus': 50, 'withdrawal_reduction': 70},
    }
    
    # Helper function to get bonuses for any level (interpolates between milestone levels)
    @staticmethod
    def get_level_bonuses_for_level(level):
        """Get bonuses for a specific level, interpolating between milestones"""
        if level <= 1:
            return Config.LEVEL_BONUSES[1]
        
        # Find the highest milestone level <= current level
        milestone_levels = sorted([l for l in Config.LEVEL_BONUSES.keys() if l <= level])
        if not milestone_levels:
            return Config.LEVEL_BONUSES[1]
        
        highest_milestone = milestone_levels[-1]
        return Config.LEVEL_BONUSES[highest_milestone]
    
    # ===========================================
    # SUPPORTED CRYPTOCURRENCIES
    # ===========================================
    # All FaucetPay Supported Cryptocurrencies
    # token_rate: How many crypto units (satoshi, gwei, etc.) = 1 token
    SUPPORTED_CURRENCIES = {
        'BTC': {
            'name': 'Bitcoin',
            'code': 'BTC',
            'unit': 'satoshi',
            'token_rate': 1.0,  # 1 token = 1.0 satoshi
            'icon': 'fab fa-bitcoin',
            'color': '#f7931a',
            'gradient': 'linear-gradient(135deg, #f7931a 0%, #ffb347 100%)'
        },
        'ETH': {
            'name': 'Ethereum',
            'code': 'ETH',
            'unit': 'gwei',
            'token_rate': 1.0,  # 1 token = 1.0 gwei
            'icon': 'fab fa-ethereum',
            'color': '#627eea',
            'gradient': 'linear-gradient(135deg, #627eea 0%, #8b9dc3 100%)'
        },
        'LTC': {
            'name': 'Litecoin',
            'code': 'LTC',
            'unit': 'litoshi',
            'token_rate': 0.5,  # 1 token = 0.5 litoshi
            'icon': 'fas fa-coins',
            'color': '#bfbbbb',
            'gradient': 'linear-gradient(135deg, #bfbbbb 0%, #d4d4d4 100%)'
        },
        'DOGE': {
            'name': 'Dogecoin',
            'code': 'DOGE',
            'unit': 'satoshi',
            'token_rate': 1.0,  # 1 token = 1 DOGE satoshi
            'icon': 'fas fa-dog',
            'color': '#c2a633',
            'gradient': 'linear-gradient(135deg, #c2a633 0%, #e8d174 100%)'
        },
        'BCH': {
            'name': 'Bitcoin Cash',
            'code': 'BCH',
            'unit': 'satoshi',
            'token_rate': 1.0,  # 1 token = 1.0 satoshi
            'icon': 'fas fa-bitcoin-sign',
            'color': '#8dc351',
            'gradient': 'linear-gradient(135deg, #8dc351 0%, #a8e063 100%)'
        },
        'DASH': {
            'name': 'Dash',
            'code': 'DASH',
            'unit': 'duff',
            'token_rate': 1.0,  # 1 token = 1.0 duff
            'icon': 'fas fa-bolt',
            'color': '#008ce7',
            'gradient': 'linear-gradient(135deg, #008ce7 0%, #4da3ff 100%)'
        },
        'DGB': {
            'name': 'DigiByte',
            'code': 'DGB',
            'unit': 'satoshi',
            'token_rate': 1.0,  # 1 token = 1 satoshi
            'icon': 'fas fa-cube',
            'color': '#006ad2',
            'gradient': 'linear-gradient(135deg, #006ad2 0%, #4d9de0 100%)'
        },
        'TRX': {
            'name': 'Tron',
            'code': 'TRX',
            'unit': 'sun',
            'token_rate': 1.0,  # 1 token = 1 sun
            'icon': 'fas fa-circle-nodes',
            'color': '#eb0029',
            'gradient': 'linear-gradient(135deg, #eb0029 0%, #ff4d6a 100%)'
        },
        'FEY': {
            'name': 'Feyorra',
            'code': 'FEY',
            'unit': 'fey',
            'token_rate': 1.0,  # 1 token = 1 fey
            'icon': 'fas fa-feather',
            'color': '#f7931a',
            'gradient': 'linear-gradient(135deg, #f7931a 0%, #ffc107 100%)'
        },
        'ZEC': {
            'name': 'Zcash',
            'code': 'ZEC',
            'unit': 'zatoshi',
            'token_rate': 1.0,  # 1 token = 1.0 zatoshi
            'icon': 'fas fa-shield-halved',
            'color': '#ecb244',
            'gradient': 'linear-gradient(135deg, #ecb244 0%, #f5d78e 100%)'
        },
        'SOL': {
            'name': 'Solana',
            'code': 'SOL',
            'unit': 'lamport',
            'token_rate': 1.0,  # 1 token = 1.0 lamport
            'icon': 'fas fa-sun',
            'color': '#9945ff',
            'gradient': 'linear-gradient(135deg, #9945ff 0%, #14f195 100%)'
        },
        'MATIC': {
            'name': 'Polygon',
            'code': 'MATIC',
            'unit': 'wei',
            'token_rate': 1.0,  # 1 token = 1.0 wei
            'icon': 'fas fa-hexagon-vertical-nft',
            'color': '#8247e5',
            'gradient': 'linear-gradient(135deg, #8247e5 0%, #a87fff 100%)'
        },
        'BNB': {
            'name': 'BNB',
            'code': 'BNB',
            'unit': 'jager',
            'token_rate': 1.0,  # 1 token = 1.0 jager
            'icon': 'fas fa-diamond',
            'color': '#f3ba2f',
            'gradient': 'linear-gradient(135deg, #f3ba2f 0%, #ffe066 100%)'
        },
        'USDT': {
            'name': 'Tether',
            'code': 'USDT',
            'unit': 'cent',
            'token_rate': 1.0,  # 1 token = 1.0 cent
            'icon': 'fas fa-dollar-sign',
            'color': '#26a17b',
            'gradient': 'linear-gradient(135deg, #26a17b 0%, #50c9a3 100%)'
        },
        'TON': {
            'name': 'Toncoin',
            'code': 'TON',
            'unit': 'nanoton',
            'token_rate': 1.0,  # 1 token = 1.0 nanoton
            'icon': 'fas fa-gem',
            'color': '#0098ea',
            'gradient': 'linear-gradient(135deg, #0098ea 0%, #45b7ff 100%)'
        },
        'XMR': {
            'name': 'Monero',
            'code': 'XMR',
            'unit': 'piconero',
            'token_rate': 1.0,  # 1 token = 1.0 piconero
            'icon': 'fas fa-mask',
            'color': '#ff6600',
            'gradient': 'linear-gradient(135deg, #ff6600 0%, #ff9248 100%)'
        }
    }
