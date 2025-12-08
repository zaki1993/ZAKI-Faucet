from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, session
from flask_login import login_user, logout_user, login_required, current_user
from models import db, User, Claim, UserBalance, FaucetStats, Withdrawal, IPRateLimit, IPBan, SuspiciousActivity, ClaimAttempt, CryptoRate, PasswordResetToken
from config import Config
from datetime import datetime, timezone, timedelta
import random
import requests
import hashlib
import time
import json
import secrets

main = Blueprint('main', __name__)
auth = Blueprint('auth', __name__)

# ===========================================
# HELPER FUNCTIONS
# ===========================================

def get_client_ip():
    """Get client IP address, handling proxies"""
    if request.headers.get('X-Forwarded-For'):
        return request.headers.get('X-Forwarded-For').split(',')[0].strip()
    if request.headers.get('X-Real-IP'):
        return request.headers.get('X-Real-IP').strip()
    return request.remote_addr or '0.0.0.0'

def generate_weighted_random(min_val, max_val):
    """Generate a weighted random number favoring lower values"""
    weights = []
    for i in range(min_val, max_val + 1):
        weight = 100 / (2 ** (i - min_val))
        weights.append(weight)
    
    total = sum(weights)
    weights = [w / total for w in weights]
    
    r = random.random()
    cumulative = 0
    for i, w in enumerate(weights):
        cumulative += w
        if r <= cumulative:
            return min_val + i
    return min_val

def tokens_to_crypto(tokens, currency='BTC'):
    """Convert tokens to crypto amount using currency-specific rate from database or config"""
    if currency not in Config.SUPPORTED_CURRENCIES:
        currency = 'BTC'  # Default fallback
    
    # Try to get rate from database first (updated daily)
    token_rate = CryptoRate.get_rate(currency)
    
    return int(tokens * token_rate)

def send_to_faucetpay(email, amount, currency):
    """Send payment via FaucetPay API"""
    api_key = Config.FAUCETPAY_API_KEY
    url = "https://faucetpay.io/api/v1/send"
    
    payload = {
        'api_key': api_key,
        'amount': amount,
        'to': email,
        'currency': currency.lower()
    }
    
    try:
        response = requests.post(url, data=payload, timeout=30)
        result = response.json()
        
        if result.get('status') == 200:
            return True, result.get('payout_id', 'N/A')
        else:
            return False, result.get('message', 'Unknown error')
    except Exception as e:
        return False, str(e)

def get_faucet_days_running():
    """Calculate days since faucet started"""
    start_date = datetime.strptime(Config.FAUCET_START_DATE, '%Y-%m-%d').replace(tzinfo=timezone.utc)
    now = datetime.now(timezone.utc)
    return max(1, (now - start_date).days)

def get_top_users(currency, limit=10):
    """Get top users by total tokens claimed for a currency"""
    users = db.session.query(
        User.username,
        db.func.sum(Claim.tokens).label('total')
    ).join(Claim).filter(
        Claim.currency == currency
    ).group_by(User.id).order_by(
        db.desc('total')
    ).limit(limit).all()
    
    return users

def get_recent_claims(currency, limit=10):
    """Get recent claims for a currency"""
    claims = Claim.query.filter_by(currency=currency).order_by(
        Claim.created_at.desc()
    ).limit(limit).all()
    return claims

# ===========================================
# ANTI-BOT VERIFICATION FUNCTIONS
# ===========================================

