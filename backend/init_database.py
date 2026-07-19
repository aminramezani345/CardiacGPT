# backend/init_database.py
"""
Database initialization script - Updated for database.py models
Creates tables and optionally adds sample data for testing
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from datetime import datetime, date
import os
from dotenv import load_dotenv
from passlib.context import CryptContext

# Import models from database.py
from database import (
    Base, 
    User, 
    Patient, 
    PatientMedicalHistory, 
    PatientVitalsHistory, 
    PatientMedication, 
    PatientImaging, 
    PatientLabResult,
    engine
)

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

def get_password_hash(password: str) -> str:
    """Hash password"""
    return pwd_context.hash(password)

# Load environment variables
load_dotenv()

print("\n" + "="*70)
print("🗄️  CARDIAC GPT - DATABASE INITIALIZATION (SUPABASE)")
print("="*70)

# Use existing engine from database.py
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def create_tables():
    """Create all database tables"""
    print("\n📋 Creating database tables...")
    
    try:
        Base.metadata.create_all(bind=engine)
        print("✅ All tables created successfully!")
        return True
    except Exception as e:
        print(f"❌ Error creating tables: {e}")
        return False

def add_sample_data():
    """Add sample data for testing"""
    print("\n📊 Adding sample data...")
    
    db = SessionLocal()
    
    try:
        # ==================== CREATE SAMPLE USERS ====================
        print("👤 Creating sample users...")
        
        # Check if users already exist
        existing_user = db.query(User).filter(User.email == "anesthesiologist@hospital.com").first()
        if existing_user:
            print("⚠️  Sample users already exist. Skipping user creation.")
        else:
            # Anesthesiologist
            anesthesiologist = User(
                email="anesthesiologist@hospital.com",
                hashed_password=get_password_hash("Test123!"),
                full_name="Dr. Sarah Jones",
                role="anesthesiologist"
            )
            db.add(anesthesiologist)
            
            # Surgeon
            surgeon = User(
                email="surgeon@hospital.com",
                hashed_password=get_password_hash("Test123!"),
                full_name="Dr. John Smith",
                role="surgeon"
            )
            db.add(surgeon)
            
            # Perfusionist
            perfusionist = User(
                email="perfusionist@hospital.com",
                hashed_password=get_password_hash("Test123!"),
                full_name="Dr. Emily Williams",
                role="perfusionist"
            )
            db.add(perfusionist)
            
            db.commit()
            print("✅ Sample users created")
        
        # Get users for foreign keys
        anesthesiologist = db.query(User).filter(User.email == "anesthesiologist@hospital.com").first()
        
        # ==================== CREATE SAMPLE PATIENTS ====================
        print("🏥 Creating sample patients...")
        
        # Check if patients already exist
        existing_patient = db.query(Patient).filter(Patient.mrn == "MRN001").first()
        if existing_patient:
            print("⚠️  Sample patients already exist. Skipping patient creation.")
            patient1 = existing_patient
            patient2 = db.query(Patient).filter(Patient.mrn == "MRN002").first()
        else:
            # Patient 1: High-risk cardiac patient
            patient1 = Patient(
                mrn="MRN001",
                first_name="Robert",
                last_name="Johnson",
                date_of_birth=date(1955, 3, 15),
                gender="male",
                blood_type="A+",
                height_cm=175.0,
                weight_kg=82.0,
                bsa=1.98,
                phone="555-0101",
                email="robert.j@email.com",
                primary_physician="Dr. Sarah Jones",
                created_by=anesthesiologist.id if anesthesiologist else None
            )
            db.add(patient1)
            db.commit()
            db.refresh(patient1)
            
            # Patient 2: Moderate risk
            patient2 = Patient(
                mrn="MRN002",
                first_name="Mary",
                last_name="Williams",
                date_of_birth=date(1960, 7, 22),
                gender="female",
                blood_type="O+",
                height_cm=162.0,
                weight_kg=68.0,
                bsa=1.75,
                phone="555-0102",
                email="mary.w@email.com",
                primary_physician="Dr. Sarah Jones",
                created_by=anesthesiologist.id if anesthesiologist else None
            )
            db.add(patient2)
            db.commit()
            db.refresh(patient2)
            
            print("✅ Sample patients created")
        
        # ==================== ADD MEDICAL HISTORY ====================
        print("📋 Adding medical history...")
        
        # Check if medical history already exists
        existing_history = db.query(PatientMedicalHistory).filter(
            PatientMedicalHistory.patient_id == patient1.id
        ).first()
        
        if not existing_history:
            # Patient 1 - Diagnoses
            diagnoses_p1 = [
                PatientMedicalHistory(
                    patient_id=patient1.id,
                    condition_type="diagnosis",
                    condition_name="Coronary Artery Disease",
                    icd10_code="I25.10",
                    severity="severe",
                    status="active",
                    onset_date=date(2020, 1, 15),
                    notes="Triple vessel disease, LVEF 45%",
                    verified_by=anesthesiologist.id if anesthesiologist else None
                ),
                PatientMedicalHistory(
                    patient_id=patient1.id,
                    condition_type="diagnosis",
                    condition_name="Hypertension",
                    icd10_code="I10",
                    severity="moderate",
                    status="active",
                    onset_date=date(2015, 6, 10),
                    notes="Controlled on medications",
                    verified_by=anesthesiologist.id if anesthesiologist else None
                ),
                PatientMedicalHistory(
                    patient_id=patient1.id,
                    condition_type="diagnosis",
                    condition_name="Type 2 Diabetes Mellitus",
                    icd10_code="E11.9",
                    severity="moderate",
                    status="active",
                    onset_date=date(2018, 3, 20),
                    notes="HbA1c 7.2%",
                    verified_by=anesthesiologist.id if anesthesiologist else None
                ),
                PatientMedicalHistory(
                    patient_id=patient1.id,
                    condition_type="allergy",
                    condition_name="Penicillin",
                    severity="moderate",
                    status="active",
                    notes="Rash and hives",
                    verified_by=anesthesiologist.id if anesthesiologist else None
                )
            ]
            
            for diagnosis in diagnoses_p1:
                db.add(diagnosis)
            
            # Patient 2 - Diagnoses
            diagnoses_p2 = [
                PatientMedicalHistory(
                    patient_id=patient2.id,
                    condition_type="diagnosis",
                    condition_name="Aortic Stenosis",
                    icd10_code="I35.0",
                    severity="severe",
                    status="active",
                    onset_date=date(2023, 2, 10),
                    notes="Aortic valve area 0.7 cm²",
                    verified_by=anesthesiologist.id if anesthesiologist else None
                ),
                PatientMedicalHistory(
                    patient_id=patient2.id,
                    condition_type="diagnosis",
                    condition_name="Hypertension",
                    icd10_code="I10",
                    severity="moderate",
                    status="active",
                    onset_date=date(2010, 5, 15),
                    verified_by=anesthesiologist.id if anesthesiologist else None
                ),
                PatientMedicalHistory(
                    patient_id=patient2.id,
                    condition_type="allergy",
                    condition_name="Contrast dye",
                    severity="severe",
                    status="active",
                    notes="Anaphylaxis - use premedication",
                    verified_by=anesthesiologist.id if anesthesiologist else None
                )
            ]
            
            for diagnosis in diagnoses_p2:
                db.add(diagnosis)
            
            db.commit()
            print("✅ Medical history added")
        else:
            print("⚠️  Medical history already exists. Skipping.")
        
        # ==================== ADD VITAL SIGNS ====================
        print("💓 Adding vital signs...")
        
        vitals_p1 = PatientVitalsHistory(
            patient_id=patient1.id,
            recorded_at=datetime.utcnow(),
            heart_rate=72,
            systolic_bp=128,
            diastolic_bp=76,
            map=93,
            temperature_celsius=36.7,
            respiratory_rate=14,
            spo2=98,
            context="preoperative",
            recorded_by=anesthesiologist.id if anesthesiologist else None
        )
        db.add(vitals_p1)
        
        vitals_p2 = PatientVitalsHistory(
            patient_id=patient2.id,
            recorded_at=datetime.utcnow(),
            heart_rate=68,
            systolic_bp=142,
            diastolic_bp=82,
            map=102,
            temperature_celsius=36.9,
            respiratory_rate=16,
            spo2=97,
            context="preoperative",
            recorded_by=anesthesiologist.id if anesthesiologist else None
        )
        db.add(vitals_p2)
        
        db.commit()
        print("✅ Vital signs added")
        
        # ==================== ADD MEDICATIONS ====================
        print("💊 Adding medications...")
        
        # Check if medications already exist
        existing_meds = db.query(PatientMedication).filter(
            PatientMedication.patient_id == patient1.id
        ).first()
        
        if not existing_meds:
            medications_p1 = [
                PatientMedication(
                    patient_id=patient1.id,
                    medication_name="Aspirin",
                    generic_name="Acetylsalicylic acid",
                    dose="81",
                    dose_unit="mg",
                    route="oral",
                    frequency="daily",
                    indication="Antiplatelet therapy",
                    start_date=date(2020, 1, 20),
                    status="active",
                    prescribed_by=anesthesiologist.id if anesthesiologist else None
                ),
                PatientMedication(
                    patient_id=patient1.id,
                    medication_name="Metoprolol",
                    generic_name="Metoprolol tartrate",
                    dose="50",
                    dose_unit="mg",
                    route="oral",
                    frequency="BID",
                    indication="Blood pressure control, cardioprotection",
                    start_date=date(2020, 2, 1),
                    status="active",
                    prescribed_by=anesthesiologist.id if anesthesiologist else None
                ),
                PatientMedication(
                    patient_id=patient1.id,
                    medication_name="Atorvastatin",
                    generic_name="Atorvastatin calcium",
                    dose="40",
                    dose_unit="mg",
                    route="oral",
                    frequency="nightly",
                    indication="Hyperlipidemia",
                    start_date=date(2020, 1, 25),
                    status="active",
                    prescribed_by=anesthesiologist.id if anesthesiologist else None
                ),
                PatientMedication(
                    patient_id=patient1.id,
                    medication_name="Metformin",
                    generic_name="Metformin hydrochloride",
                    dose="1000",
                    dose_unit="mg",
                    route="oral",
                    frequency="BID",
                    indication="Type 2 diabetes",
                    start_date=date(2018, 3, 25),
                    status="active",
                    prescribed_by=anesthesiologist.id if anesthesiologist else None
                )
            ]
            
            for med in medications_p1:
                db.add(med)
            
            medications_p2 = [
                PatientMedication(
                    patient_id=patient2.id,
                    medication_name="Lisinopril",
                    generic_name="Lisinopril",
                    dose="20",
                    dose_unit="mg",
                    route="oral",
                    frequency="daily",
                    indication="Hypertension",
                    start_date=date(2010, 6, 1),
                    status="active",
                    prescribed_by=anesthesiologist.id if anesthesiologist else None
                ),
                PatientMedication(
                    patient_id=patient2.id,
                    medication_name="Furosemide",
                    generic_name="Furosemide",
                    dose="40",
                    dose_unit="mg",
                    route="oral",
                    frequency="daily",
                    indication="Fluid management",
                    start_date=date(2023, 3, 1),
                    status="active",
                    prescribed_by=anesthesiologist.id if anesthesiologist else None
                )
            ]
            
            for med in medications_p2:
                db.add(med)
            
            db.commit()
            print("✅ Medications added")
        else:
            print("⚠️  Medications already exist. Skipping.")
        
        # ==================== ADD IMAGING STUDIES ====================
        print("🔬 Adding imaging studies...")
        
        imaging_p1 = PatientImaging(
            patient_id=patient1.id,
            study_date=datetime(2024, 1, 10),
            study_type="Echocardiogram",
            study_name="Transthoracic Echocardiogram",
            findings="Moderate LV systolic dysfunction. Regional wall motion abnormalities in LAD territory. No significant valvular disease.",
            impression="LVEF 45%, regional wall motion abnormalities",
            ejection_fraction=45.0,
            recorded_by=anesthesiologist.id if anesthesiologist else None
        )
        db.add(imaging_p1)
        
        imaging_p2 = PatientImaging(
            patient_id=patient2.id,
            study_date=datetime(2024, 1, 15),
            study_type="Echocardiogram",
            study_name="Transthoracic Echocardiogram",
            findings="Severe aortic stenosis with calcified valve. Preserved LV systolic function. Concentric LVH.",
            impression="Severe AS (AVA 0.7 cm²), LVEF 60%",
            ejection_fraction=60.0,
            aortic_valve_area=0.7,
            recorded_by=anesthesiologist.id if anesthesiologist else None
        )
        db.add(imaging_p2)
        
        db.commit()
        print("✅ Imaging studies added")
        
        # ==================== ADD LAB RESULTS ====================
        print("🧪 Adding lab results...")
        
        labs_p1 = [
            PatientLabResult(
                patient_id=patient1.id,
                test_date=datetime(2024, 1, 25, 8, 30),
                test_category="hematology",
                test_name="Hemoglobin",
                result_value="13.5",
                result_unit="g/dL",
                reference_range="13.5-17.5",
                is_abnormal=False,
                ordered_by=anesthesiologist.id if anesthesiologist else None
            ),
            PatientLabResult(
                patient_id=patient1.id,
                test_date=datetime(2024, 1, 25, 8, 30),
                test_category="chemistry",
                test_name="Creatinine",
                result_value="1.1",
                result_unit="mg/dL",
                reference_range="0.7-1.3",
                is_abnormal=False,
                ordered_by=anesthesiologist.id if anesthesiologist else None
            ),
            PatientLabResult(
                patient_id=patient1.id,
                test_date=datetime(2024, 1, 25, 8, 30),
                test_category="cardiac",
                test_name="Troponin I",
                result_value="0.02",
                result_unit="ng/mL",
                reference_range="<0.04",
                is_abnormal=False,
                ordered_by=anesthesiologist.id if anesthesiologist else None
            ),
            PatientLabResult(
                patient_id=patient1.id,
                test_date=datetime(2024, 1, 25, 8, 30),
                test_category="coagulation",
                test_name="PT/INR",
                result_value="1.0",
                result_unit="INR",
                reference_range="0.8-1.2",
                is_abnormal=False,
                ordered_by=anesthesiologist.id if anesthesiologist else None
            )
        ]
        
        for lab in labs_p1:
            db.add(lab)
        
        db.commit()
        print("✅ Lab results added")
        
        print("\n✅ Sample data added successfully!")
        
        # ==================== SUMMARY ====================
        print("\n" + "="*70)
        print("📊 DATABASE SUMMARY")
        print("="*70)
        print(f"Users created: 3")
        print(f"  - anesthesiologist@hospital.com (anesthesiologist) - Password: Test123!")
        print(f"  - surgeon@hospital.com (surgeon) - Password: Test123!")
        print(f"  - perfusionist@hospital.com (perfusionist) - Password: Test123!")
        print(f"\nPatients created: 2")
        print(f"  - Robert Johnson (MRN001) - High-risk CAD, EF 45%")
        print(f"  - Mary Williams (MRN002) - Severe AS, EF 60%")
        print(f"\nMedical records: Complete")
        print(f"  - Medical history, vital signs, medications, imaging, labs")
        print("="*70)
        
        return True
        
    except Exception as e:
        print(f"❌ Error adding sample data: {e}")
        import traceback
        traceback.print_exc()
        db.rollback()
        return False
    finally:
        db.close()

def main():
    """Main initialization function"""
    
    # Test database connection
    print("\n🔗 Testing Supabase database connection...")
    try:
        connection = engine.connect()
        connection.close()
        print("✅ Supabase database connection successful!")
    except Exception as e:
        print(f"❌ Database connection failed: {e}")
        print("\n💡 Make sure:")
        print("   1. Supabase project is running")
        print("   2. DATABASE_URL in .env is correct")
        print("   3. Password in connection string is correct")
        return
    
    # Create tables
    if not create_tables():
        return
    
    # Ask if user wants sample data
    print("\n" + "="*70)
    response = input("Add sample data for testing? (y/n): ").lower()
    
    if response == 'y':
        add_sample_data()
    else:
        print("✅ Skipping sample data")
    
    print("\n" + "="*70)
    print("✅ DATABASE INITIALIZATION COMPLETE!")
    print("="*70)
    print("\n🚀 You can now start the backend server:")
    print("   python main.py")
    print("\n📖 Or access API docs at:")
    print("   http://localhost:8000/docs")
    print("\n")

if __name__ == "__main__":
    main()