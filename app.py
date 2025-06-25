import os
import logging
from flask import Flask, session
from werkzeug.middleware.proxy_fix import ProxyFix

# Configure logging
logging.basicConfig(level=logging.DEBUG)

# Create the app
app = Flask(__name__)
app.secret_key = os.environ.get("SESSION_SECRET", "homend-b2b-catalog-secret-key-2025")
app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)

# Configure file uploads
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size
app.config['UPLOAD_FOLDER'] = 'data'

# Import routes after app creation to avoid circular imports
from routes import *

# Initialize session cart if not exists
@app.before_request
def init_session():
    if 'cart' not in session:
        session['cart'] = {}
