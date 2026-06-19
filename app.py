from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from models import db, Patient, HealthRecord, HealthWorker, DrugSchedule, DrugConsumptionLog, Admin
import os, json
from datetime import datetime, date

app = Flask(__name__)
app.config['SECRET_KEY'] = 'tbcallcenter-secret-2024'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///tbcallcenter.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

ADMIN_CODE      = 'BRIDA-ADMIN-2024'
ALLOWED_EXTENSIONS = {'pdf', 'png', 'jpg', 'jpeg'}

# ── Google OAuth ──
from authlib.integrations.flask_client import OAuth

# Ganti teks rahasia Anda menjadi seperti ini
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET")


oauth = OAuth(app)
google = oauth.register(
    name='google',
    client_id=GOOGLE_CLIENT_ID,
    client_secret=GOOGLE_CLIENT_SECRET,
    server_metadata_url='https://accounts.google.com/.well-known/openid-configuration',
    client_kwargs={'scope': 'openid email profile'},
)

db.init_app(app)
login_manager = LoginManager(app)
login_manager.login_view = 'patient_auth'

os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# ── Jinja2 filters ──
import json as _json
@app.template_filter('from_json')
def from_json_filter(value):
    try: return _json.loads(value)
    except: return {}

@app.context_processor
def inject_now():
    return {'now': datetime.now(), 'today': date.today()}

def allowed_file(f):
    return '.' in f and f.rsplit('.',1)[1].lower() in ALLOWED_EXTENSIONS

@login_manager.user_loader
def load_user(user_id):
    t = session.get('user_type')
    if t == 'admin':         return Admin.query.get(int(user_id))
    if t == 'health_worker': return HealthWorker.query.get(int(user_id))
    return Patient.query.get(int(user_id))

# ══════════════════════════════════════════
#  NATIVE / HOME
# ══════════════════════════════════════════
@app.route('/')
def index():
    return render_template('index.html')

# ══════════════════════════════════════════
#  PATIENT AUTH
# ══════════════════════════════════════════
@app.route('/patient/auth', methods=['GET','POST'])
def patient_auth():
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'signup':
            nama, email = request.form.get('nama','').strip(), request.form.get('email','').strip()
            nik, no_telp = request.form.get('nik','').strip(), request.form.get('no_telp','').strip()
            password = request.form.get('password','')
            if len(nik) != 16 or not nik.isdigit():
                flash('NIK harus 16 digit angka.', 'error'); return redirect(url_for('patient_auth'))
            if Patient.query.filter_by(email=email).first():
                flash('Email sudah terdaftar.', 'error'); return redirect(url_for('patient_auth'))
            if Patient.query.filter_by(nik=nik).first():
                flash('NIK sudah terdaftar.', 'error'); return redirect(url_for('patient_auth'))
            db.session.add(Patient(nama=nama, email=email, nik=nik, no_telp=no_telp,
                                   password_hash=generate_password_hash(password)))
            db.session.commit()
            flash('Registrasi berhasil! Silakan login.', 'success')
            return redirect(url_for('patient_auth'))
        elif action == 'login':
            identifier = request.form.get('identifier','').strip()
            password   = request.form.get('password','')
            patient = Patient.query.filter(
                (Patient.nik == identifier) | (Patient.email == identifier)).first()
            if patient and check_password_hash(patient.password_hash, password):
                session['user_type'] = 'patient'
                login_user(patient)
                return redirect(url_for('patient_dash'))
            flash('NIK/Email atau password salah.', 'error')
    return render_template('patient_auth.html')

# ── Google OAuth Login ──
@app.route('/patient/google/login')
def google_login():
    if request.host.startswith('127.0.0.1') or request.host.startswith('localhost'):
        redirect_uri = 'http://127.0.0.1:8080/patient/google/callback'
    else:
        redirect_uri = f'https://{request.host}/patient/google/callback'
    return google.authorize_redirect(redirect_uri)

