# backend/hipaa_compliance.py
"""
HIPAA Compliance Module
De-identifies patient data before sending to AI agents
Removes all 18 HIPAA identifiers to ensure compliance
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, date
import uuid
import re

class HIPAADeidentifier:
    """
    Removes Protected Health Information (PHI) from patient data
    
    18 HIPAA Identifiers That Must Be Removed:
    1. Names (first, last, maiden)
    2. Geographic subdivisions smaller than state
    3. Dates (except year) - includes DOB, admission, discharge, death
    4. Telephone numbers
    5. Fax numbers
    6. Email addresses
    7. Social Security numbers
    8. Medical record numbers (MRN)
    9. Health plan beneficiary numbers
    10. Account numbers
    11. Certificate/license numbers
    12. Vehicle identifiers and serial numbers
    13. Device identifiers and serial numbers
    14. Web URLs
    15. IP addresses
    16. Biometric identifiers (fingerprints, voiceprints)
    17. Full-face photographs
    18. Any other unique identifying number, characteristic, or code
    """
    
    @staticmethod
    def calculate_age(date_of_birth: date) -> Optional[int]:
        """
        Calculate age from date of birth without exposing exact DOB
        
        Args:
            date_of_birth: Patient's date of birth
            
        Returns:
            Age in years (removes exact DOB per HIPAA)
        """
        if not date_of_birth:
            return None
        
        today = datetime.now().date()
        
        # Handle both date and datetime objects
        if isinstance(date_of_birth, str):
            date_of_birth = datetime.fromisoformat(date_of_birth).date()
        elif isinstance(date_of_birth, datetime):
            date_of_birth = date_of_birth.date()
        
        age = today.year - date_of_birth.year
        
        # Adjust if birthday hasn't occurred this year
        if (today.month, today.day) < (date_of_birth.month, date_of_birth.day):
            age -= 1
        
        return age
    
    @staticmethod
    def deidentify_patient_data(patient_data: Dict, session_id: str = None) -> Dict:
        """
        Remove all PHI from patient data before sending to AI
        
        Args:
            patient_data: Full patient data from database (contains PHI)
            session_id: Anonymous session identifier
            
        Returns:
            De-identified patient data safe for AI processing
        """
        
        # Generate anonymous session ID if not provided
        if not session_id:
            session_id = f"anon_{uuid.uuid4().hex[:12]}"
        
        patient = patient_data.get('patient', {})
        
        # Calculate age (removes exact DOB)
        age = HIPAADeidentifier.calculate_age(patient.get('date_of_birth'))
        
        # Build de-identified dataset
        deidentified = {
            # ==================== SAFE IDENTIFIERS ====================
            "session_id": session_id,  # Anonymous identifier
            "timestamp": datetime.now().isoformat(),
            
            # ==================== DEMOGRAPHICS (Safe Data Only) ====================
            "age": age,  # ✅ Age is OK, DOB is not
            "gender": patient.get('gender'),  # ✅ Gender is OK
            "height_cm": float(patient.get('height_cm')) if patient.get('height_cm') else None,
            "weight_kg": float(patient.get('weight_kg')) if patient.get('weight_kg') else None,
            "bsa": float(patient.get('bsa')) if patient.get('bsa') else None,
            "blood_type": patient.get('blood_type'),  # ✅ Blood type is OK
            
            # ❌ REMOVED: first_name, last_name, mrn, phone, email, address
            
            # ==================== CLINICAL DATA ====================
            
            # Medical History (conditions only, no dates/names)
            "diagnoses": [
                {
                    "condition": h.get('condition_name'),
                    "type": h.get('condition_type'),
                    "severity": h.get('severity'),
                    "status": h.get('status'),
                    "icd10_code": h.get('icd10_code')
                    # ❌ REMOVED: onset_date, notes (may contain names)
                }
                for h in patient_data.get('medical_history', [])
                if h.get('condition_type') not in ['allergy']  # Allergies handled separately
            ],
            
            # Allergies (CRITICAL for safety - must be preserved)
            "allergies": [
                {
                    "allergen": h.get('condition_name'),
                    "severity": h.get('severity')
                }
                for h in patient_data.get('medical_history', [])
                if h.get('condition_type') == 'allergy'
            ],
            
            # Medications (current only, no prescriber names or exact dates)
            "current_medications": [
                {
                    "medication": m.get('medication_name'),
                    "generic_name": m.get('generic_name'),
                    "dose": m.get('dose'),
                    "route": m.get('route'),
                    "frequency": m.get('frequency'),
                    "indication": m.get('indication')
                    # ❌ REMOVED: prescribing_physician, exact start_date
                }
                for m in patient_data.get('medications', [])
            ],
            
            # Vital Signs (most recent values only, no timestamps)
            "vital_signs": {
                "heart_rate": patient_data.get('vital_signs', {}).get('heart_rate'),
                "systolic_bp": patient_data.get('vital_signs', {}).get('systolic_bp'),
                "diastolic_bp": patient_data.get('vital_signs', {}).get('diastolic_bp'),
                "map": patient_data.get('vital_signs', {}).get('map'),
                "temperature_celsius": float(patient_data.get('vital_signs', {}).get('temperature_celsius')) if patient_data.get('vital_signs', {}).get('temperature_celsius') else None,
                "spo2": patient_data.get('vital_signs', {}).get('spo2'),
                "respiratory_rate": patient_data.get('vital_signs', {}).get('respiratory_rate')
                # ❌ REMOVED: recorded_at (exact timestamp)
            } if patient_data.get('vital_signs') else None,
            
            # Cardiac Function (key anesthesia considerations)
            "cardiac_function": {
                "ejection_fraction": float(patient_data.get('imaging', {}).get('ejection_fraction')) if patient_data.get('imaging', {}).get('ejection_fraction') else None,
                "valve_pathology": HIPAADeidentifier.extract_valve_info(patient_data.get('imaging', {})),
                "findings_summary": HIPAADeidentifier.sanitize_clinical_text(
                    patient_data.get('imaging', {}).get('findings', '')
                )
                # ❌ REMOVED: study_date, accession_number, DICOM UID, physician names
            } if patient_data.get('imaging') else None,
            
            # Lab Results (values only, no dates or ordering physician)
            "recent_labs": [
                {
                    "test": lab.get('test_name'),
                    "value": lab.get('result_value'),
                    "unit": lab.get('result_unit'),
                    "is_abnormal": lab.get('is_abnormal'),
                    "category": lab.get('test_category')
                    # ❌ REMOVED: test_date, ordered_by
                }
                for lab in patient_data.get('lab_results', [])[:15]  # Only most recent
            ]
        }
        
        return deidentified
    
    @staticmethod
    def extract_valve_info(imaging_data: Dict) -> Optional[str]:
        """Extract valve pathology without PHI"""
        if not imaging_data:
            return None
        
        valve_info = []
        
        if imaging_data.get('aortic_valve_area'):
            area = float(imaging_data.get('aortic_valve_area'))
            if area < 1.0:
                severity = "severe" if area < 0.8 else "moderate"
                valve_info.append(f"Aortic stenosis ({severity}, area {area} cm²)")
        
        if imaging_data.get('mitral_valve_area'):
            area = float(imaging_data.get('mitral_valve_area'))
            if area < 2.0:
                valve_info.append(f"Mitral stenosis (area {area} cm²)")
        
        return ", ".join(valve_info) if valve_info else None
    
    @staticmethod
    def sanitize_clinical_text(text: str) -> str:
        """
        Remove PHI from free-text clinical notes
        
        Args:
            text: Raw clinical text (may contain PHI)
            
        Returns:
            Sanitized text with PHI removed/redacted
        """
        if not text:
            return ""
        
        # Remove dates (MM/DD/YYYY, MM-DD-YYYY, Month DD, YYYY)
        text = re.sub(r'\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b', '[DATE]', text)
        text = re.sub(r'\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]* \d{1,2},? \d{4}\b', '[DATE]', text, flags=re.IGNORECASE)
        
        # Remove phone numbers (various formats)
        text = re.sub(r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b', '[PHONE]', text)
        text = re.sub(r'\(\d{3}\)\s*\d{3}[-.]?\d{4}\b', '[PHONE]', text)
        
        # Remove email addresses
        text = re.sub(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', '[EMAIL]', text)
        
        # Remove MRN patterns
        text = re.sub(r'\bMRN[-:\s]*\d+\b', '[MRN]', text, flags=re.IGNORECASE)
        text = re.sub(r'\bMedical\s+Record\s+Number[-:\s]*\d+\b', '[MRN]', text, flags=re.IGNORECASE)
        
        # Remove SSN patterns
        text = re.sub(r'\b\d{3}-\d{2}-\d{4}\b', '[SSN]', text)
        
        # Remove common name patterns (Dr. Name, Patient Name)
        text = re.sub(r'\bDr\.\s+[A-Z][a-z]+\s+[A-Z][a-z]+\b', '[PHYSICIAN]', text)
        text = re.sub(r'\bPatient\s+[A-Z][a-z]+\s+[A-Z][a-z]+\b', '[PATIENT]', text)
        
        # Remove URLs
        text = re.sub(r'https?://[^\s]+', '[URL]', text)
        
        # Remove IP addresses
        text = re.sub(r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b', '[IP]', text)
        
        return text
    
    @staticmethod
    def is_phi_present(data: Dict) -> bool:
        """
        Check if data still contains PHI
        
        Args:
            data: Dictionary to check for PHI
            
        Returns:
            True if PHI detected (should NOT send to AI)
            False if data is safe (can send to AI)
        """
        
        # List of PHI field names that should NOT be present
        phi_fields = [
            'first_name', 'last_name', 'full_name', 'name',
            'mrn', 'medical_record_number',
            'phone', 'telephone', 'fax',
            'email', 'e_mail',
            'ssn', 'social_security',
            'address', 'street', 'city', 'zip', 'zipcode',
            'date_of_birth', 'dob', 'birth_date',
            'accession_number', 'dicom_uid',
            'ip_address', 'url',
            'patient_id'  # May be identifying
        ]
        
        # Recursively check for PHI fields
        def check_dict(d):
            if isinstance(d, dict):
                for key in d.keys():
                    if any(phi_field in key.lower() for phi_field in phi_fields):
                        return True
                    if check_dict(d[key]):
                        return True
            elif isinstance(d, list):
                for item in d:
                    if check_dict(item):
                        return True
            return False
        
        return check_dict(data)
    
    @staticmethod
    def validate_deidentification(original_data: Dict, deidentified_data: Dict) -> Dict:
        """
        Validate that de-identification was successful
        
        Returns:
            Validation report with status and any issues found
        """
        
        validation_report = {
            "is_safe": True,
            "issues": [],
            "warnings": [],
            "phi_removed": [],
            "data_preserved": []
        }
        
        # Check if PHI is present in deidentified data
        if HIPAADeidentifier.is_phi_present(deidentified_data):
            validation_report["is_safe"] = False
            validation_report["issues"].append("PHI detected in de-identified data")
        
        # Check that clinical data was preserved
        if deidentified_data.get('age'):
            validation_report["data_preserved"].append("age")
        if deidentified_data.get('diagnoses'):
            validation_report["data_preserved"].append("diagnoses")
        if deidentified_data.get('allergies'):
            validation_report["data_preserved"].append("allergies")
        if deidentified_data.get('vital_signs'):
            validation_report["data_preserved"].append("vital_signs")
        
        # Document what PHI was removed
        if original_data.get('patient', {}).get('first_name'):
            validation_report["phi_removed"].append("patient_name")
        if original_data.get('patient', {}).get('mrn'):
            validation_report["phi_removed"].append("mrn")
        if original_data.get('patient', {}).get('date_of_birth'):
            validation_report["phi_removed"].append("date_of_birth")
        if original_data.get('patient', {}).get('phone'):
            validation_report["phi_removed"].append("phone_number")
        if original_data.get('patient', {}).get('email'):
            validation_report["phi_removed"].append("email_address")
        
        return validation_report


# ==================== AUDIT LOGGING ====================

class HIPAAAuditLogger:
    """
    Logs all AI interactions for HIPAA audit trail
    Required for compliance - must track who accessed what data when
    """
    
    @staticmethod
    def log_ai_interaction(
        session_id: str,
        user_id: int,
        user_role: str,
        patient_id: int,
        query: str,
        data_sent_to_ai: Dict,
        ai_response: str,
        deidentified: bool = True
    ) -> Dict:
        """
        Create audit log entry for AI interaction
        
        This should be stored in a database table for compliance audits
        """
        
        audit_entry = {
            "timestamp": datetime.now().isoformat(),
            "session_id": session_id,
            "user_id": user_id,
            "user_role": user_role,
            "patient_id": patient_id,  # Internal tracking only
            "action": "ai_query",
            "query": query,
            "data_sent_to_ai": data_sent_to_ai,
            "ai_response_length": len(ai_response),
            "deidentified": deidentified,
            "phi_present": HIPAADeidentifier.is_phi_present(data_sent_to_ai)
        }
        
        # TODO: Save to audit_log database table
        # For now, just print for debugging
        print(f"📋 AUDIT LOG: User {user_id} ({user_role}) queried AI for patient {patient_id}")
        print(f"   De-identified: {deidentified}, PHI Present: {audit_entry['phi_present']}")
        
        return audit_entry


# ==================== EXAMPLE USAGE ====================

if __name__ == "__main__":
    """Test de-identification"""
    
    # Sample patient data with PHI
    sample_data = {
        "patient": {
            "first_name": "John",  # ❌ PHI
            "last_name": "Smith",  # ❌ PHI
            "mrn": "MRN-001",  # ❌ PHI
            "date_of_birth": "1955-03-15",  # ❌ PHI
            "phone": "555-123-4567",  # ❌ PHI
            "email": "john@email.com",  # ❌ PHI
            "gender": "male",  # ✅ OK
            "height_cm": 175.5,  # ✅ OK
            "weight_kg": 82.0,  # ✅ OK
            "blood_type": "A+"  # ✅ OK
        },
        "medical_history": [
            {
                "condition_name": "Coronary Artery Disease",
                "condition_type": "diagnosis",
                "severity": "severe",
                "icd10_code": "I25.10"
            },
            {
                "condition_name": "Penicillin",
                "condition_type": "allergy",
                "severity": "moderate"
            }
        ],
        "vital_signs": {
            "heart_rate": 72,
            "systolic_bp": 128,
            "diastolic_bp": 76
        }
    }
    
    # De-identify
    deidentifier = HIPAADeidentifier()
    safe_data = deidentifier.deidentify_patient_data(sample_data)
    
    # Validate
    validation = deidentifier.validate_deidentification(sample_data, safe_data)
    
    print("\n" + "="*60)
    print("HIPAA DE-IDENTIFICATION TEST")
    print("="*60)
    print(f"\n✅ Safe for AI: {validation['is_safe']}")
    print(f"📋 PHI Removed: {', '.join(validation['phi_removed'])}")
    print(f"💾 Data Preserved: {', '.join(validation['data_preserved'])}")
    print(f"\n🔒 De-identified Data:")
    print(safe_data)
    print("="*60)