def verify_recaptcha(recaptcha_response):
    """Verify Google reCAPTCHA v3 token and return score"""
    if not Config.RECAPTCHA_ENABLED:
        return True, 1.0, "reCAPTCHA disabled"
    
    if not recaptcha_response:
        return False, 0.0, "No reCAPTCHA response provided"
    
    try:
        verify_url = "https://www.google.com/recaptcha/api/siteverify"
        payload = {
            'secret': Config.RECAPTCHA_SECRET_KEY,
            'response': recaptcha_response,
            'remoteip': get_client_ip()
        }
        
        response = requests.post(verify_url, data=payload, timeout=10)
        result = response.json()
        
        if result.get('success'):
            score = result.get('score', 0.0)
            action = result.get('action', 'unknown')
            
            if score >= Config.RECAPTCHA_SCORE_THRESHOLD:
                return True, score, f"Verified (score: {score:.2f}, action: {action})"
            return False, score, f"Low score: {score:.2f} (threshold: {Config.RECAPTCHA_SCORE_THRESHOLD})"
        else:
            errors = result.get('error-codes', ['unknown-error'])
            error_msg = ', '.join(errors)
            
            # Log detailed error for debugging (especially on server)
            import logging
            logging.warning(f"reCAPTCHA verification failed: {error_msg} | IP: {get_client_ip()} | Response: {result}")
            
            # Provide user-friendly error messages
            if 'invalid-input-secret' in errors or 'missing-input-secret' in errors:
                return False, 0.0, "reCAPTCHA configuration error. Please contact administrator."
            elif 'invalid-input-response' in errors or 'missing-input-response' in errors:
                return False, 0.0, "reCAPTCHA token expired. Please try again."
            elif 'timeout-or-duplicate' in errors:
                return False, 0.0, "reCAPTCHA token expired. Please try again."
            elif 'invalid-keys' in errors:
                return False, 0.0, "reCAPTCHA keys are invalid. Please check configuration."
            elif 'bad-request' in errors:
                return False, 0.0, "reCAPTCHA request error. Please try again."
            else:
                # Return detailed error for debugging
                return False, 0.0, f"Verification failed: {error_msg}"
            
    except requests.exceptions.Timeout:
        return False, 0.0, "Verification timeout. Please try again."
    except requests.exceptions.RequestException as e:
        import logging
        logging.error(f"reCAPTCHA network error: {str(e)} | IP: {get_client_ip()}")
        return False, 0.0, f"Network error during verification: {str(e)}"
    except Exception as e:
        import logging
        logging.error(f"reCAPTCHA unexpected error: {str(e)} | IP: {get_client_ip()}")
        return False, 0.0, f"Verification error: {str(e)}"

def check_honeypot(form_data):
    """Check if honeypot field was filled (bots fill hidden fields)"""
    if not Config.ANTIBOT_HONEYPOT_ENABLED:
        return True, "Honeypot disabled"
    
    # Check for honeypot fields (should be empty)
    honeypot_fields = ['website', 'url', 'email2', 'phone', 'fax']
    for field in honeypot_fields:
        if form_data.get(field):
            return False, f"Honeypot triggered: {field}"
    
    return True, "OK"

def check_form_timing(form_load_time_str):
    """Check if form was submitted too quickly (bots are instant)"""
    if not form_load_time_str:
        return True, 0, "No timing data"
    
    try:
        form_load_time = float(form_load_time_str)
        current_time = time.time()
        time_diff = current_time - form_load_time
        
        if time_diff < Config.ANTIBOT_MIN_FORM_TIME:
            return False, time_diff, f"Form submitted too quickly ({time_diff:.1f}s < {Config.ANTIBOT_MIN_FORM_TIME}s)"
        
        return True, time_diff, "OK"
    except (ValueError, TypeError):
        return True, 0, "Invalid timing data"

def check_browser_headers():
    """Check for valid browser headers (bots often have missing/unusual headers)"""
    if not Config.ANTIBOT_BROWSER_CHECK:
        return True, "Browser check disabled"
    
    user_agent = request.headers.get('User-Agent', '')
    accept_language = request.headers.get('Accept-Language', '')
    accept = request.headers.get('Accept', '')
    
    # Check for empty or suspicious user agent
    if not user_agent or len(user_agent) < 20:
        return False, "Missing or invalid User-Agent"
    
    # Check for common bot patterns
    bot_patterns = ['bot', 'crawler', 'spider', 'scraper', 'curl', 'wget', 'python-requests', 'httpx']
    user_agent_lower = user_agent.lower()
    for pattern in bot_patterns:
        if pattern in user_agent_lower:
            return False, f"Bot pattern detected: {pattern}"
    
    # Check for Accept-Language (bots often don't have this)
    if not accept_language:
        return False, "Missing Accept-Language header"
    
    return True, "OK"

def check_rate_limit():
    """Check if IP is rate limited"""
    if not Config.RATE_LIMIT_ENABLED:
        return True, "Rate limiting disabled"
    
    ip = get_client_ip()
    return IPRateLimit.check_and_increment(ip)

def check_ip_ban():
    """Check if IP is banned"""
    ip = get_client_ip()
    return IPBan.is_banned(ip)

def check_claims_per_hour():
    """Check if IP has exceeded hourly claim limit"""
    ip = get_client_ip()
    recent_attempts = ClaimAttempt.get_recent_attempts(ip, hours=1)
    
    if recent_attempts >= Config.ANTIBOT_MAX_CLAIMS_PER_HOUR:
        return False, f"Exceeded {Config.ANTIBOT_MAX_CLAIMS_PER_HOUR} claims per hour"
    
    return True, "OK"

