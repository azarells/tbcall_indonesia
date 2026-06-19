import os
import random
import string
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, current_app
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from ..models import db, Patient, HealthWorker, Admin

auth_bp = Blueprint('auth', __name__)


# ══════════════════════════════════════════
#  HOME
# ══════════════════════════════════════════
@auth_bp.route('/')
def index():
    return render_template('index.html')


# ══════════════════════════════════════════
#  PATIENT AUTH  — login & signup
# ══════════════════════════════════════════
@auth_bp.route('/patient/auth', methods=['GET', 'POST'])
def patient_auth():
    if request.method == 'POST':
        action = request.form.get('action')

        # ── Signup ──
        if action == 'signup':
            nama    = request.form.get('nama', '').strip()
            email   = request.form.get('email', '').strip()
            nik     = request.form.get('nik', '').strip()
            no_telp = request.form.get('no_telp', '').strip()
            password = request.form.get('password', '')

            if len(nik) != 16 or not nik.isdigit():
                flash('NIK harus 16 digit angka.', 'error')
                return redirect(url_for('auth.patient_auth'))
            if Patient.query.filter_by(email=email).first():
                flash('Email sudah terdaftar.', 'error')
                return redirect(url_for('auth.patient_auth'))
            if Patient.query.filter_by(nik=nik).first():
                flash('NIK sudah terdaftar.', 'error')
                return redirect(url_for('auth.patient_auth'))

            patient = Patient(
                nama=nama, email=email, nik=nik, no_telp=no_telp,
                password_hash=generate_password_hash(password)
            )
            db.session.add(patient)
            db.session.commit()
            flash('Registrasi berhasil! Silakan login.', 'success')
            return redirect(url_for('auth.patient_auth'))

        # ── Login ──
        elif action == 'login':
            identifier = request.form.get('identifier', '').strip()
            password   = request.form.get('password', '')
            patient = Patient.query.filter(
                (Patient.nik == identifier) | (Patient.email == identifier)
            ).first()
            if patient and check_password_hash(patient.password_hash, password):
                session['user_type'] = 'patient'
                login_user(patient)
                return redirect(url_for('patient.patient_dash'))
            flash('NIK/Email atau password salah.', 'error')

    return render_template('patient_auth.html')


# ══════════════════════════════════════════
#  GOOGLE OAUTH
# ══════════════════════════════════════════
@auth_bp.route('/patient/google/login')
def google_login():
    from .. app import google
    if request.host.startswith('127.0.0.1') or request.host.startswith('localhost'):
        redirect_uri = 'http://127.0.0.1:5001/patient/google/callback'
    else:
        redirect_uri = f'https://{request.host}/patient/google/callback'
    return google.authorize_redirect(redirect_uri)


@auth_bp.route('/patient/google/callback')
def google_callback():
    from ..app import google
    try:
        token    = google.authorize_access_token()
        userinfo = token.get('userinfo')
        if not userinfo:
            flash('Gagal mendapatkan info dari Google.', 'error')
            return redirect(url_for('auth.patient_auth'))

        email = userinfo.get('email')
        nama  = userinfo.get('name', email)
        patient = Patient.query.filter_by(email=email).first()

        if not patient:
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
        return redirect(url_for('patient.patient_dash'))

    except Exception as e:
        flash(f'Login Google gagal: {str(e)}', 'error')
        return redirect(url_for('auth.patient_auth'))


# ══════════════════════════════════════════
#  NAKES AUTH  — login & signup
# ══════════════════════════════════════════
@auth_bp.route('/nakes/auth', methods=['GET', 'POST'])
def nakes_auth():
    if request.method == 'POST':
        action = request.form.get('action')

        # ── Signup ──
        if action == 'signup':
            nama     = request.form.get('nama', '').strip()
            gelar    = request.form.get('gelar', '').strip()
            email    = request.form.get('email', '').strip()
            no_str   = request.form.get('no_str', '').strip()
            jenis    = request.form.get('jenis_instansi', '')
            instansi = request.form.get('nama_instansi', '').strip()
            password = request.form.get('password', '')

            if HealthWorker.query.filter_by(email=email).first():
                flash('Email sudah terdaftar.', 'error')
                return redirect(url_for('auth.nakes_auth'))
            if HealthWorker.query.filter_by(no_str=no_str).first():
                flash('Nomor STR sudah terdaftar.', 'error')
                return redirect(url_for('auth.nakes_auth'))

            hw = HealthWorker(
                nama=nama, gelar=gelar, email=email, no_str=no_str,
                jenis_instansi=jenis, nama_instansi=instansi,
                password_hash=generate_password_hash(password)
            )
            db.session.add(hw)
            db.session.commit()
            flash('Registrasi berhasil! Akun Anda menunggu verifikasi admin.', 'success')
            return redirect(url_for('auth.nakes_auth'))

        # ── Login ──
        elif action == 'login':
            email    = request.form.get('email', '').strip()
            password = request.form.get('password', '')
            hw = HealthWorker.query.filter_by(email=email).first()

            if hw and check_password_hash(hw.password_hash, password):
                if not hw.is_verified:
                    flash('Akun Anda belum diverifikasi oleh admin.', 'error')
                    return redirect(url_for('auth.nakes_auth'))
                session['user_type'] = 'health_worker'
                login_user(hw)
                return redirect(url_for('nakes.nakes_dash'))
            flash('Email atau password salah.', 'error')

    return render_template('nakes_auth.html')


# ══════════════════════════════════════════
#  ADMIN AUTH
# ══════════════════════════════════════════
@auth_bp.route('/admin/login', methods=['GET', 'POST'])
def admin_login():
    admin_code = current_app.config['ADMIN_CODE']

    if request.method == 'POST':
        kode     = request.form.get('kode_admin', '')
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        if kode == admin_code:
            admin = Admin.query.filter_by(username=username).first()
            # Auto-create admin pertama kali jika kode benar
            if not admin:
                admin = Admin(
                    username=username,
                    password_hash=generate_password_hash(password),
                    kode_admin=kode
                )
                db.session.add(admin)
                db.session.commit()

            if check_password_hash(admin.password_hash, password):
                session['user_type'] = 'admin'
                login_user(admin)
                return redirect(url_for('admin.admin_dash'))

        flash('Kode admin atau kredensial salah.', 'error')

    return render_template('admin_login.html')


# ══════════════════════════════════════════
#  LOGOUT
# ══════════════════════════════════════════
@auth_bp.route('/logout')
@login_required
def logout():
    session.pop('user_type', None)
    logout_user()
    return redirect(url_for('auth.index'))
