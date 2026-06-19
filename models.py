from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

class Patient(UserMixin, db.Model):
    __tablename__ = 'patients'
    id            = db.Column(db.Integer, primary_key=True)
    nama          = db.Column(db.String(150), nullable=False)
    email         = db.Column(db.String(150), unique=True, nullable=False)
    nik           = db.Column(db.String(16),  unique=True, nullable=False)
    no_telp       = db.Column(db.String(15),  nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)
    health_records = db.relationship('HealthRecord',       backref='patient', lazy=True)
    drug_schedules = db.relationship('DrugSchedule',       backref='patient', lazy=True)
    referrals      = db.relationship('Referral',           backref='patient', lazy=True)
    drug_logs      = db.relationship('DrugConsumptionLog', backref='patient', lazy=True)

class HealthRecord(db.Model):
    __tablename__      = 'health_records'
    id                 = db.Column(db.Integer, primary_key=True)
    patient_id         = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    usia               = db.Column(db.Integer)
    riwayat_kesehatan  = db.Column(db.Text)
    jadwal_kontrol     = db.Column(db.Date)
    keluhan            = db.Column(db.Text)
    file_riwayat_tb    = db.Column(db.String(256))
    prediksi_risiko    = db.Column(db.String(50))
    shap_values        = db.Column(db.Text)
    rekomendasi_klinik = db.Column(db.Text)
    created_at         = db.Column(db.DateTime, default=datetime.utcnow)

class HealthWorker(UserMixin, db.Model):
    __tablename__  = 'health_workers'
    id             = db.Column(db.Integer, primary_key=True)
    nama           = db.Column(db.String(150), nullable=False)
    gelar          = db.Column(db.String(100), nullable=False)
    email          = db.Column(db.String(150), unique=True, nullable=False)
    no_str         = db.Column(db.String(50),  unique=True, nullable=False)
    jenis_instansi = db.Column(db.String(10),  nullable=False)
    nama_instansi  = db.Column(db.String(200), nullable=False)
    password_hash  = db.Column(db.String(256), nullable=False)
    is_verified    = db.Column(db.Boolean, default=False)
    created_at     = db.Column(db.DateTime, default=datetime.utcnow)
    drug_schedules = db.relationship('DrugSchedule', backref='health_worker', lazy=True)
    referrals      = db.relationship('Referral',      backref='doctor',       lazy=True)

class DrugSchedule(db.Model):
    __tablename__   = 'drug_schedules'
    id              = db.Column(db.Integer, primary_key=True)
    patient_id      = db.Column(db.Integer, db.ForeignKey('patients.id'),       nullable=False)
    created_by_hw   = db.Column(db.Integer, db.ForeignKey('health_workers.id'), nullable=True)
    nama_obat       = db.Column(db.String(200), nullable=False)
    dosis           = db.Column(db.String(100), nullable=False)
    waktu_minum     = db.Column(db.String(50),  nullable=False)
    tanggal_mulai   = db.Column(db.Date, nullable=False)
    tanggal_selesai = db.Column(db.Date, nullable=True)
    catatan         = db.Column(db.Text)
    is_active       = db.Column(db.Boolean, default=True)
    created_at      = db.Column(db.DateTime, default=datetime.utcnow)
    logs            = db.relationship('DrugConsumptionLog', backref='schedule', lazy=True)

class DrugConsumptionLog(db.Model):
    __tablename__  = 'drug_consumption_logs'
    id             = db.Column(db.Integer, primary_key=True)
    schedule_id    = db.Column(db.Integer, db.ForeignKey('drug_schedules.id'), nullable=False)
    patient_id     = db.Column(db.Integer, db.ForeignKey('patients.id'),       nullable=False)
    tanggal        = db.Column(db.Date,    nullable=False)
    is_consumed    = db.Column(db.Boolean, default=False)
    waktu_konsumsi = db.Column(db.DateTime, nullable=True)
    catatan_pasien = db.Column(db.Text)

class Referral(db.Model):
    __tablename__         = 'referrals'
    id                    = db.Column(db.Integer, primary_key=True)
    patient_id            = db.Column(db.Integer, db.ForeignKey('patients.id'),       nullable=False)
    doctor_id             = db.Column(db.Integer, db.ForeignKey('health_workers.id'), nullable=False)
    no_rujukan            = db.Column(db.String(50), unique=True, nullable=False)
    tgl_rujukan           = db.Column(db.Date, nullable=False)
    tgl_berlaku_sampai    = db.Column(db.Date)
    no_bpjs_pasien        = db.Column(db.String(20))
    jenis_peserta         = db.Column(db.String(50))
    diagnosa_utama        = db.Column(db.String(300), nullable=False)
    kode_icd              = db.Column(db.String(20))
    tingkat_keparahan     = db.Column(db.String(20), nullable=False)
    alasan_rujukan        = db.Column(db.Text, nullable=False)
    usia_saat_rujukan     = db.Column(db.Integer)
    berat_badan           = db.Column(db.Float)
    tekanan_darah_sistol  = db.Column(db.Integer)
    tekanan_darah_diastol = db.Column(db.Integer)
    skala_nyeri_tulang    = db.Column(db.Integer)
    intensitas_keringat_malam = db.Column(db.String(20))
    perubahan_berat_badan = db.Column(db.String(50))
    komorbiditas          = db.Column(db.String(300))
    fase_pengobatan       = db.Column(db.String(50))
    durasi_pengobatan     = db.Column(db.String(50))
    riwayat_ltfu          = db.Column(db.Boolean, default=False)
    geolokasi             = db.Column(db.String(200))
    nama_rs_tujuan        = db.Column(db.String(200), nullable=False)
    poli_tujuan           = db.Column(db.String(100), nullable=False)
    kota_rs               = db.Column(db.String(100), nullable=False)
    status                = db.Column(db.String(20), default='Aktif')
    catatan_dokter        = db.Column(db.Text)
    created_at            = db.Column(db.DateTime, default=datetime.utcnow)

class Admin(UserMixin, db.Model):
    __tablename__ = 'admins'
    id            = db.Column(db.Integer, primary_key=True)
    username      = db.Column(db.String(100), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    kode_admin    = db.Column(db.String(50),  nullable=False)
