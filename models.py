from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timezone, timedelta

db = SQLAlchemy()

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)  # FaucetPay email
    password_hash = db.Column(db.String(256), nullable=False)
    ip_address = db.Column(db.String(45), nullable=False, index=True)  # IPv6 can be up to 45 chars
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    is_active = db.Column(db.Boolean, default=True)
    is_admin = db.Column(db.Boolean, default=False, nullable=False)
    
    # Leveling System
    experience_points = db.Column(db.BigInteger, default=0, nullable=False)
    level = db.Column(db.Integer, default=1, nullable=False, index=True)
    
    # Relationships
    balance = db.relationship('UserBalance', backref='user', uselist=False, cascade='all, delete-orphan')
    claims = db.relationship('Claim', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    last_claims = db.relationship('LastClaim', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def get_token_balance(self):
        """Get user global TOKEN balance"""
        balance = UserBalance.query.filter_by(user_id=self.id).first()
        return balance.tokens if balance else 0
    
    def add_tokens(self, tokens):
        """Add TOKENS to user global balance"""
        balance = UserBalance.query.filter_by(user_id=self.id).first()
        if balance:
            balance.tokens += tokens
        else:
            balance = UserBalance(user_id=self.id, tokens=tokens)
            db.session.add(balance)
        db.session.commit()
        return balance.tokens
    
    def subtract_tokens(self, tokens):
        """Subtract TOKENS from user global balance"""
        balance = UserBalance.query.filter_by(user_id=self.id).first()
        if balance and balance.tokens >= tokens:
            balance.tokens -= tokens
            db.session.commit()
            return True
        return False
    
    def get_total_claimed_tokens(self, currency=None):
        """Get total TOKENS claimed by user"""
        query = Claim.query.filter_by(user_id=self.id)
        if currency:
            query = query.filter_by(currency=currency)
        return sum(claim.tokens for claim in query.all())
    
    def can_claim(self, currency):
        """Check if user can claim (cooldown check with level bonuses)"""
        from config import Config
        last_claim = LastClaim.query.filter_by(user_id=self.id, currency=currency).first()
        if not last_claim:
            return True, 0
        
        now = datetime.now(timezone.utc)
        
        # Handle timezone-naive datetime from database
        last_claim_time = last_claim.last_claim_time
        if last_claim_time and last_claim_time.tzinfo is None:
            last_claim_time = last_claim_time.replace(tzinfo=timezone.utc)
        
        time_diff = (now - last_claim_time).total_seconds() if last_claim_time else 999999
        
        # Get effective cooldown with level bonuses
        effective_cooldown_minutes = self.get_effective_cooldown(Config.CLAIM_COOLDOWN_MINUTES)
        cooldown_seconds = effective_cooldown_minutes * 60
        
        if time_diff >= cooldown_seconds:
            return True, 0
        else:
            remaining = int(cooldown_seconds - time_diff)
            return False, remaining
    
    def update_last_claim(self, currency):
        """Update the last claim time for a currency"""
        last_claim = LastClaim.query.filter_by(user_id=self.id, currency=currency).first()
        if last_claim:
            last_claim.last_claim_time = datetime.now(timezone.utc)
        else:
            last_claim = LastClaim(user_id=self.id, currency=currency, last_claim_time=datetime.now(timezone.utc))
            db.session.add(last_claim)
        db.session.commit()
    
    def add_experience(self, xp_amount):
        """Add experience points and check for level up"""
        self.experience_points += xp_amount
        old_level = self.level
        
        # Calculate new level based on XP
        new_level = self.calculate_level_from_xp(self.experience_points)
        
        if new_level > self.level:
            self.level = new_level
            level_up = True
            new_level_num = new_level
        else:
            level_up = False
            new_level_num = None
        
        db.session.commit()
        return level_up, new_level_num, old_level
    
    @staticmethod
    def calculate_level_from_xp(xp):
        """Calculate level from total XP using exponential formula"""
        # Formula: XP required = 100 * level^1.5
        # Reverse: level = (XP / 100)^(2/3)
        if xp <= 0:
            return 1
        
        level = int((xp / 100) ** (2/3)) + 1
        return min(level, 100)  # Cap at level 100
    
    @staticmethod
    def get_xp_for_level(level):
        """Get XP required to reach a specific level"""
        if level <= 1:
            return 0
        # Formula: XP = 100 * (level - 1)^1.5
        return int(100 * ((level - 1) ** 1.5))
    
    def get_xp_progress(self):
        """Get XP progress for current level"""
        current_level_xp = self.get_xp_for_level(self.level)
        next_level_xp = self.get_xp_for_level(self.level + 1)
        xp_in_level = self.experience_points - current_level_xp
        xp_needed = next_level_xp - current_level_xp
        
        if xp_needed == 0:
            return 100, 0, 0
        
        progress = (xp_in_level / xp_needed) * 100
        return min(progress, 100), xp_in_level, xp_needed
    
    def get_level_bonuses(self):
        """Get bonuses for current level"""
        from config import Config
        level_config = Config.get_level_bonuses_for_level(self.level)
        
        return {
            'cooldown_reduction': level_config.get('cooldown_reduction', 0),  # Percentage
            'token_multiplier': level_config.get('token_multiplier', 1.0),  # Multiplier
            'instant_pay_bonus': level_config.get('instant_pay_bonus', 0),  # Percentage
            'withdrawal_reduction': level_config.get('withdrawal_reduction', 0),  # Percentage
        }
    
    def get_effective_cooldown(self, base_cooldown_minutes):
        """Get effective cooldown with level bonuses"""
        bonuses = self.get_level_bonuses()
        reduction = bonuses['cooldown_reduction']
        effective = base_cooldown_minutes * (1 - reduction / 100)
        return max(1, int(effective))  # Minimum 1 minute
    
    def __repr__(self):
        return f'<User {self.username}>'


class UserBalance(db.Model):
    __tablename__ = 'user_balances'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, unique=True)
    tokens = db.Column(db.BigInteger, default=0)  # Global tokens (can be converted to any currency)
    
    def get_crypto_amount(self, currency):
        """Convert tokens to actual crypto amount using currency-specific rate from database"""
        token_rate = CryptoRate.get_rate(currency)
        return int(self.tokens * token_rate)
    
    def __repr__(self):
        return f'<UserBalance {self.user_id}: {self.tokens} tokens>'


class LastClaim(db.Model):
    __tablename__ = 'last_claims'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    currency = db.Column(db.String(10), nullable=False)
    last_claim_time = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    
    __table_args__ = (
        db.UniqueConstraint('user_id', 'currency', name='unique_user_currency_claim'),
    )
    
    def __repr__(self):
        return f'<LastClaim {self.user_id}:{self.currency}>'


class Claim(db.Model):
    __tablename__ = 'claims'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    currency = db.Column(db.String(10), nullable=False, index=True)
    tokens = db.Column(db.BigInteger, nullable=False)  # Tokens claimed
    crypto_amount = db.Column(db.BigInteger, nullable=False)  # Actual crypto sent (if instant)
    claim_type = db.Column(db.String(20), nullable=False)  # 'instant' or 'collect'
    faucetpay_email = db.Column(db.String(120), nullable=False)
    ip_address = db.Column(db.String(45), nullable=False)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    status = db.Column(db.String(20), default='pending')  # pending, sent, failed, collected
    
    def __repr__(self):
        return f'<Claim {self.id}:{self.currency}={self.tokens} tokens>'


class Withdrawal(db.Model):
    __tablename__ = 'withdrawals'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    currency = db.Column(db.String(10), nullable=False)
    tokens = db.Column(db.BigInteger, nullable=False)  # Tokens withdrawn
    crypto_amount = db.Column(db.BigInteger, nullable=False)  # Actual crypto sent
    faucetpay_email = db.Column(db.String(120), nullable=False)
    status = db.Column(db.String(20), default='pending')  # pending, completed, failed
    transaction_id = db.Column(db.String(100), nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    completed_at = db.Column(db.DateTime, nullable=True)
    
    user = db.relationship('User', backref=db.backref('withdrawals', lazy='dynamic'))
    
    def __repr__(self):
        return f'<Withdrawal {self.id}:{self.currency}={self.tokens} tokens>'


class PasswordResetToken(db.Model):
    """Password reset tokens hashed at rest."""
    __tablename__ = 'password_reset_tokens'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    token_hash = db.Column(db.String(64), nullable=False, unique=True, index=True)
    expires_at = db.Column(db.DateTime, nullable=False, index=True)
    used = db.Column(db.Boolean, default=False, nullable=False, index=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    
    user = db.relationship('User', backref=db.backref('password_reset_tokens', lazy='dynamic'))
    
    def is_expired(self):
        now = datetime.now(timezone.utc)
        expires_at = self.expires_at
        if expires_at and expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
        return expires_at < now

class FaucetStats(db.Model):
    __tablename__ = 'faucet_stats'
    
    id = db.Column(db.Integer, primary_key=True)
    currency = db.Column(db.String(10), unique=True, nullable=False)
    total_tokens_claimed = db.Column(db.BigInteger, default=0)
    total_crypto_sent = db.Column(db.BigInteger, default=0)
    total_claims = db.Column(db.Integer, default=0)
    
    @staticmethod
    def get_or_create(currency):
        stats = FaucetStats.query.filter_by(currency=currency).first()
        if not stats:
            stats = FaucetStats(currency=currency, total_tokens_claimed=0, total_crypto_sent=0, total_claims=0)
            db.session.add(stats)
            db.session.commit()
        return stats
    
    @staticmethod
    def add_claim(currency, tokens, crypto_amount=0):
        stats = FaucetStats.get_or_create(currency)
        stats.total_tokens_claimed += tokens
        stats.total_crypto_sent += crypto_amount
        stats.total_claims += 1
        db.session.commit()
    
    def __repr__(self):
        return f'<FaucetStats {self.currency}={self.total_tokens_claimed} tokens>'


# ===========================================
# ANTI-BOT MODELS
# ===========================================

class IPRateLimit(db.Model):
    """Track request rates per IP address"""
    __tablename__ = 'ip_rate_limits'
    
    id = db.Column(db.Integer, primary_key=True)
    ip_address = db.Column(db.String(45), nullable=False, index=True)
    request_count = db.Column(db.Integer, default=0)
    window_start = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    hourly_count = db.Column(db.Integer, default=0)
    hourly_window_start = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    
    @staticmethod
    def check_and_increment(ip_address):
        """Check if IP is rate limited and increment counters"""
        from config import Config
        now = datetime.now(timezone.utc)
        
        record = IPRateLimit.query.filter_by(ip_address=ip_address).first()
        if not record:
            record = IPRateLimit(ip_address=ip_address, request_count=1, window_start=now,
                                hourly_count=1, hourly_window_start=now)
            db.session.add(record)
            db.session.commit()
            return True, "OK"
        
        # Handle timezone-naive datetimes from database
        window_start = record.window_start
        if window_start and window_start.tzinfo is None:
            window_start = window_start.replace(tzinfo=timezone.utc)
        
        hourly_window_start = record.hourly_window_start
        if hourly_window_start and hourly_window_start.tzinfo is None:
            hourly_window_start = hourly_window_start.replace(tzinfo=timezone.utc)
        
        # Check minute window (reset if >1 minute old)
        minute_diff = (now - window_start).total_seconds() if window_start else 999
        if minute_diff > 60:
            record.request_count = 1
            record.window_start = now
        else:
            record.request_count += 1
            if record.request_count > Config.RATE_LIMIT_PER_MINUTE:
                return False, "Too many requests. Please slow down."
        
        # Check hourly window (reset if >1 hour old)
        hour_diff = (now - hourly_window_start).total_seconds() if hourly_window_start else 9999
        if hour_diff > 3600:
            record.hourly_count = 1
            record.hourly_window_start = now
        else:
            record.hourly_count += 1
            if record.hourly_count > Config.RATE_LIMIT_PER_HOUR:
                return False, "Hourly request limit exceeded. Please try again later."
        
        db.session.commit()
        return True, "OK"


class IPBan(db.Model):
    """Temporary and permanent IP bans"""
    __tablename__ = 'ip_bans'
    
    id = db.Column(db.Integer, primary_key=True)
    ip_address = db.Column(db.String(45), nullable=False, unique=True, index=True)
    reason = db.Column(db.String(255), nullable=False)
    is_permanent = db.Column(db.Boolean, default=False)
    banned_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    expires_at = db.Column(db.DateTime, nullable=True)
    strike_count = db.Column(db.Integer, default=1)
    
    @staticmethod
    def is_banned(ip_address):
        """Check if IP is currently banned"""
        ban = IPBan.query.filter_by(ip_address=ip_address).first()
        if not ban:
            return False, None
        
        if ban.is_permanent:
            return True, "Your IP has been permanently banned."
        
        now = datetime.now(timezone.utc)
        
        # Handle timezone-naive datetime from database
        expires_at = ban.expires_at
        if expires_at:
            if expires_at.tzinfo is None:
                expires_at = expires_at.replace(tzinfo=timezone.utc)
            
            if now < expires_at:
                remaining = int((expires_at - now).total_seconds() / 60)
                return True, f"Your IP is temporarily banned. Try again in {remaining} minutes."
            else:
                # Ban expired, remove it
                db.session.delete(ban)
                db.session.commit()
        
        return False, None
    
    @staticmethod
    def add_strike(ip_address, reason):
        """Add a strike to an IP. After threshold, ban temporarily."""
        from config import Config
        
        ban = IPBan.query.filter_by(ip_address=ip_address).first()
        now = datetime.now(timezone.utc)
        
        if ban:
            ban.strike_count += 1
            ban.reason = reason
            
            if ban.strike_count >= Config.SUSPICIOUS_PATTERN_THRESHOLD:
                # Temporary ban
                ban.expires_at = now + timedelta(minutes=Config.TEMP_BAN_DURATION_MINUTES)
        else:
            ban = IPBan(
                ip_address=ip_address,
                reason=reason,
                strike_count=1
            )
            db.session.add(ban)
        
        db.session.commit()
        return ban.strike_count


class SuspiciousActivity(db.Model):
    """Log suspicious bot-like activity"""
    __tablename__ = 'suspicious_activities'
    
    id = db.Column(db.Integer, primary_key=True)
    ip_address = db.Column(db.String(45), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    activity_type = db.Column(db.String(50), nullable=False)  # 'fast_submit', 'honeypot', 'low_recaptcha', etc.
    details = db.Column(db.Text, nullable=True)
    recaptcha_score = db.Column(db.Float, nullable=True)
    user_agent = db.Column(db.String(500), nullable=True)
    created_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc), index=True)
    
    @staticmethod
    def log_activity(ip_address, activity_type, details=None, user_id=None, recaptcha_score=None, user_agent=None):
        """Log suspicious activity and return strike count"""
        activity = SuspiciousActivity(
            ip_address=ip_address,
            user_id=user_id,
            activity_type=activity_type,
            details=details,
            recaptcha_score=recaptcha_score,
            user_agent=user_agent
        )
        db.session.add(activity)
        db.session.commit()
        
        # Add strike to IP
        return IPBan.add_strike(ip_address, f"{activity_type}: {details}")


class ClaimAttempt(db.Model):
    """Track all claim attempts for pattern analysis"""
    __tablename__ = 'claim_attempts'
    
    id = db.Column(db.Integer, primary_key=True)
    ip_address = db.Column(db.String(45), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    currency = db.Column(db.String(10), nullable=False)
    success = db.Column(db.Boolean, default=False)
    failure_reason = db.Column(db.String(255), nullable=True)
    recaptcha_score = db.Column(db.Float, nullable=True)
    form_load_time = db.Column(db.DateTime, nullable=True)  # When form was loaded
    submit_time = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    time_to_submit = db.Column(db.Float, nullable=True)  # Seconds between load and submit
    user_agent = db.Column(db.String(500), nullable=True)
    
    @staticmethod
    def get_recent_attempts(ip_address, hours=1):
        """Get claim attempts in the last X hours"""
        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        return ClaimAttempt.query.filter(
            ClaimAttempt.ip_address == ip_address,
            ClaimAttempt.submit_time >= cutoff
        ).count()




class CryptoRate(db.Model):
    """Store current cryptocurrency exchange rates and token conversion rates"""
    __tablename__ = 'crypto_rates'
    
    id = db.Column(db.Integer, primary_key=True)
    currency = db.Column(db.String(10), unique=True, nullable=False, index=True)
    usd_price = db.Column(db.Float, nullable=False)  # Price in USD
    btc_price = db.Column(db.Float, nullable=True)  # Price in BTC (for normalization)
    token_rate = db.Column(db.Float, nullable=False)  # 1 token = X crypto units
    last_updated = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))
    
    @staticmethod
    def get_rate(currency):
        """Get current token rate for a currency, using database rates if available, else config"""
        # Try database first (updated daily with real market rates)
        rate = CryptoRate.query.filter_by(currency=currency).first()
        if rate:
            return rate.token_rate
        
        # Fallback to config default
        from config import Config
        if currency in Config.SUPPORTED_CURRENCIES:
            return Config.SUPPORTED_CURRENCIES[currency].get('token_rate', 1.0)
        return 1.0
    
    @staticmethod
    def update_all_rates():
        """Update all currency rates from CoinGecko API"""
        from config import Config
        import requests
        
        # CoinGecko API mapping (their IDs to our currency codes)
        coin_ids = {
            'BTC': 'bitcoin',
            'ETH': 'ethereum',
            'LTC': 'litecoin',
            'DOGE': 'dogecoin',
            'BCH': 'bitcoin-cash',
            'DASH': 'dash',
            'DGB': 'digibyte',
            'TRX': 'tron',
            'FEY': 'feyorra',
            'ZEC': 'zcash',
            'SOL': 'solana',
            'MATIC': 'matic-network',
            'BNB': 'binancecoin',
            'USDT': 'tether',
            'TON': 'the-open-network',
            'XMR': 'monero'
        }
        
        try:
            # Fetch prices from CoinGecko (free, no API key needed)
            ids = ','.join(coin_ids.values())
            url = f'https://api.coingecko.com/api/v3/simple/price'
            params = {
                'ids': ids,
                'vs_currencies': 'usd,btc'
            }
            
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            data = response.json()
            
            # Get BTC price for normalization
            btc_usd_price = data.get('bitcoin', {}).get('usd', 0)
            if btc_usd_price == 0:
                return False, "Could not fetch BTC price"
            
            updated_count = 0
            for currency, coin_id in coin_ids.items():
                if coin_id not in data:
                    continue
                
                coin_data = data[coin_id]
                usd_price = coin_data.get('usd', 0)
                btc_price = coin_data.get('btc', 0)
                
                if usd_price == 0:
                    continue
                
                # Calculate token rate to maintain EXACT equal USD value per token
                # Strategy: 1 token = fixed USD value across ALL currencies
                # Base: BTC = 0.5 satoshi per token
                # Calculate USD value of 1 BTC token, then match that exact value for all other currencies
                
                base_token_rate = 0.5  # BTC base rate: 1 token = 0.5 satoshi
                
                # Calculate USD value of 1 token (based on BTC)
                # 1 BTC = 100,000,000 satoshis
                # 1 token = 0.5 satoshi = 0.5 / 100,000,000 BTC
                token_value_usd = (base_token_rate / 100_000_000) * btc_usd_price
                
                if currency == 'BTC':
                    token_rate = base_token_rate
                else:
                    # Calculate how many coin units equal the EXACT same USD value
                    if usd_price > 0:
                        # Define units per coin for each currency
                        units_per_coin = {
                            'BTC': 100_000_000,  # satoshis
                            'ETH': 1_000_000_000,  # gwei
                            'LTC': 100_000_000,  # litoshis
                            'DOGE': 100_000_000,  # satoshis
                            'BCH': 100_000_000,  # satoshis
                            'DASH': 100_000_000,  # duffs
                            'DGB': 100_000_000,  # satoshis
                            'TRX': 1_000_000,  # sun (1 TRX = 1M sun)
                            'ZEC': 100_000_000,  # zatoshi
                            'SOL': 1_000_000_000,  # lamports
                            'MATIC': 1_000_000_000_000_000_000,  # wei (18 decimals)
                            'BNB': 1_000_000_000_000_000_000,  # jager (18 decimals)
                            'USDT': 100,  # cents (1 USDT = 100 cents)
                            'TON': 1_000_000_000,  # nanoton
                            'XMR': 1_000_000_000_000,  # piconero (12 decimals)
                            'FEY': 1_000_000_000_000_000_000,  # fey (18 decimals)
                        }
                        
                        units = units_per_coin.get(currency, 100_000_000)  # Default to 100M
                        
                        # Calculate: how many coin units = token_value_usd
                        # Formula: coin_units = (token_value_usd / coin_price_usd) * units_per_coin
                        # This ensures 1 token = same USD value in all currencies
                        coin_units_per_token = (token_value_usd / usd_price) * units
                        
                        # Don't cap - use exact calculated value to maintain equal USD value
                        # Only apply minimum to avoid zero or negative values
                        token_rate = max(0.0001, coin_units_per_token)
                    else:
                        # Fallback if price is 0
                        token_rate = base_token_rate
                
                # Update or create rate record
                rate = CryptoRate.query.filter_by(currency=currency).first()
                if rate:
                    rate.usd_price = usd_price
                    rate.btc_price = btc_price
                    rate.token_rate = token_rate
                    rate.last_updated = datetime.now(timezone.utc)
                else:
                    rate = CryptoRate(
                        currency=currency,
                        usd_price=usd_price,
                        btc_price=btc_price,
                        token_rate=token_rate
                    )
                    db.session.add(rate)
                
                updated_count += 1
            
            db.session.commit()
            return True, f"Updated {updated_count} currency rates"
            
        except requests.exceptions.RequestException as e:
            return False, f"API request failed: {str(e)}"
        except Exception as e:
            db.session.rollback()
            return False, f"Error updating rates: {str(e)}"
    
    def __repr__(self):
        return f'<CryptoRate {self.currency}: {self.token_rate} tokens per unit, updated {self.last_updated}>'