def perform_antibot_checks(recaptcha_response, form_load_time, form_data):
    """Perform all anti-bot checks and return result"""
    ip = get_client_ip()
    user_agent = request.headers.get('User-Agent', '')
    user_id = current_user.id if current_user.is_authenticated else None
    
    # Check 1: IP Ban
    is_banned, ban_message = check_ip_ban()
    if is_banned:
        return False, ban_message, 0.0
    
    # Check 2: Rate Limiting
    rate_ok, rate_message = check_rate_limit()
    if not rate_ok:
        SuspiciousActivity.log_activity(ip, 'rate_limit', rate_message, user_id, None, user_agent)
        return False, rate_message, 0.0
    
    # Check 3: Claims per hour
    claims_ok, claims_message = check_claims_per_hour()
    if not claims_ok:
        SuspiciousActivity.log_activity(ip, 'hourly_limit', claims_message, user_id, None, user_agent)
        return False, claims_message, 0.0
    
    # Check 4: Browser headers
    browser_ok, browser_message = check_browser_headers()
    if not browser_ok:
        SuspiciousActivity.log_activity(ip, 'invalid_browser', browser_message, user_id, None, user_agent)
        return False, "Invalid request. Please use a normal browser.", 0.0
    
    # Check 5: Honeypot
    honeypot_ok, honeypot_message = check_honeypot(form_data)
    if not honeypot_ok:
        SuspiciousActivity.log_activity(ip, 'honeypot', honeypot_message, user_id, None, user_agent)
        return False, "Verification failed. Please try again.", 0.0
    
    # Check 6: Form timing
    timing_ok, time_diff, timing_message = check_form_timing(form_load_time)
    if not timing_ok:
        SuspiciousActivity.log_activity(ip, 'fast_submit', timing_message, user_id, None, user_agent)
        return False, "Please take your time filling out the form.", 0.0
    
    # Check 7: reCAPTCHA v3
    recaptcha_ok, recaptcha_score, recaptcha_message = verify_recaptcha(recaptcha_response)
    if not recaptcha_ok:
        SuspiciousActivity.log_activity(ip, 'low_recaptcha', recaptcha_message, user_id, recaptcha_score, user_agent)
        return False, "Human verification failed. Please try again.", recaptcha_score
    
    return True, "All checks passed", recaptcha_score

def generate_form_token():
    """Generate a form token with timestamp"""
    timestamp = str(time.time())
    token_data = f"{timestamp}:{Config.SECRET_KEY}"
    token_hash = hashlib.sha256(token_data.encode()).hexdigest()[:16]
    return f"{timestamp}:{token_hash}"

def validate_form_token(token):
    """Validate form token and return load timestamp"""
    if not token:
        return None
    
    try:
        parts = token.split(':')
        if len(parts) != 2:
            return None
        
        timestamp, token_hash = parts
        expected_hash = hashlib.sha256(f"{timestamp}:{Config.SECRET_KEY}".encode()).hexdigest()[:16]
        
        if token_hash == expected_hash:
            return timestamp
    except:
        pass
    
    return None

# ===========================================
# AUTH ROUTES
# ===========================================

@auth.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')
        recaptcha_response = request.form.get('g-recaptcha-response', '')
        
        # Anti-bot checks for registration
        ip = get_client_ip()
        is_banned, ban_message = check_ip_ban()
        if is_banned:
            flash(ban_message, 'error')
            return render_template('register.html', currencies=Config.SUPPORTED_CURRENCIES,
                                 recaptcha_site_key=Config.RECAPTCHA_SITE_KEY)
        
        # Verify reCAPTCHA
        recaptcha_ok, score, message = verify_recaptcha(recaptcha_response)
        if not recaptcha_ok:
            SuspiciousActivity.log_activity(ip, 'registration_recaptcha', message, None, score)
            # Show more specific error message
            flash(f'Verification failed: {message}', 'error')
            return render_template('register.html', currencies=Config.SUPPORTED_CURRENCIES,
                                 recaptcha_site_key=Config.RECAPTCHA_SITE_KEY)
        
        errors = []
        
        # Validation
        if not username or len(username) < 3:
            errors.append('Username must be at least 3 characters')
        if len(username) > 20:
            errors.append('Username must be less than 20 characters')
        if not username.replace('_', '').isalnum():
            errors.append('Username must contain only letters, numbers, and underscores')
        if not email or '@' not in email:
            errors.append('Valid email is required')
        if not password or len(password) < 6:
            errors.append('Password must be at least 6 characters')
        if password != confirm_password:
            errors.append('Passwords do not match')
        
        # Check uniqueness
        if User.query.filter_by(username=username).first():
            errors.append('Username already taken')
        if User.query.filter_by(email=email).first():
            errors.append('FaucetPay email already registered')
        
        # Check IP uniqueness
        client_ip = get_client_ip()
        if User.query.filter_by(ip_address=client_ip).first():
            errors.append('An account already exists from this IP address')
        
        if errors:
            for error in errors:
                flash(error, 'error')
            return render_template('register.html', currencies=Config.SUPPORTED_CURRENCIES,
                                 recaptcha_site_key=Config.RECAPTCHA_SITE_KEY)
        
        # Create user
        user = User(
            username=username,
            email=email,
            ip_address=client_ip
        )
        user.set_password(password)
        
        db.session.add(user)
        db.session.commit()
        
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('auth.login'))
    
    return render_template('register.html', currencies=Config.SUPPORTED_CURRENCIES,
                         recaptcha_site_key=Config.RECAPTCHA_SITE_KEY)

