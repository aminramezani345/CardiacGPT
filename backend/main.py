# backend/main.py
"""
Cardica GPT - Backend API
FastAPI backend with PostgreSQL, JWT auth, and Multi-Agent AI integration
FIXED VERSION - Proper CORS handling for OPTIONS requests
"""

from fastapi import FastAPI, HTTPException, Depends, WebSocket, WebSocketDisconnect, status, Request, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.security import OAuth2PasswordBearer
from fastapi.responses import JSONResponse
from passlib.context import CryptContext
from datetime import datetime, timedelta
from typing import Optional
from pydantic import BaseModel, EmailStr
import jwt
import os
from dotenv import load_dotenv
import json
import shutil

from pathlib import Path
# PDF extraction
from pypdf import PdfReader

# Import from your database.py
from database import (
    SessionLocal, 
    User, 
    Patient, 
    PatientMedicalHistory, 
    PatientVitalsHistory, 
    PatientMedication, 
    PatientLabResult, 
    PatientImaging
)

# Import HIPAA compliance
from hipaa_compliance import HIPAADeidentifier, HIPAAAuditLogger

# ADK multi-agent runtime (Migration Step 7): replaces the legacy AgentRouter /
# LangGraph path with the ADK Runner over Gemini (Vertex, project cardiacgpt-dev).
from google.adk.runners import Runner
from google.genai import types as adk_types
from adk_agents.session import (
    APP_NAME,
    get_session_service,
    get_or_create_session,
    make_session_id,
)
from adk_agents.agent import pick_agent

# Load environment variables
load_dotenv()

# ==================== CONFIGURATION ====================

# JWT Settings
SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise ValueError("SECRET_KEY environment variable must be set")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 480

# Password hashing
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")

# ==================== FILE UPLOAD CONFIGURATION ====================

# Define upload directory
UPLOAD_DIR = Path("data/files")
ALLOWED_EXTENSIONS = {".pdf", ".doc", ".docx", ".xlsx", ".csv", ".jpg", ".png", ".dcm"}
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB

# Create upload directory if it doesn't exist
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

# ==================== PYDANTIC MODELS ====================

class UserCreate(BaseModel):
    email: EmailStr
    password: str
    full_name: str
    role: str

class UserLogin(BaseModel):
    username: str
    password: str

class Token(BaseModel):
    access_token: str
    token_type: str
    user: dict

class PatientCreate(BaseModel):
    mrn: str
    first_name: str
    last_name: str
    date_of_birth: str
    gender: str
    blood_type: Optional[str] = None
    height_cm: Optional[float] = None
    weight_kg: Optional[float] = None
    phone: Optional[str] = None
    email: Optional[EmailStr] = None

class VitalSignsCreate(BaseModel):
    patient_id: int
    heart_rate: Optional[int] = None
    systolic_bp: Optional[int] = None
    diastolic_bp: Optional[int] = None
    temperature_celsius: Optional[float] = None
    respiratory_rate: Optional[int] = None
    spo2: Optional[int] = None

# ==================== FASTAPI APP ====================
app = FastAPI(title="Cardica GPT API", version="1.0.0")



# ✅ CORS middleware configured
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://[::1]:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8080",
        "http://localhost:5174",  # <-- add this line
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    max_age=3600,
)

# ==================== STATIC FILES ====================
# Mount the uploads directory to serve files
if UPLOAD_DIR.exists():
    app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")
    print(f"✅ Static files mounted at /uploads from {UPLOAD_DIR}")

# Multi-agent routing runs through the ADK Runner over Gemini (see the ADK
# imports above and adk_agents/). The legacy AgentRouter init was removed in
# Migration Step 8 along with the backend/agents/ LangGraph package.

# ==================== DEPENDENCY FUNCTIONS ====================

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def get_current_user(token: str = Depends(oauth2_scheme), db = Depends(get_db)):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        email: str = payload.get("sub")
        if email is None:
            raise credentials_exception
    except jwt.PyJWTError:
        raise credentials_exception
    
    user = db.query(User).filter(User.email == email).first()
    if user is None:
        raise credentials_exception
    
    return user

