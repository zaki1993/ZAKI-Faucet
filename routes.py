from flask import Blueprint, render_template, redirect, url_for, flash, request, jsonify, session
from flask_login import login_user, logout_user, login_required, current_user
from models import db, User, Claim, UserBalance, FaucetStats, Withdrawal, IPRateLimit, IPBan, SuspiciousActivity, ClaimAttempt
from config import Config
from datetime import datetime, timezone, timedelta
import random
import requests
import hashlib
import time
import json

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

def tokens_to_crypto(tokens):
    """Convert tokens to crypto amount"""
    return int(tokens * Config.TOKEN_TO_CRYPTO_RATE)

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
                return True, score, f"Verified (score: {score}, action: {action})"
            else:
                return False, score, f"Low score: {score} (threshold: {Config.RECAPTCHA_SCORE_THRESHOLD})"
        else:
            errors = result.get('error-codes', ['unknown-error'])
            return False, 0.0, f"Verification failed: {', '.join(errors)}"
            
    except Exception as e:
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
            flash('Human verification failed. Please try again.', 'error')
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
            flash('Human verification failed. Please try again.', 'error')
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
    
    balances = {}
    for currency in Config.SUPPORTED_CURRENCIES:
        balances[currency] = current_user.get_token_balance(currency)
    
    return render_template('profile.html', 
                         balances=balances,
                         currencies=Config.SUPPORTED_CURRENCIES,
                         min_withdraw=Config.MIN_WITHDRAW_TOKENS,
                         token_rate=Config.TOKEN_TO_CRYPTO_RATE)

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
    
    return render_template('home.html',
                         currency=currency,
                         currencies=Config.SUPPORTED_CURRENCIES,
                         top_users=top_users,
                         total_tokens=stats.total_tokens_claimed,
                         total_crypto=stats.total_crypto_sent,
                         total_claims=stats.total_claims,
                         days_running=days_running,
                         token_rate=Config.TOKEN_TO_CRYPTO_RATE,
                         recaptcha_site_key=Config.RECAPTCHA_SITE_KEY)

@main.route('/dashboard')
@login_required
def dashboard():
    currency = request.args.get('currency', 'BTC')
    if currency not in Config.SUPPORTED_CURRENCIES:
        currency = 'BTC'
    
    token_balance = current_user.get_token_balance(currency)
    crypto_balance = tokens_to_crypto(token_balance)
    can_claim, cooldown_remaining = current_user.can_claim(currency)
    recent_claims = get_recent_claims(currency)
    
    all_balances = {}
    for curr in Config.SUPPORTED_CURRENCIES:
        all_balances[curr] = current_user.get_token_balance(curr)
    
    form_token = generate_form_token()
    
    return render_template('dashboard.html',
                         currency=currency,
                         currencies=Config.SUPPORTED_CURRENCIES,
                         token_balance=token_balance,
                         crypto_balance=crypto_balance,
                         can_claim=can_claim,
                         cooldown_remaining=cooldown_remaining,
                         cooldown_total=Config.CLAIM_COOLDOWN_MINUTES * 60,
                         recent_claims=recent_claims,
                         all_balances=all_balances,
                         min_withdraw=Config.MIN_WITHDRAW_TOKENS,
                         token_rate=Config.TOKEN_TO_CRYPTO_RATE,
                         form_token=form_token,
                         instant_percentage=Config.INSTANT_PAY_PERCENTAGE,
                         recaptcha_site_key=Config.RECAPTCHA_SITE_KEY)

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
    
    if claim_type == 'instant':
        tokens = random.randint(Config.MIN_INSTANT_TOKENS, Config.MAX_INSTANT_TOKENS)
        crypto_amount = tokens_to_crypto(tokens)
        payout_amount = int(crypto_amount * Config.INSTANT_PAY_PERCENTAGE / 100)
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
            
            # Update attempt as successful
            attempt.success = True
            db.session.commit()
            
            flash(f'Instant claim successful! {tokens} tokens ({payout_amount} {currency_config["unit"]}) sent to FaucetPay!', 'success')
        else:
            flash(f'FaucetPay error: {result}', 'error')
    else:
        tokens = generate_weighted_random(Config.MIN_COLLECT_TOKENS, Config.MAX_COLLECT_TOKENS)
        new_balance = current_user.add_tokens(currency, tokens)
        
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
        
        # Update attempt as successful
        attempt.success = True
        db.session.commit()
        
        crypto_equivalent = tokens_to_crypto(tokens)
        flash(f'Collected {tokens} tokens ({crypto_equivalent} {currency_config["unit"]})! Balance: {new_balance} tokens', 'success')
    
    return redirect(url_for('main.dashboard', currency=currency))

@main.route('/withdraw/<currency>', methods=['POST'])
@login_required
def withdraw(currency):
    if currency not in Config.SUPPORTED_CURRENCIES:
        flash('Invalid currency', 'error')
        return redirect(url_for('main.dashboard'))
    
    token_balance = current_user.get_token_balance(currency)
    currency_config = Config.SUPPORTED_CURRENCIES[currency]
    
    if token_balance < Config.MIN_WITHDRAW_TOKENS:
        flash(f'Minimum withdrawal is {Config.MIN_WITHDRAW_TOKENS} tokens', 'error')
        return redirect(url_for('main.dashboard', currency=currency))
    
    crypto_amount = tokens_to_crypto(token_balance)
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
        current_user.subtract_tokens(currency, token_balance)
        
        flash(f'Withdrawal successful! {token_balance} tokens ({crypto_amount} {currency_config["unit"]}) sent to FaucetPay!', 'success')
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
    
    return redirect(url_for('main.dashboard', currency=currency))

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
        token_balance = current_user.get_token_balance(currency)
        form_token = generate_form_token()
    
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
                         token_rate=Config.TOKEN_TO_CRYPTO_RATE,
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
    
    token_balance = current_user.get_token_balance(currency)
    crypto_balance = tokens_to_crypto(token_balance)
    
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