@auth.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        recaptcha_response = request.form.get('g-recaptcha-response', '')
        
        # Anti-bot checks
        ip = get_client_ip()
        is_banned, ban_message = check_ip_ban()
        if is_banned:
            flash(ban_message, 'error')
            return render_template('login.html', currencies=Config.SUPPORTED_CURRENCIES,
                                 recaptcha_site_key=Config.RECAPTCHA_SITE_KEY)
        
        # Verify reCAPTCHA
        recaptcha_ok, score, message = verify_recaptcha(recaptcha_response)
        if not recaptcha_ok:
            SuspiciousActivity.log_activity(ip, 'login_recaptcha', message, None, score)
            # Show more specific error message
            flash(f'Verification failed: {message}', 'error')
            return render_template('login.html', currencies=Config.SUPPORTED_CURRENCIES,
                                 recaptcha_site_key=Config.RECAPTCHA_SITE_KEY)
        
        user = User.query.filter_by(username=username).first()
        
        if user and user.check_password(password):
            if not user.is_active:
                flash('Your account has been deactivated', 'error')
                return render_template('login.html', currencies=Config.SUPPORTED_CURRENCIES,
                                     recaptcha_site_key=Config.RECAPTCHA_SITE_KEY)
            
            login_user(user)
            flash('Welcome back!', 'success')
            next_page = request.args.get('next')
            return redirect(next_page or url_for('main.dashboard'))
        else:
            # Log failed login attempt
            SuspiciousActivity.log_activity(ip, 'failed_login', f'Username: {username}', None, score)
            flash('Invalid username or password', 'error')
    
    return render_template('login.html', currencies=Config.SUPPORTED_CURRENCIES,
                         recaptcha_site_key=Config.RECAPTCHA_SITE_KEY)

@auth.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out', 'info')
    return redirect(url_for('main.home'))

@auth.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    
    if request.method == 'POST':
        recaptcha_response = request.form.get('g-recaptcha-response', '')
        ip = get_client_ip()
        recaptcha_ok, score, message = verify_recaptcha(recaptcha_response)
        if not recaptcha_ok:
            SuspiciousActivity.log_activity(ip, 'forgot_password_recaptcha', message, None, score)
            flash(f'Verification failed: {message}', 'error')
            return render_template('forgot_password.html', recaptcha_site_key=Config.RECAPTCHA_SITE_KEY)
        
        email = request.form.get('email', '').strip().lower()
        if not email or '@' not in email:
            flash('Please enter a valid email', 'error')
            return render_template('forgot_password.html', recaptcha_site_key=Config.RECAPTCHA_SITE_KEY)
        
        user = User.query.filter_by(email=email).first()
        
        # Always respond the same to avoid leaking account existence
        flash('If that email is registered, a reset link has been sent.', 'info')
        
        if not user:
            return redirect(url_for('auth.login'))
        
        # Generate token and store hashed
        raw_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
        expires_at = datetime.now(timezone.utc) + timedelta(minutes=Config.PASSWORD_RESET_TOKEN_EXPIRY_MINUTES)
        
        reset_entry = PasswordResetToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=expires_at
        )
        db.session.add(reset_entry)
        db.session.commit()
        
        reset_link = url_for('auth.reset_password', token=raw_token, _external=True)
        
        # In a real deployment, send email here. For now, log it for testing.
        import logging
        logging.info(f"[Password Reset] User: {user.username} Email: {user.email} Link: {reset_link}")
        
        return redirect(url_for('auth.login'))
    
    return render_template('forgot_password.html', recaptcha_site_key=Config.RECAPTCHA_SITE_KEY)