# ==================== AUTHENTICATION ENDPOINTS ====================

@app.post("/api/auth/signup", response_model=Token)
def signup(user: UserCreate, db = Depends(get_db)):
    """Register new user"""
    
    print(f"📝 Signup: {user.email} as {user.role}")
    
    existing_user = db.query(User).filter(User.email == user.email).first()
    
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    valid_roles = ["surgeon", "anesthesiologist", "perfusionist", "admin"]
    if user.role.lower() not in valid_roles:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid role. Must be: {', '.join(valid_roles)}"
        )
    
    db_user = User(
        email=user.email,
        hashed_password=get_password_hash(user.password),
        full_name=user.full_name,
        role=user.role.lower()
    )
    
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    
    print(f"✅ User created: {db_user.email} ({db_user.role})")
    
    access_token = create_access_token(data={"sub": db_user.email})
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": db_user.id,
            "email": db_user.email,
            "full_name": db_user.full_name,
            "role": db_user.role
        }
    }

@app.post("/api/auth/login", response_model=Token)
def login(user: UserLogin, db = Depends(get_db)):
    """Login user"""
    
    print(f"🔐 Login: {user.username}")
    
    db_user = db.query(User).filter(User.email == user.username).first()
    
    if not db_user or not verify_password(user.password, db_user.hashed_password):
        raise HTTPException(status_code=401, detail="Incorrect email or password")
    
    if not db_user.is_active:
        raise HTTPException(status_code=400, detail="User account inactive")
    
    print(f"✅ Login successful: {db_user.email}")
    
    access_token = create_access_token(data={"sub": db_user.email})
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": {
            "id": db_user.id,
            "email": db_user.email,
            "full_name": db_user.full_name,
            "role": db_user.role
        }
    }

@app.get("/api/auth/me")
def get_me(current_user: User = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "email": current_user.email,
        "full_name": current_user.full_name,
        "role": current_user.role
    }

# ==================== PATIENT ENDPOINTS ====================

@app.post("/api/patients")
def create_patient(patient: PatientCreate, current_user: User = Depends(get_current_user), db = Depends(get_db)):
    existing = db.query(Patient).filter(Patient.mrn == patient.mrn).first()
    if existing:
        raise HTTPException(status_code=400, detail="MRN already exists")
    
    bsa = None
    if patient.height_cm and patient.weight_kg:
        bsa = ((patient.height_cm * patient.weight_kg) / 3600) ** 0.5
    
    db_patient = Patient(
        mrn=patient.mrn,
        first_name=patient.first_name,
        last_name=patient.last_name,
        date_of_birth=datetime.strptime(patient.date_of_birth, "%Y-%m-%d").date(),
        gender=patient.gender,
        blood_type=patient.blood_type,
        height_cm=patient.height_cm,
        weight_kg=patient.weight_kg,
        bsa=bsa,
        phone=patient.phone,
        email=patient.email,
        created_by=current_user.id
    )
    
    db.add(db_patient)
    db.commit()
    db.refresh(db_patient)
    
    return {"message": "Patient created", "patient_id": db_patient.id}

@app.get("/api/patients")
def get_patients(current_user: User = Depends(get_current_user), db = Depends(get_db)):
    patients = db.query(Patient).all()
    
    return [
        {
            "id": p.id,
            "mrn": p.mrn,
            "full_name": f"{p.first_name} {p.last_name}",
            "first_name": p.first_name,
            "last_name": p.last_name,
            "date_of_birth": p.date_of_birth.isoformat() if p.date_of_birth else None,
            "gender": p.gender,
            "blood_type": p.blood_type
        }
        for p in patients
    ]

