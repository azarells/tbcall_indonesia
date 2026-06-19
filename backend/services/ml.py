"""
services/ml.py
──────────────
Layanan prediksi risiko TBC menggunakan rule-based scoring
(sebagai fallback / demo). Untuk produksi, ganti fungsi
predict_risiko() dengan model XGBoost yang sudah di-train.
"""

from __future__ import annotations


# ══════════════════════════════════════════
#  PREDIKSI RISIKO  (rule-based / placeholder XGBoost)
# ══════════════════════════════════════════

# Keyword gejala yang menaikkan skor risiko
_KELUHAN_KEYWORDS = {
    'batuk': 2,
    'berdarah': 3,
    'demam': 1,
    'nyeri': 1,
    'sesak': 2,
    'keringat': 1,
    'lemas': 1,
    'penurunan berat badan': 2,
    'nafsu makan': 1,
}

_RIWAYAT_KEYWORDS = {
    'tb': 3,
    'tuberkulosis': 3,
    'hiv': 2,
    'diabetes': 1,
    'dm': 1,
    'mdr': 3,
    'ltfu': 2,
    'putus obat': 3,
    'kontak': 2,
}


def predict_risiko(usia: str, keluhan: str, riwayat: str) -> str:
    """
    Hitung skor risiko berdasarkan usia, keluhan, dan riwayat kesehatan.

    Returns:
        'Tinggi' | 'Sedang' | 'Rendah'

    Untuk integrasi model XGBoost nyata, ganti isi fungsi ini dengan:
        import pickle, numpy as np
        model = pickle.load(open('model_xgb.pkl','rb'))
        features = np.array([[int(usia), ...]])
        proba = model.predict_proba(features)[0][1]
        if proba >= 0.65: return 'Tinggi'
        if proba >= 0.35: return 'Sedang'
        return 'Rendah'
    """
    score = 0

    # Faktor usia
    try:
        age = int(usia)
        if age > 60:
            score += 3
        elif age > 50:
            score += 2
        elif age < 5:
            score += 2   # anak kecil rentan
    except (ValueError, TypeError):
        pass

    # Faktor keluhan
    keluhan_lower = (keluhan or '').lower()
    for keyword, weight in _KELUHAN_KEYWORDS.items():
        if keyword in keluhan_lower:
            score += weight

    # Faktor riwayat
    riwayat_lower = (riwayat or '').lower()
    for keyword, weight in _RIWAYAT_KEYWORDS.items():
        if keyword in riwayat_lower:
            score += weight

    if score >= 6:
        return 'Tinggi'
    if score >= 3:
        return 'Sedang'
    return 'Rendah'


def get_shap_values(usia: str, keluhan: str, riwayat: str) -> dict:
    """
    Kembalikan kontribusi SHAP tiap fitur sebagai proporsi (0–1).
    Placeholder — pada produksi ini berasal dari shap.TreeExplainer.
    """
    keluhan_score  = sum(w for k, w in _KELUHAN_KEYWORDS.items() if k in (keluhan or '').lower())
    riwayat_score  = sum(w for k, w in _RIWAYAT_KEYWORDS.items() if k in (riwayat or '').lower())
    try:
        usia_score = 3 if int(usia) > 60 else (2 if int(usia) > 50 else 0)
    except (ValueError, TypeError):
        usia_score = 0

    total = keluhan_score + riwayat_score + usia_score or 1   # hindari division by zero
    return {
        'keluhan': round(keluhan_score / total, 2),
        'riwayat': round(riwayat_score / total, 2),
        'usia':    round(usia_score    / total, 2),
    }


# ══════════════════════════════════════════
#  REKOMENDASI KLINIK
# ══════════════════════════════════════════

_KLINIK_DATABASE = [
    {
        "nama":    "RSUP Dr. Kariadi Semarang",
        "alamat":  "Jl. Dr. Sutomo No.16, Semarang",
        "telp":    "(024) 8413473",
        "jarak":   "2.1 km",
        "tipe":    "RS Pemerintah",
        "poli":    "Poli Paru",
    },
    {
        "nama":    "RS Tugurejo Semarang",
        "alamat":  "Jl. Walisongo No.137, Semarang",
        "telp":    "(024) 7605378",
        "jarak":   "4.3 km",
        "tipe":    "RS Pemerintah",
        "poli":    "Poli Penyakit Dalam",
    },
    {
        "nama":    "Puskesmas Semarang Tengah",
        "alamat":  "Jl. Pemuda No.45, Semarang",
        "telp":    "(024) 3546701",
        "jarak":   "1.8 km",
        "tipe":    "Puskesmas",
        "poli":    "Poli Umum / TB",
    },
    {
        "nama":    "RS Roemani Muhammadiyah",
        "alamat":  "Jl. Wonodri No.22, Semarang",
        "telp":    "(024) 8444623",
        "jarak":   "3.5 km",
        "tipe":    "RS Swasta",
        "poli":    "Poli Paru",
    },
    {
        "nama":    "RSUD Kota Semarang",
        "alamat":  "Jl. Fatmawati No.1, Semarang",
        "telp":    "(024) 7464871",
        "jarak":   "5.2 km",
        "tipe":    "RS Pemerintah",
        "poli":    "Poli Paru / TB-MDR",
    },
]


def get_klinik_rekomendasi(risiko: str = 'Sedang', limit: int = 3) -> list[dict]:
    """
    Kembalikan daftar klinik yang direkomendasikan.
    Pada produksi, filter berdasarkan geolokasi pasien menggunakan
    Google Maps Distance Matrix API atau Haversine formula.

    Args:
        risiko: 'Tinggi' | 'Sedang' | 'Rendah'
        limit:  jumlah klinik yang dikembalikan
    """
    # Untuk risiko tinggi, prioritaskan RS (bukan puskesmas)
    if risiko == 'Tinggi':
        sorted_klinik = sorted(
            _KLINIK_DATABASE,
            key=lambda k: (0 if 'RS' in k['tipe'] else 1, float(k['jarak'].split()[0]))
        )
    else:
        sorted_klinik = sorted(
            _KLINIK_DATABASE,
            key=lambda k: float(k['jarak'].split()[0])
        )

    return sorted_klinik[:limit]