@auth.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    if current_user.is_authenticated:
        return redirect(url_for('main.dashboard'))
    
    token_hash = hashlib.sha256(token.encode()).hexdigest()
    reset_entry = PasswordResetToken.query.filter_by(token_hash=token_hash, used=False).first()
    
    if not reset_entry or reset_entry.is_expired():
        flash('The password reset link is invalid or has expired.', 'error')
        return redirect(url_for('auth.forgot_password'))
    
    user = reset_entry.user
    
    if request.method == 'POST':
        password = request.form.get('password', '')
        confirm = request.form.get('confirm_password', '')
        
        errors = []
        if not password or len(password) < 6:
            errors.append('Password must be at least 6 characters')
        if password != confirm:
            errors.append('Passwords do not match')
        
        if errors:
            for err in errors:
                flash(err, 'error')
            return render_template('reset_password.html', token=token)
        
        user.set_password(password)
        reset_entry.used = True
        db.session.commit()
        
        flash('Your password has been reset. Please login with your new password.', 'success')
        return redirect(url_for('auth.login'))
    
    return render_template('reset_password.html', token=token)

@auth.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        new_email = request.form.get('email', '').strip().lower()
        
        if not new_email or '@' not in new_email:
            flash('Valid email is required', 'error')
        elif new_email != current_user.email and User.query.filter_by(email=new_email).first():
            flash('This FaucetPay email is already in use', 'error')
        else:
            current_user.email = new_email
            db.session.commit()
            flash('FaucetPay email updated successfully!', 'success')
        
        return redirect(url_for('auth.profile'))
    
    global_balance = current_user.get_token_balance()
    token_rates = {}
    for curr in Config.SUPPORTED_CURRENCIES:
        token_rates[curr] = CryptoRate.get_rate(curr)
    
    return render_template('profile.html', 
                         global_balance=global_balance,
                         currencies=Config.SUPPORTED_CURRENCIES,
                         min_withdraw=Config.MIN_WITHDRAW_TOKENS,
                         token_rates=token_rates)

# ===========================================
# MAIN ROUTES
# ===========================================

@main.route('/')
def home():
    currency = request.args.get('currency', 'BTC')
    if currency not in Config.SUPPORTED_CURRENCIES:
        currency = 'BTC'
    
    top_users = get_top_users(currency)
    stats = FaucetStats.get_or_create(currency)
    days_running = get_faucet_days_running()
    
    # Get currency-specific token rate from database or config
    token_rate = CryptoRate.get_rate(currency)
    
    return render_template('home.html',
                         currency=currency,
                         currencies=Config.SUPPORTED_CURRENCIES,
                         top_users=top_users,
                         total_tokens=stats.total_tokens_claimed,
                         total_crypto=stats.total_crypto_sent,
                         total_claims=stats.total_claims,
                         days_running=days_running,
                         token_rate=token_rate,
                         recaptcha_site_key=Config.RECAPTCHA_SITE_KEY)