@app.get("/api/patients/{patient_id}")
def get_patient(patient_id: int, current_user: User = Depends(get_current_user), db = Depends(get_db)):
    patient = db.query(Patient).filter(Patient.id == patient_id).first()
    
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    
    medical_history = db.query(PatientMedicalHistory).filter(
        PatientMedicalHistory.patient_id == patient_id
    ).all()
    
    vital_signs = db.query(PatientVitalsHistory).filter(
        PatientVitalsHistory.patient_id == patient_id
    ).order_by(PatientVitalsHistory.recorded_at.desc()).first()
    
    medications = db.query(PatientMedication).filter(
        PatientMedication.patient_id == patient_id,
        PatientMedication.status == 'active'
    ).all()
    
    lab_results = db.query(PatientLabResult).filter(
        PatientLabResult.patient_id == patient_id
    ).order_by(PatientLabResult.test_date.desc()).limit(20).all()
    
    imaging = db.query(PatientImaging).filter(
        PatientImaging.patient_id == patient_id
    ).order_by(PatientImaging.study_date.desc()).first()
    
    return {
        "patient": {
            "id": patient.id,
            "mrn": patient.mrn,
            "first_name": patient.first_name,
            "last_name": patient.last_name,
            "date_of_birth": patient.date_of_birth.isoformat() if patient.date_of_birth else None,
            "gender": patient.gender,
            "blood_type": patient.blood_type,
            "height_cm": float(patient.height_cm) if patient.height_cm else None,
            "weight_kg": float(patient.weight_kg) if patient.weight_kg else None,
            "bsa": float(patient.bsa) if patient.bsa else None,
            "phone": patient.phone,
            "email": patient.email
        },
        "medical_history": [
            {
                "id": h.id,
                "condition_type": h.condition_type,
                "condition_name": h.condition_name,
                "icd10_code": h.icd10_code,
                "severity": h.severity,
                "status": h.status,
                "onset_date": h.onset_date.isoformat() if h.onset_date else None,
                "notes": h.notes
            }
            for h in medical_history
        ],
        "vital_signs": {
            "heart_rate": vital_signs.heart_rate,
            "systolic_bp": vital_signs.systolic_bp,
            "diastolic_bp": vital_signs.diastolic_bp,
            "map": vital_signs.map,
            "temperature_celsius": float(vital_signs.temperature_celsius) if vital_signs.temperature_celsius else None,
            "spo2": vital_signs.spo2,
            "respiratory_rate": vital_signs.respiratory_rate,
            "recorded_at": vital_signs.recorded_at.isoformat()
        } if vital_signs else None,
        "medications": [
            {
                "id": m.id,
                "medication_name": m.medication_name,
                "generic_name": m.generic_name,
                "dose": m.dose,
                "route": m.route,
                "frequency": m.frequency,
                "indication": m.indication,
                "start_date": m.start_date.isoformat() if m.start_date else None
            }
            for m in medications
        ],
        "lab_results": [
            {
                "test_name": lab.test_name,
                "test_category": lab.test_category,
                "result_value": lab.result_value,
                "result_unit": lab.result_unit,
                "is_abnormal": lab.is_abnormal,
                "test_date": lab.test_date.isoformat() if lab.test_date else None
            }
            for lab in lab_results
        ],
        "imaging": {
            "study_type": imaging.study_type,
            "study_date": imaging.study_date.isoformat(),
            "findings": imaging.findings,
            "ejection_fraction": float(imaging.ejection_fraction) if imaging.ejection_fraction else None,
            "aortic_valve_area": float(imaging.aortic_valve_area) if imaging.aortic_valve_area else None,
            "mitral_valve_area": float(imaging.mitral_valve_area) if imaging.mitral_valve_area else None
        } if imaging else None
    }

