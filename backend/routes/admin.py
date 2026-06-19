from datetime import datetime, date
from flask import Blueprint, render_template, request, redirect, url_for, flash, session, jsonify
from flask_login import login_required, current_user
from ..models import db, Patient, HealthRecord, HealthWorker, DrugSchedule, Referral

admin_bp = Blueprint('admin', __name__)


# ══════════════════════════════════════════
#  ADMIN DASHBOARD
# ══════════════════════════════════════════
@admin_bp.route('/admin/dashboard', methods=['GET', 'POST'])
@login_required
def admin_dash():
    if session.get('user_type') != 'admin':
        return redirect(url_for('auth.index'))

    patients      = Patient.query.order_by(Patient.created_at.desc()).all()
    records       = HealthRecord.query.order_by(HealthRecord.created_at.desc()).all()
    nakes_list    = HealthWorker.query.order_by(HealthWorker.created_at.desc()).all()
    all_schedules = DrugSchedule.query.order_by(DrugSchedule.created_at.desc()).all()
    all_referrals = Referral.query.order_by(Referral.created_at.desc()).all()

    if request.method == 'POST':
        action = request.form.get('action')

        # ── Tambah jadwal obat ──
        if action == 'add_schedule':
            patient_id  = request.form.get('patient_id')
            nama_obat   = request.form.get('nama_obat', '').strip()
            dosis       = request.form.get('dosis', '').strip()
            waktu       = request.form.get('waktu_minum', '')
            tgl_mulai   = request.form.get('tanggal_mulai', '')
            tgl_selesai = request.form.get('tanggal_selesai', '')
            catatan     = request.form.get('catatan', '')

            schedule = DrugSchedule(
                patient_id      = int(patient_id),
                created_by_hw   = None,  # dibuat oleh admin
                nama_obat       = nama_obat,
                dosis           = dosis,
                waktu_minum     = waktu,
                tanggal_mulai   = datetime.strptime(tgl_mulai, '%Y-%m-%d').date() if tgl_mulai else date.today(),
                tanggal_selesai = datetime.strptime(tgl_selesai, '%Y-%m-%d').date() if tgl_selesai else None,
                catatan         = catatan,
            )
            db.session.add(schedule)
            db.session.commit()
            flash('Jadwal obat berhasil ditambahkan.', 'success')

        # ── Verifikasi nakes ──
        elif action == 'verify_nakes':
            hw_id = request.form.get('hw_id')
            hw = HealthWorker.query.get(int(hw_id))
            if hw:
                hw.is_verified = True
                db.session.commit()
                flash(f'{hw.nama} berhasil diverifikasi.', 'success')

        # ── Tolak nakes ──
        elif action == 'reject_nakes':
            hw_id = request.form.get('hw_id')
            hw = HealthWorker.query.get(int(hw_id))
            if hw:
                db.session.delete(hw)
                db.session.commit()
                flash('Akun tenaga kesehatan ditolak dan dihapus.', 'success')

        # ── Hapus pasien ──
        elif action == 'delete_patient':
            patient_id = request.form.get('patient_id')
            patient = Patient.query.get(int(patient_id))
            if patient:
                db.session.delete(patient)
                db.session.commit()
                flash(f'Pasien {patient.nama} berhasil dihapus.', 'success')

        # ── Update status rujukan ──
        elif action == 'update_referral_status':
            referral_id = request.form.get('referral_id')
            new_status  = request.form.get('status')
            referral = Referral.query.get(int(referral_id))
            if referral:
                referral.status = new_status
                db.session.commit()
                flash('Status rujukan diperbarui.', 'success')

        return redirect(url_for('admin.admin_dash'))

    # ── Statistik ringkasan ──
    stats = {
        'total_pasien':    Patient.query.count(),
        'total_keluhan':   HealthRecord.query.count(),
        'risiko_tinggi':   HealthRecord.query.filter_by(prediksi_risiko='Tinggi').count(),
        'risiko_sedang':   HealthRecord.query.filter_by(prediksi_risiko='Sedang').count(),
        'risiko_rendah':   HealthRecord.query.filter_by(prediksi_risiko='Rendah').count(),
        'total_nakes':     HealthWorker.query.count(),
        'nakes_pending':   HealthWorker.query.filter_by(is_verified=False).count(),
        'total_rujukan':   Referral.query.count(),
        'rujukan_aktif':   Referral.query.filter_by(status='Aktif').count(),
    }

    return render_template(
        'admin_dash.html',
        patients      = patients,
        records       = records,
        nakes_list    = nakes_list,
        all_schedules = all_schedules,
        all_referrals = all_referrals,
        stats         = stats,
    )


# ══════════════════════════════════════════
#  API: statistik sistem (JSON)
# ══════════════════════════════════════════
@admin_bp.route('/api/admin/stats')
@login_required
def api_stats():
    if session.get('user_type') != 'admin':
        return jsonify({'error': 'forbidden'}), 403

    return jsonify({
        'total_pasien':  Patient.query.count(),
        'total_keluhan': HealthRecord.query.count(),
        'risiko_tinggi': HealthRecord.query.filter_by(prediksi_risiko='Tinggi').count(),
        'risiko_sedang': HealthRecord.query.filter_by(prediksi_risiko='Sedang').count(),
        'risiko_rendah': HealthRecord.query.filter_by(prediksi_risiko='Rendah').count(),
        'total_nakes':   HealthWorker.query.count(),
        'nakes_pending': HealthWorker.query.filter_by(is_verified=False).count(),
        'total_rujukan': Referral.query.count(),
        'rujukan_aktif': Referral.query.filter_by(status='Aktif').count(),
    })


# ══════════════════════════════════════════
#  API: export pasien (JSON) — bisa diperluas ke CSV
# ══════════════════════════════════════════
@admin_bp.route('/api/admin/patients')
@login_required
def api_patients():
    if session.get('user_type') != 'admin':
        return jsonify({'error': 'forbidden'}), 403

    patients = Patient.query.order_by(Patient.created_at.desc()).all()
    data = [
        {
            'id':         p.id,
            'nama':       p.nama,
            'email':      p.email,
            'nik':        p.nik,
            'no_telp':    p.no_telp,
            'created_at': p.created_at.strftime('%Y-%m-%d %H:%M'),
            'total_laporan': len(p.health_records),
            'risiko_terkini': (
                p.health_records[-1].prediksi_risiko
                if p.health_records else None
            ),
        }
        for p in patients
    ]
    return jsonify(data)


# ══════════════════════════════════════════
#  API: export rujukan (JSON)
# ══════════════════════════════════════════
@admin_bp.route('/api/admin/referrals')
@login_required
def api_referrals():
    if session.get('user_type') != 'admin':
        return jsonify({'error': 'forbidden'}), 403

    referrals = Referral.query.order_by(Referral.created_at.desc()).all()
    data = [
        {
            'id':              r.id,
            'no_rujukan':      r.no_rujukan,
            'patient':         r.patient.nama,
            'doctor':          f"{r.health_worker.gelar} {r.health_worker.nama}" if r.health_worker else 'Admin',
            'diagnosa':        r.diagnosa_utama,
            'kode_icd':        r.kode_icd,
            'keparahan':       r.tingkat_keparahan,
            'rs_tujuan':       r.nama_rs_tujuan,
            'poli':            r.poli_tujuan,
            'kota':            r.kota_rs,
            'tgl_rujukan':     str(r.tgl_rujukan),
            'tgl_berlaku':     str(r.tgl_berlaku_sampai) if r.tgl_berlaku_sampai else None,
            'status':          r.status,
        }
        for r in referrals
    ]
    return jsonify(data)
