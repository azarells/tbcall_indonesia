import os

class Config:
    # ── Secret Key ──
    SECRET_KEY = os.environ.get('SECRET_KEY', 'tbcallcenter-secret-2024')

    # ── SQL Server Connection ──
    # Format: mssql+pyodbc://<user>:<password>@<server>/<database>?driver=ODBC+Driver+17+for+SQL+Server
    # Ganti nilai di bawah sesuai konfigurasi SQL Server kamu,
    # atau set environment variable SQL_SERVER_URI
    SQL_SERVER   = os.environ.get('SQL_SERVER',   'localhost')
    SQL_DATABASE = os.environ.get('SQL_DATABASE', 'tbcallcenter')
    SQL_USER     = os.environ.get('SQL_USER',     'sa')
    SQL_PASSWORD = os.environ.get('SQL_PASSWORD', 'YourPassword123!')
    SQL_DRIVER   = os.environ.get('SQL_DRIVER',   'ODBC Driver 17 for SQL Server')

    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'SQL_SERVER_URI',
        f"mssql+pyodbc://{SQL_USER}:{SQL_PASSWORD}@{SQL_SERVER}/{SQL_DATABASE}"
        f"?driver={SQL_DRIVER.replace(' ', '+')}"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # ── Upload ──
    UPLOAD_FOLDER     = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'static', 'uploads')
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB
    ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg'}

    # ── Admin Code ──
    ADMIN_CODE = os.environ.get('ADMIN_CODE', 'BRIDA-ADMIN-2024')

    # ── Google OAuth ──
    GOOGLE_CLIENT_ID = "MOCK_CLIENT_ID_UNTUK_GITHUB"
    GOOGLE_CLIENT_SECRET = "MOCK_CLIENT_SECRET_UNTUK_GITHUB"



class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False


# Pilih config yang dipakai
config = {
    'development': DevelopmentConfig,
    'production':  ProductionConfig,
    'default':     DevelopmentConfig,
}