@app.get("/api/patients/search/{mrn}")
def get_patient_by_mrn(mrn: str, current_user: User = Depends(get_current_user), db = Depends(get_db)):
    patient = db.query(Patient).filter(Patient.mrn == mrn).first()
    if not patient:
        raise HTTPException(status_code=404, detail="Patient not found")
    
    medical_history = db.query(PatientMedicalHistory).filter(
        PatientMedicalHistory.patient_id == patient.id
    ).all()
    
    vital_signs = db.query(PatientVitalsHistory).filter(
        PatientVitalsHistory.patient_id == patient.id
    ).order_by(PatientVitalsHistory.recorded_at.desc()).first()
    
    medications = db.query(PatientMedication).filter(
        PatientMedication.patient_id == patient.id,
        PatientMedication.status == 'active'
    ).all()
    
    return {
        "patient": {
            "id": patient.id,
            "mrn": patient.mrn,
            "first_name": patient.first_name,
            "last_name": patient.last_name,
            "date_of_birth": patient.date_of_birth.isoformat() if patient.date_of_birth else None,
            "gender": patient.gender,
            "blood_type": patient.blood_type,
            "height_cm": float(patient.height_cm) if patient.height_cm else None,
            "weight_kg": float(patient.weight_kg) if patient.weight_kg else None,
        },
        "medical_history": [
            {
                "id": h.id,
                "condition_type": h.condition_type,
                "condition_name": h.condition_name,
                "icd10_code": h.icd10_code,
                "severity": h.severity,
                "status": h.status,
                "onset_date": h.onset_date.isoformat() if h.onset_date else None,
                "notes": h.notes
            }
            for h in medical_history
        ],
        "vital_signs": {
            "heart_rate": vital_signs.heart_rate,
            "systolic_bp": vital_signs.systolic_bp,
            "diastolic_bp": vital_signs.diastolic_bp,
            "temperature_celsius": float(vital_signs.temperature_celsius) if vital_signs.temperature_celsius else None,
            "spo2": vital_signs.spo2,
            "recorded_at": vital_signs.recorded_at.isoformat()
        } if vital_signs else None,
        "medications": [
            {
                "id": m.id,
                "medication_name": m.medication_name,
                "dose": m.dose,
                "route": m.route,
                "frequency": m.frequency
            }
            for m in medications
        ]
    }

@app.post("/api/vital-signs")
def create_vital_signs(vitals: VitalSignsCreate, current_user: User = Depends(get_current_user), db = Depends(get_db)):
    map_value = None
    if vitals.systolic_bp and vitals.diastolic_bp:
        map_value = round((vitals.systolic_bp + 2 * vitals.diastolic_bp) / 3)
    
    db_vitals = PatientVitalsHistory(
        patient_id=vitals.patient_id,
        recorded_at=datetime.utcnow(),
        heart_rate=vitals.heart_rate,
        systolic_bp=vitals.systolic_bp,
        diastolic_bp=vitals.diastolic_bp,
        map=map_value,
        temperature_celsius=vitals.temperature_celsius,
        respiratory_rate=vitals.respiratory_rate,
        spo2=vitals.spo2,
        recorded_by=current_user.id
    )
    
    db.add(db_vitals)
    db.commit()
    
    return {"message": "Vital signs recorded"}

# ==================== FILE UPLOAD ====================