@app.route('/patient/google/callback')
def google_callback():
    try:
        token = google.authorize_access_token()
        userinfo = token.get('userinfo')
        if not userinfo:
            flash('Gagal mendapatkan info dari Google.', 'error')
            return redirect(url_for('patient_auth'))
        email = userinfo.get('email')
        nama  = userinfo.get('name', email)
        patient = Patient.query.filter_by(email=email).first()
        if not patient:
            import random, string
            temp_nik = ''.join(random.choices(string.digits, k=16))
            patient = Patient(
                nama=nama, email=email, nik=temp_nik, no_telp='',
                password_hash=generate_password_hash(os.urandom(16).hex())
            )
            db.session.add(patient)
            db.session.commit()
            flash('Akun baru dibuat via Google. Lengkapi NIK & No. Telp di profil Anda.', 'success')
        session['user_type'] = 'patient'
        login_user(patient)
        return redirect(url_for('patient_dash'))
    except Exception as e:
        flash(f'Login Google gagal: {str(e)}', 'error')
        return redirect(url_for('patient_auth'))

# ══════════════════════════════════════════
#  PATIENT DASHBOARD
# ══════════════════════════════════════════
@app.route('/patient/dashboard', methods=['GET','POST'])
@login_required
def patient_dash():
    if session.get('user_type') != 'patient': return redirect(url_for('index'))
    records  = HealthRecord.query.filter_by(patient_id=current_user.id)\
                                 .order_by(HealthRecord.created_at.desc()).all()
    schedules = DrugSchedule.query.filter_by(patient_id=current_user.id, is_active=True)\
                                  .order_by(DrugSchedule.tanggal_mulai).all()
    today     = date.today()
    # Build today's checklist status
    today_logs = {l.schedule_id: l for l in
                  DrugConsumptionLog.query.filter_by(patient_id=current_user.id, tanggal=today).all()}

    if request.method == 'POST':
        usia, riwayat = request.form.get('usia',''), request.form.get('riwayat_kesehatan','')
        jadwal, keluhan = request.form.get('jadwal_kontrol',''), request.form.get('keluhan','')
        file_path = None
        if 'file_riwayat' in request.files:
            f = request.files['file_riwayat']
            if f and f.filename and allowed_file(f.filename):
                fn = secure_filename(f"{current_user.nik}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{f.filename}")
                f.save(os.path.join(app.config['UPLOAD_FOLDER'], fn))
                file_path = fn
        risiko    = predict_risiko(usia, keluhan, riwayat)
        shap_vals = json.dumps({"keluhan":0.45,"usia":0.32,"riwayat":0.23})
        klinik    = get_klinik_rekomendasi()
        db.session.add(HealthRecord(
            patient_id=current_user.id, usia=int(usia) if usia.isdigit() else None,
            riwayat_kesehatan=riwayat,
            jadwal_kontrol=datetime.strptime(jadwal,'%Y-%m-%d').date() if jadwal else None,
            keluhan=keluhan, file_riwayat_tb=file_path, prediksi_risiko=risiko,
            shap_values=shap_vals, rekomendasi_klinik=json.dumps(klinik)))
        db.session.commit()
        flash('Data berhasil disimpan dan dianalisis.', 'success')
        return redirect(url_for('patient_dash'))
    return render_template('patient_dash.html', patient=current_user, records=records,
                           schedules=schedules, today_logs=today_logs, today=today)

# ── Checklist minum obat ──
@app.route('/patient/drug/check/<int:schedule_id>', methods=['POST'])
@login_required
def drug_check(schedule_id):
    if session.get('user_type') != 'patient': return jsonify({'error':'forbidden'}), 403
    today = date.today()
    log   = DrugConsumptionLog.query.filter_by(
        schedule_id=schedule_id, patient_id=current_user.id, tanggal=today).first()
    catatan = request.form.get('catatan','')
    if log:
        log.is_consumed    = not log.is_consumed
        log.waktu_konsumsi = datetime.now() if log.is_consumed else None
        log.catatan_pasien = catatan
    else:
        log = DrugConsumptionLog(schedule_id=schedule_id, patient_id=current_user.id,
                                 tanggal=today, is_consumed=True,
                                 waktu_konsumsi=datetime.now(), catatan_pasien=catatan)
        db.session.add(log)
    db.session.commit()
    return jsonify({'consumed': log.is_consumed,
                    'time': log.waktu_konsumsi.strftime('%H:%M') if log.waktu_konsumsi else None})

