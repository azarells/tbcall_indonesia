"""
run.py — jalankan backend SQL Server
Usage: python run.py
"""
from backend.app import create_app

app = create_app('development')

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5001)
