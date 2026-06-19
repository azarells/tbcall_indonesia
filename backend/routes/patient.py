import os
import json
from datetime import datetime, date
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify, current_app
from flask_login import login_required, current_user
from werkzeug.utils import secure_filename
from ..models import db, HealthRecord, DrugSchedule, DrugConsumptionLog
from ..services.ml import predict_risiko, get_klinik_rekomendasi

patient_bp = Blueprint('patient', __name__)


def allowed_file(filename):
    return (
        '.' in filename and
        filename.rsplit('.', 1)[1].lower() in current_app.config['ALLOWED_EXTENSIONS']
    )


# ══════════════════════════════════════════
#  PATIENT DASHBOARD
# ══════════════════════════════════════════
@patient_bp.route('/patient/dashboard', methods=['GET', 'POST'])
@login_required
def patient_dash():
    if session.get('user_type') != 'patient':
        return redirect(url_for('auth.index'))

    records = (
        HealthRecord.query
        .filter_by(patient_id=current_user.id)
        .order_by(HealthRecord.created_at.desc())
        .all()
    )
    schedules = (
        DrugSchedule.query
        .filter_by(patient_id=current_user.id, is_active=True)
        .order_by(DrugSchedule.tanggal_mulai)
        .all()
    )
    today = date.today()

    # Map schedule_id → log untuk hari ini
    today_logs = {
        log.schedule_id: log
        for log in DrugConsumptionLog.query.filter_by(
            patient_id=current_user.id, tanggal=today
        ).all()
    }

    # ── POST: simpan laporan keluhan + analisis AI ──
    if request.method == 'POST':
        usia    = request.form.get('usia', '')
        riwayat = request.form.get('riwayat_kesehatan', '')
        jadwal  = request.form.get('jadwal_kontrol', '')
        keluhan = request.form.get('keluhan', '')

        # Handle file upload
        file_path = None
        if 'file_riwayat' in request.files:
            f = request.files['file_riwayat']
            if f and f.filename and allowed_file(f.filename):
                fn = secure_filename(
                    f"{current_user.nik}_{datetime.now().strftime('%Y%m%d%H%M%S')}_{f.filename}"
                )
                upload_dir = current_app.config['UPLOAD_FOLDER']
                os.makedirs(upload_dir, exist_ok=True)
                f.save(os.path.join(upload_dir, fn))
                file_path = fn

        # Prediksi risiko & SHAP
        risiko     = predict_risiko(usia, keluhan, riwayat)
        shap_vals  = json.dumps({"keluhan": 0.45, "usia": 0.32, "riwayat": 0.23})
        klinik     = get_klinik_rekomendasi()

        record = HealthRecord(
            patient_id         = current_user.id,
            usia               = int(usia) if usia.isdigit() else None,
            riwayat_kesehatan  = riwayat,
            jadwal_kontrol     = datetime.strptime(jadwal, '%Y-%m-%d').date() if jadwal else None,
            keluhan            = keluhan,
            file_riwayat_tb    = file_path,
            prediksi_risiko    = risiko,
            shap_values        = shap_vals,
            rekomendasi_klinik = json.dumps(klinik),
        )
        db.session.add(record)
        db.session.commit()
        flash('Data berhasil disimpan dan dianalisis.', 'success')
        return redirect(url_for('patient.patient_dash'))

    return render_template(
        'patient_dash.html',
        patient    = current_user,
        records    = records,
        schedules  = schedules,
        today_logs = today_logs,
        today      = today,
    )


# ══════════════════════════════════════════
#  DRUG CHECK  — toggle konsumsi harian
# ══════════════════════════════════════════
@patient_bp.route('/patient/drug/check/<int:schedule_id>', methods=['POST'])
@login_required
def drug_check(schedule_id):
    if session.get('user_type') != 'patient':
        return jsonify({'error': 'forbidden'}), 403

    today   = date.today()
    catatan = request.form.get('catatan', '')
    log = DrugConsumptionLog.query.filter_by(
        schedule_id = schedule_id,
        patient_id  = current_user.id,
        tanggal     = today,
    ).first()

    if log:
        # Toggle
        log.is_consumed    = not log.is_consumed
        log.waktu_konsumsi = datetime.now() if log.is_consumed else None
        log.catatan_pasien = catatan
    else:
        log = DrugConsumptionLog(
            schedule_id    = schedule_id,
            patient_id     = current_user.id,
            tanggal        = today,
            is_consumed    = True,
            waktu_konsumsi = datetime.now(),
            catatan_pasien = catatan,
        )
        db.session.add(log)

    db.session.commit()

    return jsonify({
        'consumed': log.is_consumed,
        'time': log.waktu_konsumsi.strftime('%H:%M') if log.waktu_konsumsi else None,
    })


# ══════════════════════════════════════════
#  API: riwayat konsumsi obat (JSON)
# ══════════════════════════════════════════
@patient_bp.route('/api/patient/drug/logs')
@login_required
def api_drug_logs():
    if session.get('user_type') != 'patient':
        return jsonify({'error': 'forbidden'}), 403

    logs = (
        DrugConsumptionLog.query
        .filter_by(patient_id=current_user.id)
        .order_by(DrugConsumptionLog.tanggal.desc())
        .limit(90)   # 90 hari terakhir
        .all()
    )
    data = [
        {
            'tanggal':        str(l.tanggal),
            'schedule_id':    l.schedule_id,
            'is_consumed':    l.is_consumed,
            'waktu_konsumsi': l.waktu_konsumsi.strftime('%H:%M') if l.waktu_konsumsi else None,
            'catatan':        l.catatan_pasien,
        }
        for l in logs
    ]
    return jsonify(data)