@main.route('/dashboard')
@login_required
def dashboard():
    currency = request.args.get('currency', 'BTC')
    if currency not in Config.SUPPORTED_CURRENCIES:
        currency = 'BTC'
    
    # Global token balance
    token_balance = current_user.get_token_balance()
    crypto_balance = tokens_to_crypto(token_balance, currency)
    can_claim, cooldown_remaining = current_user.can_claim(currency)
    recent_claims = get_recent_claims(currency)
    
    form_token = generate_form_token()
    
    # Get currency-specific token rate from database or config
    token_rate = CryptoRate.get_rate(currency)
    
    # Get all currency rates for withdrawal selection
    currency_rates = {}
    currency_crypto_amounts = {}
    for curr in Config.SUPPORTED_CURRENCIES:
        currency_rates[curr] = CryptoRate.get_rate(curr)
        currency_crypto_amounts[curr] = tokens_to_crypto(token_balance, curr)
    
    # Get level info
    xp_progress, xp_in_level, xp_needed = current_user.get_xp_progress()
    bonuses = current_user.get_level_bonuses()
    effective_cooldown = current_user.get_effective_cooldown(Config.CLAIM_COOLDOWN_MINUTES)
    
    # Calculate effective minimum withdrawal with level bonus
    withdrawal_reduction = bonuses['withdrawal_reduction']
    effective_min_withdraw = int(Config.MIN_WITHDRAW_TOKENS * (1 - withdrawal_reduction / 100))
    effective_min_withdraw = max(100, effective_min_withdraw)  # Minimum 100 tokens
    
    return render_template('dashboard.html',
                         currency=currency,
                         currencies=Config.SUPPORTED_CURRENCIES,
                         token_balance=token_balance,
                         crypto_balance=crypto_balance,
                         currency_rates=currency_rates,
                         currency_crypto_amounts=currency_crypto_amounts,
                         can_claim=can_claim,
                         cooldown_remaining=cooldown_remaining,
                         cooldown_total=effective_cooldown * 60,
                         recent_claims=recent_claims,
                         min_withdraw=effective_min_withdraw,
                         base_min_withdraw=Config.MIN_WITHDRAW_TOKENS,
                         token_rate=token_rate,
                         form_token=form_token,
                         instant_percentage=Config.INSTANT_PAY_PERCENTAGE + bonuses['instant_pay_bonus'],
                         recaptcha_site_key=Config.RECAPTCHA_SITE_KEY,
                         user_level=current_user.level,
                         user_xp=current_user.experience_points,
                         xp_progress=xp_progress,
                         xp_in_level=xp_in_level,
                         xp_needed=xp_needed,
                         level_bonuses=bonuses)

@main.route('/claim/<currency>', methods=['POST'])
@login_required
def claim(currency):
    if currency not in Config.SUPPORTED_CURRENCIES:
        flash('Invalid currency', 'error')
        return redirect(url_for('main.dashboard'))
    
    ip = get_client_ip()
    user_agent = request.headers.get('User-Agent', '')
    
    # Get form data
    recaptcha_response = request.form.get('g-recaptcha-response', '')
    form_token = request.form.get('form_token', '')
    claim_type = request.form.get('claim_type', 'collect')
    
    # Validate form token and get load time
    form_load_time = validate_form_token(form_token)
    
    # Perform all anti-bot checks
    checks_passed, check_message, recaptcha_score = perform_antibot_checks(
        recaptcha_response, form_load_time, request.form
    )
    
    # Calculate time to submit
    time_to_submit = None
    if form_load_time:
        try:
            time_to_submit = time.time() - float(form_load_time)
        except:
            pass
    
    # Log the attempt
    attempt = ClaimAttempt(
        ip_address=ip,
        user_id=current_user.id,
        currency=currency,
        success=checks_passed,
        failure_reason=check_message if not checks_passed else None,
        recaptcha_score=recaptcha_score,
        form_load_time=datetime.fromtimestamp(float(form_load_time), tz=timezone.utc) if form_load_time else None,
        time_to_submit=time_to_submit,
        user_agent=user_agent
    )
    db.session.add(attempt)
    db.session.commit()
    
    if not checks_passed:
        flash(check_message, 'error')
        return redirect(url_for('main.dashboard', currency=currency))
    
    # Check cooldown
    can_claim, cooldown_remaining = current_user.can_claim(currency)
    if not can_claim:
        flash(f'Please wait {cooldown_remaining} seconds before claiming again', 'error')
        return redirect(url_for('main.dashboard', currency=currency))
    
    currency_config = Config.SUPPORTED_CURRENCIES[currency]
    
    # Get level bonuses
    bonuses = current_user.get_level_bonuses()
    token_multiplier = bonuses['token_multiplier']
    instant_pay_bonus = bonuses['instant_pay_bonus']
    
    if claim_type == 'instant':
        tokens = random.randint(Config.MIN_INSTANT_TOKENS, Config.MAX_INSTANT_TOKENS)
        # Apply token multiplier from level
        tokens = int(tokens * token_multiplier)
        crypto_amount = tokens_to_crypto(tokens, currency)
        # Apply instant pay bonus
        instant_percentage = Config.INSTANT_PAY_PERCENTAGE + instant_pay_bonus
        payout_amount = int(crypto_amount * instant_percentage / 100)
        if payout_amount < 1:
            payout_amount = 1
        
        success, result = send_to_faucetpay(current_user.email, payout_amount, currency)
        
        if success:
            claim_record = Claim(
                user_id=current_user.id,
                currency=currency,
                tokens=tokens,
                crypto_amount=payout_amount,
                claim_type='instant',
                faucetpay_email=current_user.email,
                ip_address=ip,
                status='sent'
            )
            db.session.add(claim_record)
            FaucetStats.add_claim(currency, tokens, payout_amount)
            current_user.update_last_claim(currency)
            
            # Award XP for claim
            level_up, new_level, old_level = current_user.add_experience(Config.XP_PER_CLAIM)
            
            # Update attempt as successful
            attempt.success = True
            db.session.commit()
            
            if level_up:
                flash(f'🎉 LEVEL UP! You reached Level {new_level}! Instant claim successful! {tokens} tokens ({payout_amount} {currency_config["unit"]}) sent to FaucetPay!', 'success')
            else:
                flash(f'Instant claim successful! {tokens} tokens ({payout_amount} {currency_config["unit"]}) sent to FaucetPay! +{Config.XP_PER_CLAIM} XP', 'success')
        else:
            flash(f'FaucetPay error: {result}', 'error')
    else:
        tokens = generate_weighted_random(Config.MIN_COLLECT_TOKENS, Config.MAX_COLLECT_TOKENS)
        # Apply token multiplier from level
        tokens = int(tokens * token_multiplier)
        new_balance = current_user.add_tokens(tokens)
        
        claim_record = Claim(
            user_id=current_user.id,
            currency=currency,
            tokens=tokens,
            crypto_amount=0,
            claim_type='collect',
            faucetpay_email=current_user.email,
            ip_address=ip,
            status='collected'
        )
        db.session.add(claim_record)
        FaucetStats.add_claim(currency, tokens, 0)
        current_user.update_last_claim(currency)
        
        # Award XP for claim
        level_up, new_level, old_level = current_user.add_experience(Config.XP_PER_CLAIM)
        
        # Update attempt as successful
        attempt.success = True
        db.session.commit()
        
        crypto_equivalent = tokens_to_crypto(tokens, currency)
        if level_up:
            flash(f'🎉 LEVEL UP! You reached Level {new_level}! Collected {tokens} tokens ({crypto_equivalent} {currency_config["unit"]})! Global Balance: {new_balance} tokens', 'success')
        else:
            flash(f'Collected {tokens} tokens ({crypto_equivalent} {currency_config["unit"]})! Global Balance: {new_balance} tokens +{Config.XP_PER_CLAIM} XP', 'success')
    
    return redirect(url_for('main.dashboard', currency=currency))

