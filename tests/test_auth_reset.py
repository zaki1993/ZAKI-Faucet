import hashlib
import secrets
from datetime import datetime, timezone, timedelta

import routes
from config import Config
from models import db, PasswordResetToken


def test_smoke_home_page(client):
    resp = client.get('/')
    assert resp.status_code == 200


def test_login_success(client, create_user):
    user = create_user()

    resp = client.post('/auth/login', data={
        'username': user.username,
        'password': 'secret123',
        'g-recaptcha-response': ''
    }, follow_redirects=False)

    # Should redirect to dashboard on success
    assert resp.status_code == 302
    assert '/dashboard' in resp.headers.get('Location', '')


def test_forgot_password_and_reset_flow(client, create_user, monkeypatch):
    user = create_user()

    raw_token = 'reset-token-123'
    monkeypatch.setattr(secrets, 'token_urlsafe', lambda _: raw_token)

    # Request reset
    resp = client.post('/auth/forgot-password', data={
        'email': user.email
    }, follow_redirects=False)
    assert resp.status_code == 302

    reset_entry = PasswordResetToken.query.first()
    assert reset_entry is not None
    assert reset_entry.token_hash == hashlib.sha256(raw_token.encode()).hexdigest()
    assert reset_entry.used is False

    # Open reset page
    resp = client.get(f'/auth/reset-password/{raw_token}')
    assert resp.status_code == 200

    # Submit new password
    new_password = 'newpass456'
    resp = client.post(f'/auth/reset-password/{raw_token}', data={
        'password': new_password,
        'confirm_password': new_password
    }, follow_redirects=False)
    assert resp.status_code == 302
    assert '/auth/login' in resp.headers.get('Location', '')

    # Token should be marked used
    prt = PasswordResetToken.query.first()
    assert prt.used is True

    # Login with new password works
    resp = client.post('/auth/login', data={
        'username': user.username,
        'password': new_password,
        'g-recaptcha-response': ''
    }, follow_redirects=False)
    assert resp.status_code == 302
    assert '/dashboard' in resp.headers.get('Location', '')


def test_expired_token_rejected(client, create_user):
    user = create_user(username='bob', email='bob@test.com')
    raw_token = 'expired-token'
    token_hash = secrets.token_hex(32)
    expired_at = datetime.now(timezone.utc) - timedelta(minutes=5)

    prt = PasswordResetToken(
        user_id=user.id,
        token_hash=token_hash,
        expires_at=expired_at
    )
    db.session.add(prt)
    db.session.commit()

    resp = client.get(f'/auth/reset-password/{raw_token}', follow_redirects=False)
    # Should redirect back to forgot password
    assert resp.status_code == 302
    assert '/auth/forgot-password' in resp.headers.get('Location', '')


def test_forgot_password_recaptcha_required(client, create_user, monkeypatch):
    user = create_user(username='carol', email='carol@test.com')
    Config.RECAPTCHA_ENABLED = True
    monkeypatch.setattr(routes, 'verify_recaptcha', lambda token: (False, 0.1, 'recaptcha-failed'))

    resp = client.post('/auth/forgot-password', data={
        'email': user.email,
        'g-recaptcha-response': ''
    })

    # Should not redirect; returns form with error and no token created
    assert resp.status_code == 200
    assert PasswordResetToken.query.count() == 0

