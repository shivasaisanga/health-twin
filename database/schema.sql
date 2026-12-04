-- PostgreSQL (Neon) schema. The app runs this automatically on start (db.init_db()).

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