@main.route('/withdraw', methods=['POST'])
@login_required
def withdraw():
    currency = request.form.get('currency', 'BTC')
    if currency not in Config.SUPPORTED_CURRENCIES:
        flash('Invalid currency', 'error')
        return redirect(url_for('main.dashboard'))
    
    token_balance = current_user.get_token_balance()
    currency_config = Config.SUPPORTED_CURRENCIES[currency]
    
    # Get level bonuses for withdrawal threshold reduction
    bonuses = current_user.get_level_bonuses()
    withdrawal_reduction = bonuses['withdrawal_reduction']
    effective_min_withdraw = int(Config.MIN_WITHDRAW_TOKENS * (1 - withdrawal_reduction / 100))
    effective_min_withdraw = max(100, effective_min_withdraw)  # Minimum 100 tokens
    
    if token_balance < effective_min_withdraw:
        flash(f'Minimum withdrawal is {effective_min_withdraw} tokens (reduced from {Config.MIN_WITHDRAW_TOKENS} due to Level {current_user.level} bonus)', 'error')
        return redirect(url_for('main.dashboard'))
    
    crypto_amount = tokens_to_crypto(token_balance, currency)
    success, result = send_to_faucetpay(current_user.email, crypto_amount, currency)
    
    if success:
        withdrawal = Withdrawal(
            user_id=current_user.id,
            currency=currency,
            tokens=token_balance,
            crypto_amount=crypto_amount,
            faucetpay_email=current_user.email,
            status='completed',
            transaction_id=result,
            completed_at=datetime.now(timezone.utc)
        )
        db.session.add(withdrawal)
        current_user.subtract_tokens(token_balance)
        
        # Award XP for withdrawal
        level_up, new_level, old_level = current_user.add_experience(Config.XP_PER_WITHDRAWAL)
        
        if level_up:
            flash(f'🎉 LEVEL UP! You reached Level {new_level}! Withdrawal successful! {token_balance} tokens ({crypto_amount} {currency_config["unit"]}) sent to FaucetPay! +{Config.XP_PER_WITHDRAWAL} XP', 'success')
        else:
            flash(f'Withdrawal successful! {token_balance} tokens ({crypto_amount} {currency_config["unit"]}) sent to FaucetPay! +{Config.XP_PER_WITHDRAWAL} XP', 'success')
    else:
        withdrawal = Withdrawal(
            user_id=current_user.id,
            currency=currency,
            tokens=token_balance,
            crypto_amount=crypto_amount,
            faucetpay_email=current_user.email,
            status='failed'
        )
        db.session.add(withdrawal)
        db.session.commit()
        
        flash(f'Withdrawal failed: {result}', 'error')
    
    return redirect(url_for('main.dashboard'))