@app.post("/api/upload")
async def upload_file(
    file: UploadFile = File(...),
    file_type: str = None,
    patient_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db = Depends(get_db)
):
    """
    Upload a medical file (PDF, DOC, DOCX, images, etc.)
    
    Args:
        file: The file to upload
        file_type: Type of file - 'medical_report', 'lab_results', 'imaging', 'other'
        patient_id: Optional patient ID to associate with the file
    
    Returns:
        File URL and metadata
    """
    
    # Validate file
    if not file:
        raise HTTPException(status_code=400, detail="No file provided")
    
    # Check file extension
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"File type not allowed. Allowed types: {', '.join(ALLOWED_EXTENSIONS)}"
        )
    
    # Check file size
    file_content = await file.read()
    if len(file_content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Maximum size: {MAX_FILE_SIZE / (1024*1024):.0f} MB"
        )
    

    try:
        # Create a unique filename
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        random_suffix = os.urandom(4).hex()
        new_filename = f"{timestamp}_{random_suffix}{file_ext}"
        file_path = UPLOAD_DIR / new_filename

        # Save file
        with open(file_path, "wb") as f:
            f.write(file_content)

        # Create file URL
        file_url = f"/uploads/{new_filename}"

        # --- PDF Extraction and Save as Pre-Surgery Data ---
        extracted_text = None
        if file_ext == ".pdf" and patient_id:
            try:
                reader = PdfReader(str(file_path))
                extracted_text = "\n".join(page.extract_text() or "" for page in reader.pages)
                # Save as PatientMedicalHistory (example, adjust as needed)
                if extracted_text.strip():
                    pre_surg = PatientMedicalHistory(
                        patient_id=patient_id,
                        condition_type="pre_surgery_data",
                        condition_name="Pre-Surgery Data Extracted from PDF",
                        notes=extracted_text[:5000],  # Limit to 5000 chars
                        status="latest",
                        verified_by=current_user.id
                    )
                    db.add(pre_surg)
                    db.commit()
            except Exception as e:
                print(f"❌ PDF extraction failed: {e}")

        # If patient_id is provided and file_type is imaging, save to database
        if patient_id and file_type == "imaging":
            try:
                imaging_record = PatientImaging(
                    patient_id=patient_id,
                    study_date=datetime.utcnow(),
                    study_type=file_type or "Document",
                    study_name=file.filename,
                    report_url=file_url,
                    recorded_by=current_user.id
                )
                db.add(imaging_record)
                db.commit()
                return {
                    "status": "success",
                    "message": f"File {file.filename} uploaded successfully",
                    "file_url": file_url,
                    "file_name": file.filename,
                    "file_type": file_type,
                    "file_size": len(file_content),
                    "imaging_id": imaging_record.id,
                    "pdf_extracted": bool(extracted_text)
                }
            except Exception as e:
                print(f"⚠️ Error saving to database: {e}")
                # Still return success if file was saved
                return {
                    "status": "success",
                    "message": f"File {file.filename} uploaded successfully (not associated with patient)",
                    "file_url": file_url,
                    "file_name": file.filename,
                    "file_type": file_type,
                    "file_size": len(file_content),
                    "pdf_extracted": bool(extracted_text)
                }

        return {
            "status": "success",
            "message": f"File {file.filename} uploaded successfully",
            "file_url": file_url,
            "file_name": file.filename,
            "file_type": file_type,
            "file_size": len(file_content),
            "pdf_extracted": bool(extracted_text)
        }

    except Exception as e:
        print(f"❌ Upload error: {e}")
        raise HTTPException(status_code=500, detail=f"Upload failed: {str(e)}")

# Serve uploaded files
@app.get("/uploads/{filename}")
async def download_file(filename: str):
    """Download an uploaded file"""
    file_path = UPLOAD_DIR / filename
    
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    
    # Security check - ensure file is within uploads directory
    try:
        file_path.resolve().relative_to(UPLOAD_DIR.resolve())
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")
    
    with open(file_path, "rb") as f:
        return f.read()

# ==================== WEBSOCKET ====================

class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[str, WebSocket] = {}
    
    async def connect(self, user_id: str, websocket: WebSocket):
        await websocket.accept()
        self.active_connections[user_id] = websocket
        print(f"✅ WebSocket connected: {user_id}")
    
    def disconnect(self, user_id: str):
        if user_id in self.active_connections:
            del self.active_connections[user_id]
            print(f"❌ WebSocket disconnected: {user_id}")
    
    async def send_message(self, message: str, websocket: WebSocket):
        await websocket.send_text(message)

manager = ConnectionManager()

