"""
Quick script to test reCAPTCHA configuration
Run this on PythonAnywhere to verify your reCAPTCHA keys are working
"""
import os
import sys
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

print("=" * 60)
print("reCAPTCHA Configuration Test")
print("=" * 60)

# Check if reCAPTCHA is enabled
recaptcha_enabled = os.environ.get('RECAPTCHA_ENABLED', 'False').lower() == 'true'
print(f"\n✓ reCAPTCHA Enabled: {recaptcha_enabled}")

if not recaptcha_enabled:
    print("\n⚠️  reCAPTCHA is disabled. Set RECAPTCHA_ENABLED=True in .env")
    sys.exit(0)

# Check site key
site_key = os.environ.get('RECAPTCHA_SITE_KEY', '')
if site_key:
    print(f"✓ Site Key: {site_key[:20]}...{site_key[-10:]}")
    if site_key == '6LeIxAcTAAAAAJcZVRqyHh71UMIEGNQ_MXjiZKhI':
        print("  ⚠️  WARNING: Using Google's test site key!")
        print("     This will always pass verification but won't work in production.")
else:
    print("✗ Site Key: NOT SET")

# Check secret key
secret_key = os.environ.get('RECAPTCHA_SECRET_KEY', '')
if secret_key:
    print(f"✓ Secret Key: {secret_key[:20]}...{secret_key[-10:]}")
    if secret_key == '6LeIxAcTAAAAAGG-vFI1TnRWxMZNFuojJ4WifJWe':
        print("  ⚠️  WARNING: Using Google's test secret key!")
        print("     This will always pass verification but won't work in production.")
else:
    print("✗ Secret Key: NOT SET")

# Check score threshold
threshold = float(os.environ.get('RECAPTCHA_SCORE_THRESHOLD', '0.5'))
print(f"✓ Score Threshold: {threshold}")

print("\n" + "=" * 60)
print("Common Issues:")
print("=" * 60)
print("1. Make sure Site Key and Secret Key match (from same reCAPTCHA site)")
print("2. Add your domain to reCAPTCHA settings:")
print("   - For PythonAnywhere: streetzaki.pythonanywhere.com")
print("   - Or your custom domain if you have one")
print("3. Lower threshold if getting low scores (try 0.3 for testing)")
print("4. Check browser console for reCAPTCHA errors")
print("\n" + "=" * 60)