@main.route('/faucet/<currency>')
def faucet(currency):
    if currency not in Config.SUPPORTED_CURRENCIES:
        currency = 'BTC'
    
    recent_claims = get_recent_claims(currency)
    stats = FaucetStats.get_or_create(currency)
    top_users = get_top_users(currency)
    days_running = get_faucet_days_running()
    
    can_claim = True
    cooldown_remaining = 0
    token_balance = 0
    form_token = None
    
    if current_user.is_authenticated:
        can_claim, cooldown_remaining = current_user.can_claim(currency)
        token_balance = current_user.get_token_balance()
        form_token = generate_form_token()
    
    # Get currency-specific token rate from database or config
    token_rate = CryptoRate.get_rate(currency)
    
    return render_template('faucet.html',
                         currency=currency,
                         currencies=Config.SUPPORTED_CURRENCIES,
                         recent_claims=recent_claims,
                         can_claim=can_claim,
                         cooldown_remaining=cooldown_remaining,
                         cooldown_total=Config.CLAIM_COOLDOWN_MINUTES * 60,
                         token_balance=token_balance,
                         total_tokens=stats.total_tokens_claimed,
                         total_crypto=stats.total_crypto_sent,
                         total_claims=stats.total_claims,
                         top_users=top_users,
                         days_running=days_running,
                         min_withdraw=Config.MIN_WITHDRAW_TOKENS,
                         token_rate=token_rate,
                         form_token=form_token,
                         instant_percentage=Config.INSTANT_PAY_PERCENTAGE,
                         recaptcha_site_key=Config.RECAPTCHA_SITE_KEY)

# ===========================================
# API ROUTES
# ===========================================

@main.route('/api/check-cooldown/<currency>')
@login_required
def check_cooldown(currency):
    if currency not in Config.SUPPORTED_CURRENCIES:
        return jsonify({'error': 'Invalid currency'}), 400
    
    can_claim, cooldown_remaining = current_user.can_claim(currency)
    return jsonify({
        'can_claim': can_claim,
        'cooldown_remaining': cooldown_remaining,
        'cooldown_total': Config.CLAIM_COOLDOWN_MINUTES * 60
    })

@main.route('/api/recent-claims/<currency>')
def api_recent_claims(currency):
    if currency not in Config.SUPPORTED_CURRENCIES:
        return jsonify({'error': 'Invalid currency'}), 400
    
    claims = get_recent_claims(currency)
    return jsonify({
        'claims': [{
            'username': claim.user.username if claim.user else 'Anonymous',
            'tokens': claim.tokens,
            'crypto_amount': claim.crypto_amount,
            'type': claim.claim_type,
            'time': claim.created_at.strftime('%Y-%m-%d %H:%M:%S UTC')
        } for claim in claims]
    })

@main.route('/api/get-balance/<currency>')
@login_required
def get_balance(currency):
    if currency not in Config.SUPPORTED_CURRENCIES:
        return jsonify({'error': 'Invalid currency'}), 400
    
    token_balance = current_user.get_token_balance()
    crypto_balance = tokens_to_crypto(token_balance, currency)
    
    return jsonify({
        'tokens': token_balance,
        'crypto': crypto_balance,
        'can_withdraw': token_balance >= Config.MIN_WITHDRAW_TOKENS
    })

@main.route('/api/new-form-token')
@login_required
def new_form_token():
    """Generate a new form token for AJAX form refreshes"""
    return jsonify({'token': generate_form_token()})

@main.route('/admin/update-rates', methods=['POST'])
@login_required
def admin_update_rates():
    """Admin route to manually trigger rate updates"""
    if not getattr(current_user, 'is_admin', False):
        flash('Access denied', 'error')
        return redirect(url_for('main.home'))
    
    success, message = CryptoRate.update_all_rates()
    
    if success:
        flash(f'Rates updated successfully: {message}', 'success')
    else:
        flash(f'Rate update failed: {message}', 'error')
    
    return redirect(url_for('main.dashboard'))
