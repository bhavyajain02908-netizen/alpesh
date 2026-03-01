import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Load .env file if python-dotenv is available
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(BASE_DIR, '.env'))
except ImportError:
    pass

SECRET_KEY = os.environ.get('SECRET_KEY', 'office-erp-dev-key-change-in-production')
DATABASE = os.path.join(BASE_DIR, 'app', 'office_brain.db')
