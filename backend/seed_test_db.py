"""Seed a minimal TEST database for CardiacGPT dev testing (patient_id=1).

Zero-infra option: set DATABASE_URL to a local SQLite file in .env, then run this:
    DATABASE_URL=sqlite:///./cardiac_gpt_test.db
    python seed_test_db.py
Re-runnable: it clears patient 1 first. Matches the Step 4 surgeon test patient
(65yo male, 80 kg, CAD + CKD Stage 3) so the surgeon DB tools return real data.
"""
from datetime import datetime, date, timedelta
from database import (
    create_tables, SessionLocal,
    Patient, PatientMedicalHistory, PatientMedication, PatientImaging, PatientLabResult,
)

def seed():
    create_tables()
    db = SessionLocal()
    try:
        for M in (PatientLabResult, PatientImaging, PatientMedication, PatientMedicalHistory):
            db.query(M).filter(M.patient_id == 1).delete()
        db.query(Patient).filter(Patient.id == 1).delete()
        db.commit()

        now = datetime.now()
        db.add(Patient(id=1, mrn="MRN0001", first_name="John", last_name="Doe",
                       date_of_birth=date(1961, 3, 15), gender="male", blood_type="A+",
                       height_cm=175, weight_kg=80, bsa=1.96, is_active=True))
        db.commit()

        db.add_all([
            PatientMedicalHistory(patient_id=1, condition_type="cardiac", condition_name="Coronary Artery Disease", severity="severe", status="active"),
            PatientMedicalHistory(patient_id=1, condition_type="chronic", condition_name="Hypertension", status="active"),
            PatientMedicalHistory(patient_id=1, condition_type="renal", condition_name="CKD Stage 3", severity="moderate", status="active"),
            PatientMedicalHistory(patient_id=1, condition_type="allergy", condition_name="Penicillin", severity="moderate", notes="rash"),
        ])
        db.add_all([
            PatientMedication(patient_id=1, medication_name="Aspirin", generic_name="aspirin", dose="81", dose_unit="mg", route="PO", frequency="daily", status="active"),
            PatientMedication(patient_id=1, medication_name="Clopidogrel", generic_name="clopidogrel", dose="75", dose_unit="mg", route="PO", frequency="daily", status="active", is_preoperative_hold=True, hold_days_before_surgery=5),
            PatientMedication(patient_id=1, medication_name="Metoprolol", generic_name="metoprolol", dose="50", dose_unit="mg", route="PO", frequency="BID", status="active"),
            PatientMedication(patient_id=1, medication_name="Atorvastatin", generic_name="atorvastatin", dose="40", dose_unit="mg", route="PO", frequency="daily", status="active"),
        ])
        db.add_all([
            PatientImaging(patient_id=1, study_date=now - timedelta(days=10), study_type="echocardiogram", study_name="TTE",
                           ejection_fraction=45.0, aortic_valve_area=2.5, pulmonary_artery_pressure=35,
                           findings="Inferior wall hypokinesis", impression="Moderately reduced LV systolic function, EF 45%"),
            PatientImaging(patient_id=1, study_date=now - timedelta(days=8), study_type="coronary angiogram", study_name="Cardiac Cath",
                           findings="LAD 90%, RCA 80%, LCx 70%", impression="Severe triple-vessel CAD, refer for CABG"),
        ])
        def lab(cat, name, val, unit, ref, abn=False, days=1):
            return PatientLabResult(patient_id=1, test_date=now - timedelta(days=days), test_category=cat,
                                    test_name=name, result_value=str(val), result_unit=unit, reference_range=ref, is_abnormal=abn)
        db.add_all([
            lab("hematology", "Hemoglobin", 10.5, "g/dL", "13-17", True, 1),
            lab("hematology", "Hemoglobin", 12.5, "g/dL", "13-17", False, 4),
            lab("hematology", "Hematocrit", 31, "%", "39-50", True, 1),
            lab("hematology", "Platelet Count", 210, "10^9/L", "150-400", False, 1),
            lab("hematology", "WBC", 8.5, "10^9/L", "4-11", False, 1),
            lab("chemistry", "Potassium", 4.2, "mmol/L", "3.5-5.0", False, 1),
            lab("chemistry", "Sodium", 138, "mmol/L", "135-145", False, 1),
            lab("chemistry", "Creatinine", 1.6, "mg/dL", "0.7-1.3", True, 1),
            lab("chemistry", "Creatinine", 1.0, "mg/dL", "0.7-1.3", False, 5),
            lab("chemistry", "Lactate", 1.4, "mmol/L", "<2.0", False, 1),
            lab("chemistry", "Magnesium", 2.1, "mg/dL", "1.7-2.4", False, 1),
            lab("coagulation", "INR", 1.1, "", "0.8-1.2", False, 1),
            lab("coagulation", "Fibrinogen", 320, "mg/dL", "200-400", False, 1),
        ])
        db.commit()
        n = db.query(PatientLabResult).filter(PatientLabResult.patient_id == 1).count()
        print(f"OK seeded patient_id=1 (John Doe, 80kg): 4 conditions, 4 meds, 2 imaging, {n} labs.")
    finally:
        db.close()

if __name__ == "__main__":
    seed()
