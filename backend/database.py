# backend/database.py
from sqlalchemy import create_engine, Column, Integer, String, Boolean, DateTime, ForeignKey, Date, Text, Numeric, text, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from sqlalchemy.sql import func
from datetime import datetime
import os
from dotenv import load_dotenv

load_dotenv()

# Database URL from environment
DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    raise ValueError("❌ DATABASE_URL not set in .env file!")

print(f"🔗 Connecting to Supabase database...")

# Create engine with connection pooling for Supabase
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# Base class for models
Base = declarative_base()

# ==================== USER MODEL ====================

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255))
    role = Column(String(50), nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    sessions = relationship("Session", back_populates="user", cascade="all, delete-orphan")

# ==================== SESSION MODEL ====================

class Session(Base):
    __tablename__ = "sessions"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer, ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    token_jti = Column(String(255), unique=True, index=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    
    # Relationship to user
    user = relationship("User", back_populates="sessions")

# AgentSession + ConversationMessage models were removed in Migration Step 8.
# ADK's DatabaseSessionService now owns agent session/event persistence
# (see adk_agents/session.py); do not re-add these tables.

# ==================== PATIENT MODEL ====================

class Patient(Base):
    __tablename__ = "patients"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    mrn = Column(String(50), unique=True, nullable=False, index=True)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    date_of_birth = Column(Date)
    gender = Column(String(20))
    blood_type = Column(String(5))
    height_cm = Column(Numeric(5, 2))
    weight_kg = Column(Numeric(5, 2))
    bsa = Column(Numeric(4, 2))
    phone = Column(String(20))
    email = Column(String(255))
    emergency_contact_name = Column(String(255))
    emergency_contact_phone = Column(String(20))
    insurance_provider = Column(String(255))
    insurance_policy_number = Column(String(100))
    primary_physician = Column(String(255))
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    created_by = Column(Integer, ForeignKey('users.id'))
    
    # Relationships
    medical_history = relationship("PatientMedicalHistory", back_populates="patient")
    vital_signs = relationship("PatientVitalsHistory", back_populates="patient")
    medications = relationship("PatientMedication", back_populates="patient")
    imaging_studies = relationship("PatientImaging", back_populates="patient")
    lab_results = relationship("PatientLabResult", back_populates="patient")

# ==================== PATIENT MEDICAL HISTORY MODEL ====================

class PatientMedicalHistory(Base):
    __tablename__ = "patient_medical_history"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    patient_id = Column(Integer, ForeignKey('patients.id', ondelete='CASCADE'), nullable=False, index=True)
    condition_type = Column(String(50), nullable=False)
    condition_name = Column(String(255), nullable=False)
    icd10_code = Column(String(20))
    onset_date = Column(Date)
    resolution_date = Column(Date)
    severity = Column(String(20))
    status = Column(String(20), default='active')
    notes = Column(Text)
    verified_by = Column(Integer, ForeignKey('users.id'))
    verified_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    
    # Relationship
    patient = relationship("Patient", back_populates="medical_history")

# ==================== PATIENT VITALS HISTORY MODEL ====================

class PatientVitalsHistory(Base):
    __tablename__ = "patient_vitals_history"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    patient_id = Column(Integer, ForeignKey('patients.id', ondelete='CASCADE'), nullable=False, index=True)
    recorded_at = Column(DateTime(timezone=True), nullable=False)
    heart_rate = Column(Integer)
    systolic_bp = Column(Integer)
    diastolic_bp = Column(Integer)
    map = Column(Integer)
    respiratory_rate = Column(Integer)
    temperature_celsius = Column(Numeric(4, 1))
    spo2 = Column(Integer)
    fio2 = Column(Integer)
    central_venous_pressure = Column(Integer)
    pulmonary_artery_systolic = Column(Integer)
    pulmonary_artery_diastolic = Column(Integer)
    cardiac_output = Column(Numeric(4, 2))
    cardiac_index = Column(Numeric(4, 2))
    svr = Column(Integer)
    urine_output_ml = Column(Integer)
    context = Column(String(50))
    notes = Column(Text)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    recorded_by = Column(Integer, ForeignKey('users.id'))
    
    # Relationship
    patient = relationship("Patient", back_populates="vital_signs")

# ==================== PATIENT MEDICATION MODEL ====================

class PatientMedication(Base):
    __tablename__ = "patient_medications"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    patient_id = Column(Integer, ForeignKey('patients.id', ondelete='CASCADE'), nullable=False, index=True)
    medication_name = Column(String(255), nullable=False)
    generic_name = Column(String(255))
    ndc_code = Column(String(20))
    dose = Column(String(100))
    dose_unit = Column(String(50))
    route = Column(String(50))
    frequency = Column(String(100))
    start_date = Column(Date)
    end_date = Column(Date)
    prescribing_physician = Column(String(255))
    indication = Column(String(255))
    status = Column(String(20), default='active')
    is_preoperative_hold = Column(Boolean, default=False)
    hold_days_before_surgery = Column(Integer)
    notes = Column(Text)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    updated_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    prescribed_by = Column(Integer, ForeignKey('users.id'))
    
    # Relationship
    patient = relationship("Patient", back_populates="medications")

# ==================== PATIENT IMAGING MODEL ====================

class PatientImaging(Base):
    __tablename__ = "patient_imaging"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    patient_id = Column(Integer, ForeignKey('patients.id', ondelete='CASCADE'), nullable=False, index=True)
    study_date = Column(DateTime(timezone=True), nullable=False)
    study_type = Column(String(50), nullable=False)
    study_name = Column(String(255))
    accession_number = Column(String(100))
    performing_facility = Column(String(255))
    interpreting_physician = Column(String(255))
    findings = Column(Text)
    impression = Column(Text)
    ejection_fraction = Column(Numeric(4, 1))
    lv_end_diastolic_diameter = Column(Numeric(4, 1))
    lv_end_systolic_diameter = Column(Numeric(4, 1))
    aortic_valve_area = Column(Numeric(4, 2))
    mitral_valve_area = Column(Numeric(4, 2))
    pulmonary_artery_pressure = Column(Integer)
    report_url = Column(Text)
    dicom_study_uid = Column(String(255))
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    recorded_by = Column(Integer, ForeignKey('users.id'))
    
    # Relationship
    patient = relationship("Patient", back_populates="imaging_studies")

# ==================== PATIENT LAB RESULTS MODEL ====================

class PatientLabResult(Base):
    __tablename__ = "patient_lab_results"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    patient_id = Column(Integer, ForeignKey('patients.id', ondelete='CASCADE'), nullable=False, index=True)
    test_date = Column(DateTime(timezone=True), nullable=False)
    test_category = Column(String(50))
    test_name = Column(String(255), nullable=False)
    loinc_code = Column(String(20))
    result_value = Column(String(100), nullable=False)
    result_unit = Column(String(50))
    reference_range = Column(String(100))
    is_abnormal = Column(Boolean, default=False)
    abnormal_flag = Column(String(10))
    notes = Column(Text)
    created_at = Column(DateTime(timezone=True), default=datetime.utcnow)
    ordered_by = Column(Integer, ForeignKey('users.id'))
    
    # Relationship
    patient = relationship("Patient", back_populates="lab_results")

# ==================== DATABASE FUNCTIONS ====================

def get_db():
    """Dependency to get database session"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def test_connection():
    """Test database connection"""
    try:
        db = SessionLocal()
        result = db.execute(text("SELECT 1"))
        db.close()
        return True
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        return False

def init_db():
    """Initialize database connection"""
    if test_connection():
        print("✅ Database connected successfully!")
        print(f"✅ Connected to Supabase (postgres database)")
    else:
        print("❌ Database connection failed!")
        print("💡 Check your .env file and Supabase password")

def create_tables():
    """Create all tables in the database"""
    try:
        Base.metadata.create_all(bind=engine)
        print("✅ Database tables created successfully!")
    except Exception as e:
        print(f"❌ Error creating tables: {e}")