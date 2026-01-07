"""
WSGI entry point for Order Aggregator
"""
import os
import sys

# Add project directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Set environment
os.environ.setdefault('FLASK_ENV', 'production')

# Import and create app
from app import create_app
application = create_app()

if __name__ == "__main__":
    application.run()
