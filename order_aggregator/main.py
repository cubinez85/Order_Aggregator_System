"""
Order Aggregator Main Entry Point
"""
import os
import sys

# Add project directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# Only load environment in main process
if os.environ.get('GUNICORN_WORKER', 'false') != 'true':
    from dotenv import load_dotenv
    load_dotenv()

# Determine environment
env = os.environ.get('FLASK_ENV', 'production')

# Import and create app
from app import create_app
app = create_app(env)

if __name__ == "__main__":
    # Only run if executed directly (not by Gunicorn)
    print("=" * 60)
    print("Order Aggregator System - Direct Execution")
    print("=" * 60)
    print(f"Environment: {env}")
    print(f"Database: {app.config.get('SQLALCHEMY_DATABASE_URI', 'Not set')}")
    print(f"Debug: {app.config.get('DEBUG', False)}")
    print("=" * 60)

    port = int(os.environ.get('PORT', 5000))
    app.run(
        host='127.0.0.1',
        port=port,
        debug=app.config.get('DEBUG', False)
    )
