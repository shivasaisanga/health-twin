"""
db.py
------
Database layer with two back-ends behind one API:

  * PostgreSQL (Neon)  -> used automatically when DATABASE_URL is set
  * SQLite             -> local fallback when DATABASE_URL is not set

Every query in this file is written with "?" placeholders; they are converted
to "%s" on the fly for PostgreSQL, so the rest of the app never needs to care
which database is running.
"""

import os
import sqlite3
from datetime import datetime, date

DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
USE_PG = DATABASE_URL.startswith(("postgres://", "postgresql://"))

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "health_twin.db")

if USE_PG:
    import psycopg2
    import psycopg2.extras


# ---------------------------------------------------------------------
# Connection plumbing
# ---------------------------------------------------------------------
def get_connection():
    if USE_PG:
        conn = psycopg2.connect(DATABASE_URL, connect_timeout=15)
        return conn
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _cursor(conn):
    if USE_PG:
        return conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    return conn.cursor()


def _sql(sql):
    return sql.replace("?", "%s") if USE_PG else sql


def _clean(row):
    """Row -> plain dict. Timestamps become 'YYYY-MM-DD HH:MM:SS' strings and
    binary columns become bytes, so templates behave the same on both back-ends."""
    if row is None:
        return None
    out = dict(row)
    for k, v in out.items():
        if isinstance(v, datetime):
            out[k] = v.strftime("%Y-%m-%d %H:%M:%S")
        elif isinstance(v, date):
            out[k] = v.strftime("%Y-%m-%d")
        elif isinstance(v, memoryview):
            out[k] = bytes(v)
    return out


def _fetch_one(sql, params=()):
    conn = get_connection()
    try:
        cur = _cursor(conn)
        cur.execute(_sql(sql), params)
        return _clean(cur.fetchone())
    finally:
        conn.close()


def _fetch_all(sql, params=()):
    conn = get_connection()
    try:
        cur = _cursor(conn)
        cur.execute(_sql(sql), params)
        return [_clean(r) for r in cur.fetchall()]
    finally:
        conn.close()


def _execute(sql, params=(), returning_id=False):
    """Run a write. With returning_id=True, returns the new row's id."""
    conn = get_connection()
    try:
        cur = _cursor(conn)
        if returning_id and USE_PG:
            cur.execute(_sql(sql) + " RETURNING id", params)
            new_id = cur.fetchone()["id"]
        else:
            cur.execute(_sql(sql), params)
            new_id = cur.lastrowid if not USE_PG else None
        conn.commit()
        return new_id
    finally:
        conn.close()