@app.websocket("/ws/voice-chat/{user_id}")
async def voice_chat_websocket(websocket: WebSocket, user_id: str):
    await manager.connect(user_id, websocket)
    
    db = SessionLocal()
    try:
        user = db.query(User).filter(User.email == user_id).first()
        
        if not user:
            await manager.send_message(json.dumps({"type": "error", "text": "User not found"}), websocket)
            return
        
        print(f"👤 User: {user.full_name} ({user.role})")
        
        await manager.send_message(json.dumps({
            "type": "welcome",
            "text": f"Welcome Dr. {user.full_name}. {user.role.title()} AI Assistant ready."
        }), websocket)
        
        current_patient_id = None

        # HIPAA de-identification session id (UNCHANGED): keeps the de-id mapping
        # stable across this connection. This is the de-id id, NOT the ADK
        # conversation id (which is per clinician+patient, built at message time).
        session_id = f"session_{user.id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        # ADK conversation sessions are one-per-clinician-per-patient and created
        # lazily on the first message (we need the patient id first), so there is
        # no connect-time agent session to spin up here anymore (Step 7).
        
        while True:
            try:
                data = await websocket.receive_text()
                message_data = json.loads(data)
                message_type = message_data.get("type")
                
                if message_type == "select_patient":
                    patient_id = message_data.get("patient_id")
                    current_patient_id = patient_id
                    
                    print(f"👤 Patient selected: ID {patient_id}")
                    
                    patient = db.query(Patient).filter(Patient.id == patient_id).first()
                    
                    if patient:
                        await manager.send_message(json.dumps({
                            "type": "patient_selected",
                            "text": f"Patient {patient.first_name} {patient.last_name} selected.",
                            "patient_id": patient_id
                        }), websocket)
                    else:
                        await manager.send_message(json.dumps({
                            "type": "error",
                            "text": "Patient not found"
                        }), websocket)
                
                elif message_type == "text":
                    if not current_patient_id:
                        await manager.send_message(json.dumps({
                            "type": "error",
                            "text": "Please select a patient first"
                        }), websocket)
                        continue
                    
                    user_text = message_data.get("text", "")
                    scenario_step = message_data.get("scenario_step")
                    print(f"🎤 {user.role}: '{user_text}'")
                    
                    patient = db.query(Patient).filter(Patient.id == current_patient_id).first()
                    
                    if not patient:
                        await manager.send_message(json.dumps({
                            "type": "error",
                            "text": "Patient not found"
                        }), websocket)
                        continue
                    
                    medical_history = db.query(PatientMedicalHistory).filter(
                        PatientMedicalHistory.patient_id == current_patient_id
                    ).all()
                    
                    vital_signs = db.query(PatientVitalsHistory).filter(
                        PatientVitalsHistory.patient_id == current_patient_id
                    ).order_by(PatientVitalsHistory.recorded_at.desc()).first()
                    
                    medications = db.query(PatientMedication).filter(
                        PatientMedication.patient_id == current_patient_id,
                        PatientMedication.status == 'active'
                    ).all()
                    
                    imaging = db.query(PatientImaging).filter(
                        PatientImaging.patient_id == current_patient_id
                    ).order_by(PatientImaging.study_date.desc()).first()
                    
                    patient_data = {
                        "patient": {
                            "first_name": patient.first_name,
                            "last_name": patient.last_name,
                            "date_of_birth": patient.date_of_birth,
                            "gender": patient.gender,
                            "blood_type": patient.blood_type,
                            "height_cm": float(patient.height_cm) if patient.height_cm else None,
                            "weight_kg": float(patient.weight_kg) if patient.weight_kg else None,
                            "bsa": float(patient.bsa) if patient.bsa else None,
                        },
                        "medical_history": [
                            {
                                "condition_type": h.condition_type,
                                "condition_name": h.condition_name,
                                "icd10_code": h.icd10_code,
                                "severity": h.severity,
                                "status": h.status,
                                "onset_date": h.onset_date,
                                "notes": h.notes
                            }
                            for h in medical_history
                        ],
                        "vital_signs": {
                            "heart_rate": vital_signs.heart_rate,
                            "systolic_bp": vital_signs.systolic_bp,
                            "diastolic_bp": vital_signs.diastolic_bp,
                            "map": vital_signs.map,
                            "temperature_celsius": float(vital_signs.temperature_celsius) if vital_signs.temperature_celsius else None,
                            "spo2": vital_signs.spo2,
                            "respiratory_rate": vital_signs.respiratory_rate,
                            "recorded_at": vital_signs.recorded_at
                        } if vital_signs else None,
                        "medications": [
                            {
                                "medication_name": m.medication_name,
                                "generic_name": m.generic_name,
                                "dose": m.dose,
                                "route": m.route,
                                "frequency": m.frequency,
                                "indication": m.indication,
                                "start_date": m.start_date
                            }
                            for m in medications
                        ],
                        "imaging": {
                            "study_type": imaging.study_type,
                            "study_date": imaging.study_date,
                            "findings": imaging.findings,
                            "ejection_fraction": float(imaging.ejection_fraction) if imaging.ejection_fraction else None,
                            "aortic_valve_area": float(imaging.aortic_valve_area) if imaging.aortic_valve_area else None,
                            "mitral_valve_area": float(imaging.mitral_valve_area) if imaging.mitral_valve_area else None
                        } if imaging else None
                    }
                    
                    try:
                        deidentifier = HIPAADeidentifier()
                        deidentified_data = deidentifier.deidentify_patient_data(patient_data, session_id=session_id)
                        
                        print(f"✅ De-identified: Age {deidentified_data.get('age')}")
                        
                    except Exception as e:
                        print(f"❌ De-identification error: {e}")
                        await manager.send_message(json.dumps({
                            "type": "error",
                            "text": "Data processing error"
                        }), websocket)
                        continue
                    
                    agent = pick_agent(user.role)
                    if not agent:
                        await manager.send_message(json.dumps({
                            "type": "error",
                            "text": f"AI assistant not available for {user.role}"
                        }), websocket)
                        continue

                    try:
                        print(f"🤖 Routing to {user.role} GPT (ADK)...")

                        # Inject scenario_step so the agent can filter vitals by timeline
                        if scenario_step is not None:
                            deidentified_data["scenario_step"] = scenario_step
                            deidentified_data["patient_id"] = current_patient_id

                        # One ADK conversation per clinician+patient (survives restarts),
                        # created on first use. user_id/session_id must match the session.
                        adk_user_id = str(user.id)
                        adk_session_id = make_session_id(user.id, current_patient_id)
                        await get_or_create_session(user.id, current_patient_id)

                        # Seed per-encounter state the tools read: resolve_patient_weight
                        # pulls weight_kg from state; patient_id scopes patient lookups.
                        state_delta = {"patient_id": current_patient_id}
                        seed_weight = deidentified_data.get("weight_kg")  # de-id output is flat (top-level weight_kg), not nested under "patient"
                        if seed_weight is not None:
                            state_delta["weight_kg"] = seed_weight

                        # Fresh Runner over the shared session service + role specialist.
                        runner = Runner(
                            app_name=APP_NAME,
                            agent=agent,
                            session_service=get_session_service(),
                        )

                        # Hand the de-identified context + question to the specialist as
                        # one user turn; keep only the final reply (single response, as before).
                        prompt = (
                            "De-identified patient context (JSON):\n"
                            f"{json.dumps(deidentified_data, default=str)}\n\n"
                            f"{user.role.title()} question: {user_text}"
                        )
                        new_message = adk_types.Content(
                            role="user", parts=[adk_types.Part(text=prompt)]
                        )

                        final_text = ""
                        async for event in runner.run_async(
                            user_id=adk_user_id,
                            session_id=adk_session_id,
                            new_message=new_message,
                            state_delta=state_delta,
                        ):
                            if event.is_final_response() and event.content and event.content.parts:
                                final_text = "".join(
                                    p.text for p in event.content.parts if p.text
                                )

                        result = {
                            "type": "ai_response",
                            "text": final_text or "I apologize, please rephrase your question.",
                            "agent_type": agent.name,
                            "timestamp": datetime.now().isoformat(),
                        }
                        await manager.send_message(json.dumps(result), websocket)

                    except Exception as e:
                        print(f"❌ AI Error: {e}")
                        import traceback
                        traceback.print_exc()
                        await manager.send_message(json.dumps({
                            "type": "error",
                            "text": "AI error. Try again."
                        }), websocket)
                
            except WebSocketDisconnect:
                manager.disconnect(user_id)
                break
            except Exception as e:
                print(f"❌ WS Error: {e}")
    
    finally:
        db.close()
        manager.disconnect(user_id)

# ==================== HEALTH ====================

@app.get("/")
def read_root():
    return {"message": "Cardica GPT API", "version": "1.0.0", "status": "running"}

@app.get("/health")
def health_check():
    return {"status": "healthy"}

# ==================== RUN ====================

if __name__ == "__main__":
    import uvicorn
    print("\n" + "="*70)
    print("🚀 Cardiac GPT Backend - Multi-Agent System")
    print("="*70)
    print(f"📍 API: http://localhost:8000")
    print(f"📖 Docs: http://localhost:8000/docs")
    print(f"🔌 WS: ws://localhost:8000/ws/voice-chat/{{email}}")
    print(f"🤖 Agents: Surgeon GPT + Anesthesia GPT")
    print("="*70 + "\n")
    
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)