# ══════════════════════════════════════════
#  HEALTH WORKER AUTH
# ══════════════════════════════════════════
@app.route('/nakes/auth', methods=['GET','POST'])
def nakes_auth():
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'signup':
            nama   = request.form.get('nama','').strip()
            gelar  = request.form.get('gelar','').strip()
            email  = request.form.get('email','').strip()
            no_str = request.form.get('no_str','').strip()
            jenis  = request.form.get('jenis_instansi','')
            instansi = request.form.get('nama_instansi','').strip()
            password = request.form.get('password','')
            if HealthWorker.query.filter_by(email=email).first():
                flash('Email sudah terdaftar.', 'error'); return redirect(url_for('nakes_auth'))
            if HealthWorker.query.filter_by(no_str=no_str).first():
                flash('Nomor STR sudah terdaftar.', 'error'); return redirect(url_for('nakes_auth'))
            db.session.add(HealthWorker(nama=nama, gelar=gelar, email=email, no_str=no_str,
                                        jenis_instansi=jenis, nama_instansi=instansi,
                                        password_hash=generate_password_hash(password)))
            db.session.commit()
            flash('Registrasi berhasil! Akun Anda menunggu verifikasi admin.', 'success')
            return redirect(url_for('nakes_auth'))
        elif action == 'login':
            email    = request.form.get('email','').strip()
            password = request.form.get('password','')
            hw = HealthWorker.query.filter_by(email=email).first()
            if hw and check_password_hash(hw.password_hash, password):
                if not hw.is_verified:
                    flash('Akun Anda belum diverifikasi oleh admin.', 'error')
                    return redirect(url_for('nakes_auth'))
                session['user_type'] = 'health_worker'
                login_user(hw)
                return redirect(url_for('nakes_dash'))
            flash('Email atau password salah.', 'error')
    return render_template('nakes_auth.html')

# ══════════════════════════════════════════
#  HEALTH WORKER DASHBOARD
# ══════════════════════════════════════════
@app.route('/nakes/dashboard', methods=['GET','POST'])
@login_required
def nakes_dash():
    if session.get('user_type') != 'health_worker': return redirect(url_for('index'))
    patients  = Patient.query.order_by(Patient.nama).all()
    schedules = DrugSchedule.query.filter_by(created_by_hw=current_user.id)\
                                  .order_by(DrugSchedule.created_at.desc()).all()
    if request.method == 'POST':
        patient_id = request.form.get('patient_id')
        nama_obat  = request.form.get('nama_obat','').strip()
        dosis      = request.form.get('dosis','').strip()
        waktu      = request.form.get('waktu_minum','')
        tgl_mulai  = request.form.get('tanggal_mulai','')
        tgl_selesai= request.form.get('tanggal_selesai','')
        catatan    = request.form.get('catatan','')
        db.session.add(DrugSchedule(
            patient_id=int(patient_id), created_by_hw=current_user.id,
            nama_obat=nama_obat, dosis=dosis, waktu_minum=waktu,
            tanggal_mulai=datetime.strptime(tgl_mulai,'%Y-%m-%d').date() if tgl_mulai else date.today(),
            tanggal_selesai=datetime.strptime(tgl_selesai,'%Y-%m-%d').date() if tgl_selesai else None,
            catatan=catatan))
        db.session.commit()
        flash(f'Jadwal obat berhasil ditambahkan untuk pasien.', 'success')
        return redirect(url_for('nakes_dash'))
    return render_template('nakes_dash.html', hw=current_user, patients=patients, schedules=schedules)

# ══════════════════════════════════════════
#  ADMIN
# ══════════════════════════════════════════
@app.route('/admin/login', methods=['GET','POST'])
def admin_login():
    if request.method == 'POST':
        kode, username = request.form.get('kode_admin',''), request.form.get('username','').strip()
        password = request.form.get('password','')
        if kode == ADMIN_CODE:
            admin = Admin.query.filter_by(username=username).first()
            if not admin:
                admin = Admin(username=username, password_hash=generate_password_hash(password), kode_admin=kode)
                db.session.add(admin); db.session.commit()
            if check_password_hash(admin.password_hash, password):
                session['user_type'] = 'admin'; login_user(admin)
                return redirect(url_for('admin_dash'))
        flash('Kode admin atau kredensial salah.', 'error')
    return render_template('admin_login.html')

