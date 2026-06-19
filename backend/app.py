"""
backend/app.py
──────────────
Entry point aplikasi Flask backend TB Call Center.
Koneksi ke SQL Server via SQLAlchemy + pyodbc.
"""

import os
import json
from datetime import datetime, date
from flask import Flask, session
from flask_login import LoginManager
from authlib.integrations.flask_client import OAuth

from .config import config
from .models import db, Patient, HealthWorker, Admin

# ── OAuth instance (diakses oleh routes/auth.py) ──
oauth = OAuth()
google = None


def create_app(env: str = 'default') -> Flask:
    """
    Application factory.

    Usage:
        from backend.app import create_app
        app = create_app('development')
        app.run()
    """
    app = Flask(
        __name__,
        # Pakai templates & static dari folder parent (brida/)
        template_folder = os.path.join(os.path.dirname(__file__), '..', 'templates'),
        static_folder   = os.path.join(os.path.dirname(__file__), '..', 'static'),
    )

    # ── Load config ──
    app.config.from_object(config[env])
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

    # ── Database ──
    db.init_app(app)

    # ── Flask-Login ──
    login_manager = LoginManager(app)
    login_manager.login_view = 'auth.patient_auth'

    @login_manager.user_loader
    def load_user(user_id):
        user_type = session.get('user_type')
        if user_type == 'admin':
            return Admin.query.get(int(user_id))
        if user_type == 'health_worker':
            return HealthWorker.query.get(int(user_id))
        return Patient.query.get(int(user_id))

    # ── Google OAuth ──
    global google
    oauth.init_app(app)
    google = oauth.register(
        name          = 'google',
        client_id     = app.config['GOOGLE_CLIENT_ID'],
        client_secret = app.config['GOOGLE_CLIENT_SECRET'],
        server_metadata_url = 'https://accounts.google.com/.well-known/openid-configuration',
        client_kwargs = {'scope': 'openid email profile'},
    )

    # ── Jinja2 filters ──
    @app.template_filter('from_json')
    def from_json_filter(value):
        try:
            return json.loads(value)
        except Exception:
            return {}

    # ── Context processors ──
    @app.context_processor
    def inject_globals():
        return {'now': datetime.now(), 'today': date.today()}

    # ── Register blueprints ──
    from .routes.auth    import auth_bp
    from .routes.patient import patient_bp
    from .routes.nakes   import nakes_bp
    from .routes.admin   import admin_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(patient_bp)
    app.register_blueprint(nakes_bp)
    app.register_blueprint(admin_bp)

    # ── Create tables jika belum ada ──
    with app.app_context():
        db.create_all()

    return app


# ── Run langsung ──
if __name__ == '__main__':
    app = create_app('development')
    app.run(debug=True, host='0.0.0.0', port=5001)