# ---------------------------------------------------------------------
# Schema
# ---------------------------------------------------------------------
_SCHEMA_SQLITE = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    age INTEGER,
    gender TEXT,
    role TEXT NOT NULL DEFAULT 'patient',
    is_verified INTEGER NOT NULL DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS health_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    bmi REAL, systolic_bp REAL, diastolic_bp REAL, glucose REAL,
    sleep_hours REAL, activity_min_per_week REAL,
    smoking INTEGER, alcohol INTEGER, family_history INTEGER,
    water_intake_l REAL, diet_quality INTEGER, stress_level INTEGER,
    health_score REAL, metabolic_score REAL, cardio_score REAL,
    sleep_score REAL, activity_score REAL,
    diabetes_risk REAL, hypertension_risk REAL, heart_risk REAL,
    recorded_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS otp_codes (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL, otp_code TEXT NOT NULL,
    purpose TEXT NOT NULL DEFAULT 'register',
    expires_at TEXT NOT NULL, used INTEGER NOT NULL DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS chat_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL, message TEXT, response TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS login_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    method TEXT NOT NULL DEFAULT 'password',
    logged_in_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS health_goals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    target_health_score REAL NOT NULL, baseline_health_score REAL NOT NULL,
    target_date TEXT NOT NULL,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS appointments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    patient_id INTEGER NOT NULL, doctor_id INTEGER NOT NULL,
    requested_time TEXT NOT NULL, notes TEXT,
    status TEXT NOT NULL DEFAULT 'pending',
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (patient_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (doctor_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE TABLE IF NOT EXISTS patient_profiles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL UNIQUE,
    phone TEXT, date_of_birth TEXT, blood_group TEXT,
    height_cm REAL, weight_kg REAL,
    address TEXT, city TEXT,
    emergency_name TEXT, emergency_phone TEXT,
    allergies TEXT, conditions TEXT, medications TEXT,
    photo BLOB, photo_mime TEXT,
    photo_consent INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_health_records_user ON health_records(user_id, recorded_at);
CREATE INDEX IF NOT EXISTS idx_otp_email ON otp_codes(email, purpose);
"""

_SCHEMA_PG = """
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    email VARCHAR(150) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    age INTEGER,
    gender VARCHAR(20),
    role VARCHAR(20) NOT NULL DEFAULT 'patient',
    is_verified SMALLINT NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS health_records (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    bmi DOUBLE PRECISION, systolic_bp DOUBLE PRECISION, diastolic_bp DOUBLE PRECISION,
    glucose DOUBLE PRECISION, sleep_hours DOUBLE PRECISION, activity_min_per_week DOUBLE PRECISION,
    smoking SMALLINT, alcohol SMALLINT, family_history SMALLINT,
    water_intake_l DOUBLE PRECISION, diet_quality INTEGER, stress_level INTEGER,
    health_score DOUBLE PRECISION, metabolic_score DOUBLE PRECISION, cardio_score DOUBLE PRECISION,
    sleep_score DOUBLE PRECISION, activity_score DOUBLE PRECISION,
    diabetes_risk DOUBLE PRECISION, hypertension_risk DOUBLE PRECISION, heart_risk DOUBLE PRECISION,
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS otp_codes (
    id SERIAL PRIMARY KEY,
    email VARCHAR(150) NOT NULL, otp_code VARCHAR(10) NOT NULL,
    purpose VARCHAR(30) NOT NULL DEFAULT 'register',
    expires_at TIMESTAMP NOT NULL, used SMALLINT NOT NULL DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS chat_logs (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    message TEXT, response TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS login_logs (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    method VARCHAR(20) NOT NULL DEFAULT 'password',
    logged_in_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS health_goals (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    target_health_score DOUBLE PRECISION NOT NULL,
    baseline_health_score DOUBLE PRECISION NOT NULL,
    target_date DATE NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS appointments (
    id SERIAL PRIMARY KEY,
    patient_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    doctor_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    requested_time VARCHAR(100) NOT NULL, notes TEXT,
    status VARCHAR(20) NOT NULL DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS patient_profiles (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    phone VARCHAR(30), date_of_birth VARCHAR(20), blood_group VARCHAR(5),
    height_cm DOUBLE PRECISION, weight_kg DOUBLE PRECISION,
    address TEXT, city VARCHAR(100),
    emergency_name VARCHAR(120), emergency_phone VARCHAR(30),
    allergies TEXT, conditions TEXT, medications TEXT,
    photo BYTEA, photo_mime VARCHAR(40),
    photo_consent SMALLINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_health_records_user ON health_records(user_id, recorded_at);
CREATE INDEX IF NOT EXISTS idx_otp_email ON otp_codes(email, purpose);
"""


def init_db():
    conn = get_connection()
    try:
        cur = conn.cursor()
        if USE_PG:
            cur.execute(_SCHEMA_PG)
        else:
            cur.executescript(_SCHEMA_SQLITE)
        conn.commit()
    finally:
        conn.close()


# ---------------------------------------------------------------------
# Users
# ---------------------------------------------------------------------
def create_user(name, email, password_hash, age, gender, role="patient", is_verified=0):
    return _execute(
        "INSERT INTO users (name, email, password_hash, age, gender, role, is_verified) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (name, email, password_hash, age, gender, role, is_verified),
        returning_id=True,
    )


def get_user_by_email(email):
    return _fetch_one("SELECT * FROM users WHERE email = ?", (email,))


def get_user_by_id(user_id):
    return _fetch_one("SELECT * FROM users WHERE id = ?", (user_id,))


def mark_user_verified(email):
    _execute("UPDATE users SET is_verified = 1 WHERE email = ?", (email,))


def update_password(email, password_hash):
    _execute("UPDATE users SET password_hash = ? WHERE email = ?", (password_hash, email))


def get_all_users():
    return _fetch_all(
        "SELECT id, name, email, age, gender, role, is_verified, created_at "
        "FROM users ORDER BY created_at DESC"
    )


def get_users_by_role(role):
    return _fetch_all(
        "SELECT id, name, email, age, gender, created_at FROM users "
        "WHERE role = ? ORDER BY created_at DESC", (role,)
    )


def delete_user(user_id):
    _execute("DELETE FROM users WHERE id = ?", (user_id,))


# ---------------------------------------------------------------------
# OTP
# ---------------------------------------------------------------------
def create_otp(email, otp_code, purpose, expires_at):
    # invalidate older unused OTPs for this email/purpose, then add the new one
    _execute("UPDATE otp_codes SET used = 1 WHERE email = ? AND purpose = ? AND used = 0",
             (email, purpose))
    _execute("INSERT INTO otp_codes (email, otp_code, purpose, expires_at) VALUES (?, ?, ?, ?)",
             (email, otp_code, purpose, expires_at))


def get_valid_otp(email, otp_code, purpose):
    return _fetch_one(
        "SELECT * FROM otp_codes WHERE email = ? AND otp_code = ? AND purpose = ? "
        "AND used = 0 ORDER BY created_at DESC, id DESC LIMIT 1",
        (email, otp_code, purpose),
    )


def mark_otp_used(otp_id):
    _execute("UPDATE otp_codes SET used = 1 WHERE id = ?", (otp_id,))


def get_latest_otp_for_email(email, purpose):
    return _fetch_one(
        "SELECT * FROM otp_codes WHERE email = ? AND purpose = ? AND used = 0 "
        "ORDER BY created_at DESC, id DESC LIMIT 1", (email, purpose)
    )


# ---------------------------------------------------------------------
# Health records
# ---------------------------------------------------------------------
def add_health_record(user_id, data, scores, risks):
    return _execute("""
        INSERT INTO health_records (
            user_id, bmi, systolic_bp, diastolic_bp, glucose, sleep_hours,
            activity_min_per_week, smoking, alcohol, family_history,
            water_intake_l, diet_quality, stress_level,
            health_score, metabolic_score, cardio_score, sleep_score, activity_score,
            diabetes_risk, hypertension_risk, heart_risk
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        user_id, data["bmi"], data["systolic_bp"], data["diastolic_bp"], data["glucose"],
        data["sleep_hours"], data["activity_min_per_week"], data["smoking"], data["alcohol"],
        data["family_history"], data["water_intake_l"], data["diet_quality"], data["stress_level"],
        scores["health_score"], scores["metabolic_score"], scores["cardio_score"],
        scores["sleep_score"], scores["activity_score"],
        risks["diabetes_risk"], risks["hypertension_risk"], risks["heart_risk"],
    ), returning_id=True)


def get_latest_record(user_id):
    return _fetch_one(
        "SELECT * FROM health_records WHERE user_id = ? "
        "ORDER BY recorded_at DESC, id DESC LIMIT 1", (user_id,)
    )


def get_history(user_id, limit=30):
    return _fetch_all(
        "SELECT * FROM health_records WHERE user_id = ? "
        "ORDER BY recorded_at ASC, id ASC LIMIT ?", (user_id, limit)
    )


# ---------------------------------------------------------------------
# Chat / login logs
# ---------------------------------------------------------------------
def log_chat(user_id, message, response):
    _execute("INSERT INTO chat_logs (user_id, message, response) VALUES (?, ?, ?)",
             (user_id, message, response))


def log_login(user_id, method="password"):
    _execute("INSERT INTO login_logs (user_id, method) VALUES (?, ?)", (user_id, method))


def get_recent_logins(user_id, limit=5):
    return _fetch_all(
        "SELECT * FROM login_logs WHERE user_id = ? ORDER BY logged_in_at DESC, id DESC LIMIT ?",
        (user_id, limit),
    )


# ---------------------------------------------------------------------
# Goals
# ---------------------------------------------------------------------
def create_goal(user_id, target_health_score, baseline_health_score, target_date):
    _execute(
        "INSERT INTO health_goals (user_id, target_health_score, baseline_health_score, target_date) "
        "VALUES (?, ?, ?, ?)",
        (user_id, target_health_score, baseline_health_score, target_date),
    )


def get_latest_goal(user_id):
    return _fetch_one(
        "SELECT * FROM health_goals WHERE user_id = ? ORDER BY created_at DESC, id DESC LIMIT 1",
        (user_id,),
    )


# ---------------------------------------------------------------------
# Appointments
# ---------------------------------------------------------------------
def create_appointment(patient_id, doctor_id, requested_time, notes):
    return _execute(
        "INSERT INTO appointments (patient_id, doctor_id, requested_time, notes) VALUES (?, ?, ?, ?)",
        (patient_id, doctor_id, requested_time, notes), returning_id=True,
    )


def get_appointments_for_patient(patient_id):
    return _fetch_all("""
        SELECT a.*, u.name AS doctor_name FROM appointments a
        JOIN users u ON u.id = a.doctor_id
        WHERE a.patient_id = ? ORDER BY a.created_at DESC
    """, (patient_id,))


def get_appointments_for_doctor(doctor_id):
    return _fetch_all("""
        SELECT a.*, u.name AS patient_name FROM appointments a
        JOIN users u ON u.id = a.patient_id
        WHERE a.doctor_id = ? ORDER BY a.created_at DESC
    """, (doctor_id,))


def update_appointment_status(appointment_id, status):
    _execute("UPDATE appointments SET status = ? WHERE id = ?", (status, appointment_id))


# ---------------------------------------------------------------------
# Patient profile (details + face photo)
# ---------------------------------------------------------------------
_PROFILE_TEXT_FIELDS = [
    "phone", "date_of_birth", "blood_group", "height_cm", "weight_kg", "address", "city",
    "emergency_name", "emergency_phone", "allergies", "conditions", "medications",
]


def get_profile(user_id, with_photo=False):
    """Profile row without the (large) photo bytes unless asked for.
    The returned dict always has a boolean 'has_photo'."""
    cols = ", ".join(_PROFILE_TEXT_FIELDS + ["photo_consent", "photo_mime", "updated_at",
                                              "(photo IS NOT NULL) AS has_photo"])
    if with_photo:
        cols += ", photo"
    row = _fetch_one(f"SELECT user_id, {cols} FROM patient_profiles WHERE user_id = ?", (user_id,))
    if row is not None:
        row["has_photo"] = bool(row["has_photo"])
    return row


def get_profile_photo(user_id):
    row = _fetch_one("SELECT photo, photo_mime FROM patient_profiles WHERE user_id = ? "
                     "AND photo IS NOT NULL", (user_id,))
    return (row["photo"], row["photo_mime"] or "image/jpeg") if row else (None, None)


def save_profile(user_id, fields, photo_bytes=None, photo_mime=None, photo_consent=None,
                 remove_photo=False):
    """Insert or update the profile. 'fields' is a dict of the text fields.
    The photo is only touched when photo_bytes is given or remove_photo is True."""
    values = [fields.get(k) for k in _PROFILE_TEXT_FIELDS]
    exists = _fetch_one("SELECT id FROM patient_profiles WHERE user_id = ?", (user_id,))
    now_expr = "CURRENT_TIMESTAMP"

    if not exists:
        _execute(
            f"INSERT INTO patient_profiles (user_id, {', '.join(_PROFILE_TEXT_FIELDS)}, "
            f"photo_consent, updated_at) VALUES (?, {', '.join('?' for _ in _PROFILE_TEXT_FIELDS)}, ?, {now_expr})",
            (user_id, *values, 1 if photo_consent else 0),
        )
    else:
        sets = ", ".join(f"{k} = ?" for k in _PROFILE_TEXT_FIELDS)
        _execute(
            f"UPDATE patient_profiles SET {sets}, photo_consent = ?, updated_at = {now_expr} "
            f"WHERE user_id = ?",
            (*values, 1 if photo_consent else 0, user_id),
        )

    if photo_bytes is not None:
        blob = psycopg2.Binary(photo_bytes) if USE_PG else photo_bytes
        _execute("UPDATE patient_profiles SET photo = ?, photo_mime = ? WHERE user_id = ?",
                 (blob, photo_mime or "image/jpeg", user_id))
    elif remove_photo:
        _execute("UPDATE patient_profiles SET photo = NULL, photo_mime = NULL WHERE user_id = ?",
                 (user_id,))