@app.route('/admin/dashboard', methods=['GET','POST'])
@login_required
def admin_dash():
    if session.get('user_type') != 'admin': return redirect(url_for('index'))
    patients  = Patient.query.order_by(Patient.created_at.desc()).all()
    records   = HealthRecord.query.order_by(HealthRecord.created_at.desc()).all()
    nakes_list= HealthWorker.query.order_by(HealthWorker.created_at.desc()).all()
    all_schedules = DrugSchedule.query.order_by(DrugSchedule.created_at.desc()).all()

    # Admin tambah jadwal obat
    if request.method == 'POST':
        action = request.form.get('action')
        if action == 'add_schedule':
            patient_id  = request.form.get('patient_id')
            nama_obat   = request.form.get('nama_obat','').strip()
            dosis       = request.form.get('dosis','').strip()
            waktu       = request.form.get('waktu_minum','')
            tgl_mulai   = request.form.get('tanggal_mulai','')
            tgl_selesai = request.form.get('tanggal_selesai','')
            catatan     = request.form.get('catatan','')
            db.session.add(DrugSchedule(
                patient_id=int(patient_id), created_by_hw=None,
                nama_obat=nama_obat, dosis=dosis, waktu_minum=waktu,
                tanggal_mulai=datetime.strptime(tgl_mulai,'%Y-%m-%d').date() if tgl_mulai else date.today(),
                tanggal_selesai=datetime.strptime(tgl_selesai,'%Y-%m-%d').date() if tgl_selesai else None,
                catatan=catatan))
            db.session.commit()
            flash('Jadwal obat berhasil ditambahkan.', 'success')
        elif action == 'verify_nakes':
            hw_id = request.form.get('hw_id')
            hw = HealthWorker.query.get(int(hw_id))
            if hw: hw.is_verified = True; db.session.commit()
            flash(f'{hw.nama} berhasil diverifikasi.', 'success')
        elif action == 'reject_nakes':
            hw_id = request.form.get('hw_id')
            hw = HealthWorker.query.get(int(hw_id))
            if hw: db.session.delete(hw); db.session.commit()
            flash('Akun tenaga kesehatan ditolak dan dihapus.', 'success')
        return redirect(url_for('admin_dash'))

    stats = {
        'total_pasien':   Patient.query.count(),
        'total_keluhan':  HealthRecord.query.count(),
        'risiko_tinggi':  HealthRecord.query.filter_by(prediksi_risiko='Tinggi').count(),
        'risiko_sedang':  HealthRecord.query.filter_by(prediksi_risiko='Sedang').count(),
        'risiko_rendah':  HealthRecord.query.filter_by(prediksi_risiko='Rendah').count(),
        'total_nakes':    HealthWorker.query.count(),
        'nakes_pending':  HealthWorker.query.filter_by(is_verified=False).count(),
    }
    return render_template('admin_dash.html', patients=patients, records=records,
                           nakes_list=nakes_list, all_schedules=all_schedules, stats=stats)

@app.route('/logout')
@login_required
def logout():
    session.pop('user_type', None); logout_user()
    return redirect(url_for('index'))

# ── Helpers ──
def predict_risiko(usia, keluhan, riwayat):
    score = 0
    try:
        if int(usia) > 50: score += 2
    except: pass
    if keluhan and any(k in keluhan.lower() for k in ['batuk','demam','nyeri','sesak','berdarah','keringat']): score += 3
    if riwayat and 'tb' in riwayat.lower(): score += 2
    return 'Tinggi' if score >= 5 else ('Sedang' if score >= 3 else 'Rendah')

def get_klinik_rekomendasi():
    return [
        {"nama":"RSUP Dr. Kariadi Semarang","alamat":"Jl. Dr. Sutomo No.16, Semarang","telp":"(024) 8413473","jarak":"2.1 km"},
        {"nama":"RS Tugurejo Semarang","alamat":"Jl. Walisongo No.137, Semarang","telp":"(024) 7605378","jarak":"4.3 km"},
        {"nama":"Puskesmas Semarang Tengah","alamat":"Jl. Pemuda No.45, Semarang","telp":"(024) 3546701","jarak":"1.8 km"},
    ]

with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5001)