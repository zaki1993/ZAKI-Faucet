# WSGI entry point for PythonAnywhere deployment
import sys
import os

# Add your project directory to the sys.path
project_home = '/home/YOUR_USERNAME/ZAKI-Faucet'
if project_home not in sys.path:
    sys.path.insert(0, project_home)

# Set environment variables
os.environ['FLASK_ENV'] = 'production'
os.environ['SECRET_KEY'] = 'your-super-secret-production-key-change-this'
os.environ['FAUCETPAY_API_KEY'] = 'your-faucetpay-api-key'

from app import app as application

