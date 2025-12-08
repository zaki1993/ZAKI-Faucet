# Fixing reCAPTCHA on Server

If reCAPTCHA works locally but not on the server, follow these steps:

## Common Issues

### 1. Domain Not Registered in reCAPTCHA

**Problem**: Your server domain is not added to reCAPTCHA allowed domains.

**Solution**:
1. Go to https://www.google.com/recaptcha/admin
2. Select your reCAPTCHA site
3. Click **Settings** (gear icon)
4. Under **Domains**, add:
   - `streetzaki.pythonanywhere.com` (your PythonAnywhere domain)
   - Your custom domain if you have one (e.g., `yourdomain.com`)
5. Click **Submit**

### 2. Wrong reCAPTCHA Keys

**Problem**: Site key and secret key don't match or are from different sites.

**Solution**:
1. Verify in `.env` file on server:
   ```
   RECAPTCHA_SITE_KEY=your-actual-site-key
   RECAPTCHA_SECRET_KEY=your-actual-secret-key
   ```
2. Make sure both keys are from the **same** reCAPTCHA site
3. Restart your web app on PythonAnywhere

### 3. Environment Variables Not Loaded

**Problem**: `.env` file not being read on server.

**Solution**:
1. Check `.env` file exists at `/home/streetzaki/freecrypto/.env`
2. Verify `wsgi.py` loads the `.env` file (it should)
3. Check PythonAnywhere error logs for configuration issues

### 4. reCAPTCHA v3 Score Too Low

**Problem**: Server environment gets lower scores than local.

**Solution**:
1. Lower the threshold in `.env`:
   ```
   RECAPTCHA_SCORE_THRESHOLD=0.3
   ```
2. Or disable temporarily for testing:
   ```
   RECAPTCHA_ENABLED=False
   ```

## Debugging Steps

### Check Server Logs

1. Go to PythonAnywhere **Web** tab
2. Click **Error log** link
3. Look for reCAPTCHA errors

### Test reCAPTCHA Keys

Run this in PythonAnywhere console:

```python
from app import create_app
from config import Config

app = create_app()
with app.app_context():
    print(f"reCAPTCHA Enabled: {Config.RECAPTCHA_ENABLED}")
    print(f"Site Key: {Config.RECAPTCHA_SITE_KEY[:20]}...")
    print(f"Secret Key: {Config.RECAPTCHA_SECRET_KEY[:20]}...")
    print(f"Score Threshold: {Config.RECAPTCHA_SCORE_THRESHOLD}")
```

### Test API Connection

```python
import requests

verify_url = "https://www.google.com/recaptcha/api/siteverify"
payload = {
    'secret': 'YOUR_SECRET_KEY',
    'response': 'test',
}

response = requests.post(verify_url, data=payload)
print(response.json())
```

If you see `invalid-input-secret`, your secret key is wrong.

## Quick Fix Checklist

- [ ] Domain added to reCAPTCHA admin panel
- [ ] Site key and secret key match (from same site)
- [ ] `.env` file exists on server with correct keys
- [ ] Web app reloaded after `.env` changes
- [ ] Score threshold set appropriately (try 0.3)
- [ ] Check error logs for specific error messages

## Temporary Workaround

If you need to test without reCAPTCHA:

1. Edit `.env` on server:
   ```
   RECAPTCHA_ENABLED=False
   ```
2. Reload web app
3. Test your application
4. Re-enable when ready

## Still Not Working?

Check the PythonAnywhere error logs and look for:
- `invalid-input-secret` - Wrong secret key
- `missing-input-secret` - Secret key not set
- `invalid-input-response` - Token expired or invalid
- `timeout-or-duplicate` - Token already used
- `bad-request` - Malformed request

Share the error code and we can fix it!

