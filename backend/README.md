# TB Call Center — Backend (SQL Server)

Backend Flask terpisah yang terhubung ke **Microsoft SQL Server**, melengkapi seluruh fitur frontend yang ada.

---

## Struktur Folder

```
backend/
├── app.py               # Entry point & application factory
├── config.py            # Konfigurasi SQL Server & env vars
├── models.py            # SQLAlchemy models (7 tabel)
├── requirements.txt     # Dependencies
├── routes/
│   ├── auth.py          # Login/signup patient, nakes, admin + Google OAuth
│   ├── patient.py       # Dashboard pasien, drug check, API logs
│   ├── nakes.py         # Dashboard nakes, jadwal obat, rujukan BPJS
│   └── admin.py         # Dashboard admin, verifikasi nakes, statistik
└── services/
    └── ml.py            # Prediksi risiko TBC + rekomendasi klinik
```

---

## 1. Prasyarat

### Install ODBC Driver for SQL Server

**macOS (Homebrew):**
```bash
brew tap microsoft/mssql-release https://github.com/Microsoft/homebrew-mssql-release
brew install msodbcsql17 mssql-tools
```

**Ubuntu/Debian:**
```bash
curl https://packages.microsoft.com/keys/microsoft.asc | apt-key add -
curl https://packages.microsoft.com/config/ubuntu/20.04/prod.list > /etc/apt/sources.list.d/mssql-release.list
apt-get update
ACCEPT_EULA=Y apt-get install -y msodbcsql17
```

**Windows:** Download dari [Microsoft ODBC Driver 17](https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server)

---

## 2. Setup Database SQL Server

Buat database baru di SQL Server Management Studio (SSMS) atau via sqlcmd:

```sql
CREATE DATABASE tbcallcenter;
GO
```

Buat user (opsional, bisa pakai `sa`):
```sql
CREATE LOGIN tbcuser WITH PASSWORD = 'YourPassword123!';
CREATE USER  tbcuser FOR LOGIN tbcuser;
ALTER ROLE db_owner ADD MEMBER tbcuser;
GO
```

---

## 3. Konfigurasi Koneksi

Set environment variables sebelum menjalankan app:

```bash
export SQL_SERVER="localhost"          # atau IP server SQL Server
export SQL_DATABASE="tbcallcenter"
export SQL_USER="sa"                   # atau tbcuser
export SQL_PASSWORD="YourPassword123!"
export SQL_DRIVER="ODBC Driver 17 for SQL Server"
export SECRET_KEY="ganti-dengan-secret-kamu"
export ADMIN_CODE="BRIDA-ADMIN-2024"
```

Atau edit langsung di `backend/config.py` pada bagian:
```python
SQL_SERVER   = 'localhost'
SQL_DATABASE = 'tbcallcenter'
SQL_USER     = 'sa'
SQL_PASSWORD = 'YourPassword123!'
```

---

## 4. Install Dependencies

```bash
cd /Users/jonnathanazarelss/Downloads/brida
source venv/bin/activate
pip install -r backend/requirements.txt
```

---

## 5. Jalankan Backend

### Cara 1 — Langsung via Python

```bash
cd /Users/jonnathanazarelss/Downloads/brida
source venv/bin/activate
python -m backend.app
```

App berjalan di `http://localhost:5001`

### Cara 2 — Via run.py (disarankan)

Buat file `run.py` di root folder:
```python
from backend.app import create_app
app = create_app('development')
if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5001)
```

Lalu jalankan:
```bash
python run.py
```

### Cara 3 — Dengan ngrok

```bash
# Terminal 1
python -m backend.app

# Terminal 2
ngrok http 5001
```

---

## 6. Tabel yang Dibuat Otomatis

Saat pertama kali dijalankan, `db.create_all()` akan membuat tabel berikut di SQL Server:

| Tabel                   | Keterangan                          |
|-------------------------|-------------------------------------|
| `patients`              | Data & akun pasien                  |
| `health_records`        | Laporan keluhan + prediksi risiko   |
| `health_workers`        | Data tenaga kesehatan               |
| `drug_schedules`        | Jadwal minum obat                   |
| `drug_consumption_logs` | Log harian konsumsi obat            |
| `referrals`             | Surat rujukan BPJS                  |
| `admins`                | Akun administrator                  |

---

## 7. Endpoint Utama

| Method | URL                                  | Keterangan                  |
|--------|--------------------------------------|-----------------------------|
| GET    | `/`                                  | Halaman utama               |
| GET    | `/patient/auth`                      | Login/signup pasien         |
| POST   | `/patient/auth`                      | Proses login/signup         |
| GET    | `/patient/google/login`              | Google OAuth redirect       |
| GET    | `/patient/google/callback`           | Google OAuth callback       |
| GET    | `/patient/dashboard`                 | Dashboard pasien            |
| POST   | `/patient/dashboard`                 | Submit laporan keluhan      |
| POST   | `/patient/drug/check/<id>`           | Toggle konsumsi obat        |
| GET    | `/nakes/auth`                        | Login/signup nakes          |
| GET    | `/nakes/dashboard`                   | Dashboard nakes             |
| POST   | `/nakes/dashboard`                   | Tambah jadwal/rujukan       |
| GET    | `/admin/login`                       | Login admin                 |
| GET    | `/admin/dashboard`                   | Dashboard admin             |
| POST   | `/admin/dashboard`                   | Kelola data (verify, dll.)  |
| GET    | `/logout`                            | Logout                      |
| GET    | `/api/admin/stats`                   | JSON statistik sistem       |
| GET    | `/api/admin/patients`                | JSON daftar pasien          |
| GET    | `/api/admin/referrals`               | JSON daftar rujukan         |
| GET    | `/api/patient/drug/logs`             | JSON log konsumsi obat      |
| GET    | `/api/nakes/compliance/<patient_id>` | JSON kepatuhan pasien       |

---

## 8. Perbedaan dengan app.py Asal (SQLite)

| Aspek              | `app.py` (original)    | `backend/` (baru)             |
|--------------------|------------------------|-------------------------------|
| Database           | SQLite (file lokal)    | SQL Server (production-grade) |
| Struktur           | Single file            | Modular (blueprints)          |
| No. rujukan        | Tidak ada              | Auto-generate (`RJK-YYYYMMDD-XXXXXX`) |
| Cascade delete     | Tidak ada              | `ondelete='CASCADE'`          |
| Unique constraint  | Tidak ada di log       | Log unik per jadwal+hari      |
| API endpoints      | Tidak ada              | `/api/*` untuk JSON           |
| Config management  | Hardcoded              | Class-based + env vars        |
