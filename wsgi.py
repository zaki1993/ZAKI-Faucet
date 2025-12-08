# WSGI entry point for PythonAnywhere deployment
import sys
import os

# Project path on PythonAnywhere
project_home = '/home/streetzaki/freecrypto'

if project_home not in sys.path:
    sys.path.insert(0, project_home)

# Change to project directory so .env file can be found
os.chdir(project_home)

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv(os.path.join(project_home, '.env'))

# Import the Flask application
from app import app as application
