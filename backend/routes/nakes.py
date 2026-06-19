import uuid
from datetime import datetime, date, timedelta
from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from flask_login import login_required, current_user
from ..models import db, Patient, DrugSchedule, Referral

nakes_bp = Blueprint('nakes', __name__)


def _generate_no_rujukan() -> str:
    """Generate nomor rujukan unik: RJK-YYYYMMDD-XXXX"""
    prefix  = f"RJK-{datetime.now().strftime('%Y%m%d')}"
    suffix  = uuid.uuid4().hex[:6].upper()
    return f"{prefix}-{suffix}"


# ══════════════════════════════════════════
#  NAKES DASHBOARD
# ══════════════════════════════════════════
@nakes_bp.route('/nakes/dashboard', methods=['GET', 'POST'])
@login_required
def nakes_dash():
    if session.get('user_type') != 'health_worker':
        return redirect(url_for('auth.index'))

    patients  = Patient.query.order_by(Patient.nama).all()
    schedules = (
        DrugSchedule.query
        .filter_by(created_by_hw=current_user.id)
        .order_by(DrugSchedule.created_at.desc())
        .all()
    )
    referrals = (
        Referral.query
        .filter_by(doctor_id=current_user.id)
        .order_by(Referral.created_at.desc())
        .all()
    )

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
                created_by_hw   = current_user.id,
                nama_obat       = nama_obat,
                dosis           = dosis,
                waktu_minum     = waktu,
                tanggal_mulai   = datetime.strptime(tgl_mulai, '%Y-%m-%d').date() if tgl_mulai else date.today(),
                tanggal_selesai = datetime.strptime(tgl_selesai, '%Y-%m-%d').date() if tgl_selesai else None,
                catatan         = catatan,
            )
            db.session.add(schedule)
            db.session.commit()
            flash('Jadwal obat berhasil ditambahkan untuk pasien.', 'success')
            return redirect(url_for('nakes.nakes_dash'))

        # ── Buat surat rujukan BPJS ──
        elif action == 'add_referral':
            patient_id        = request.form.get('patient_id')
            tgl_rujukan_raw   = request.form.get('tgl_rujukan', '')
            tgl_rujukan       = datetime.strptime(tgl_rujukan_raw, '%Y-%m-%d').date() if tgl_rujukan_raw else date.today()
            tgl_berlaku       = tgl_rujukan + timedelta(days=30)  # berlaku 30 hari

            referral = Referral(
                patient_id            = int(patient_id),
                doctor_id             = current_user.id,
                no_rujukan            = _generate_no_rujukan(),
                tgl_rujukan           = tgl_rujukan,
                tgl_berlaku_sampai    = tgl_berlaku,
                no_bpjs_pasien        = request.form.get('no_bpjs_pasien', '').strip() or None,
                jenis_peserta         = request.form.get('jenis_peserta', '').strip() or None,
                diagnosa_utama        = request.form.get('diagnosa_utama', '').strip(),
                kode_icd              = request.form.get('kode_icd', '').strip() or None,
                tingkat_keparahan     = request.form.get('tingkat_keparahan', 'Sedang'),
                alasan_rujukan        = request.form.get('alasan_rujukan', '').strip(),
                nama_rs_tujuan        = request.form.get('nama_rs_tujuan', '').strip(),
                poli_tujuan           = request.form.get('poli_tujuan', '').strip(),
                kota_rs               = request.form.get('kota_rs', '').strip(),
                catatan_dokter        = request.form.get('catatan_dokter', '').strip() or None,
                status                = 'Aktif',
            )
            db.session.add(referral)
            db.session.commit()
            flash(f'Surat rujukan {referral.no_rujukan} berhasil dibuat.', 'success')
            return redirect(url_for('nakes.nakes_dash'))

        # ── Update status rujukan ──
        elif action == 'update_referral_status':
            referral_id = request.form.get('referral_id')
            new_status  = request.form.get('status')
            referral = Referral.query.get(int(referral_id))
            if referral and referral.doctor_id == current_user.id:
                referral.status = new_status
                db.session.commit()
                flash('Status rujukan diperbarui.', 'success')
            return redirect(url_for('nakes.nakes_dash'))

    return render_template(
        'nakes_dash.html',
        hw        = current_user,
        patients  = patients,
        schedules = schedules,
        referrals = referrals,
    )


# ══════════════════════════════════════════
#  API: ringkasan kepatuhan pasien (JSON)
# ══════════════════════════════════════════
@nakes_bp.route('/api/nakes/compliance/<int:patient_id>')
@login_required
def api_patient_compliance(patient_id):
    if session.get('user_type') != 'health_worker':
        from flask import jsonify
        return __import__('flask').jsonify({'error': 'forbidden'}), 403

    from flask import jsonify
    from ..models import DrugConsumptionLog

    schedules = DrugSchedule.query.filter_by(
        patient_id    = patient_id,
        created_by_hw = current_user.id,
    ).all()

    result = []
    for s in schedules:
        total_days    = len(s.logs)
        consumed_days = sum(1 for l in s.logs if l.is_consumed)
        result.append({
            'schedule_id':    s.id,
            'nama_obat':      s.nama_obat,
            'dosis':          s.dosis,
            'waktu_minum':    s.waktu_minum,
            'tanggal_mulai':  str(s.tanggal_mulai),
            'tanggal_selesai':str(s.tanggal_selesai) if s.tanggal_selesai else None,
            'total_logs':     total_days,
            'consumed':       consumed_days,
            'compliance_pct': round(consumed_days / total_days * 100, 1) if total_days > 0 else 0,
        })
    return jsonify(result)
