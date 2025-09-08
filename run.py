"""
Main application runner
"""
import os
import sys

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

# Add current directory to path for app imports
sys.path.insert(0, os.path.dirname(__file__))

from app import create_app

# Create app instance for Gunicorn
app = create_app(os.getenv('FLASK_CONFIG') or 'development')

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=True)
