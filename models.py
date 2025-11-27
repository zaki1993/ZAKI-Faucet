from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timezone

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
    
    # Relationships
    balances = db.relationship('UserBalance', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    claims = db.relationship('Claim', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    last_claims = db.relationship('LastClaim', backref='user', lazy='dynamic', cascade='all, delete-orphan')
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def get_token_balance(self, currency):
        """Get user TOKEN balance for a specific currency"""
        balance = UserBalance.query.filter_by(user_id=self.id, currency=currency).first()
        return balance.tokens if balance else 0
    
    def add_tokens(self, currency, tokens):
        """Add TOKENS to user balance for a specific currency"""
        balance = UserBalance.query.filter_by(user_id=self.id, currency=currency).first()
        if balance:
            balance.tokens += tokens
        else:
            balance = UserBalance(user_id=self.id, currency=currency, tokens=tokens)
            db.session.add(balance)
        db.session.commit()
        return balance.tokens
    
    def subtract_tokens(self, currency, tokens):
        """Subtract TOKENS from user balance for a specific currency"""
        balance = UserBalance.query.filter_by(user_id=self.id, currency=currency).first()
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
        """Check if user can claim (cooldown check)"""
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
        cooldown_seconds = Config.CLAIM_COOLDOWN_MINUTES * 60
        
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
    
    def __repr__(self):
        return f'<User {self.username}>'


class UserBalance(db.Model):
    __tablename__ = 'user_balances'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    currency = db.Column(db.String(10), nullable=False)
    tokens = db.Column(db.BigInteger, default=0)  # Internal tokens (1 token = 0.5 satoshi)
    
    __table_args__ = (
        db.UniqueConstraint('user_id', 'currency', name='unique_user_currency'),
    )
    
    def get_crypto_amount(self):
        """Convert tokens to actual crypto amount"""
        from config import Config
        return int(self.tokens * Config.TOKEN_TO_CRYPTO_RATE)
    
    def __repr__(self):
        return f'<UserBalance {self.user_id}:{self.currency}={self.tokens} tokens>'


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


# Import timedelta for models
from datetime import timedelta
