# backend/schemas.py
from pydantic import BaseModel, EmailStr, validator
from typing import Optional
from datetime import datetime

# ==================== USER SCHEMAS ====================

class UserSignup(BaseModel):
    email: EmailStr
    password: str
    full_name: str
    role: str
    
    @validator('role')
    def validate_role(cls, v):
        allowed_roles = ['surgeon', 'anesthesiologist', 'perfusionist', 'admin']
        if v.lower() not in allowed_roles:
            raise ValueError(f'Role must be one of: {", ".join(allowed_roles)}')
        return v.lower()
    
    @validator('password')
    def validate_password(cls, v):
        if len(v) < 8:
            raise ValueError('Password must be at least 8 characters long')
        return v

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: int  # ✅ Changed from uuid.UUID to int
    email: str
    full_name: Optional[str]
    role: str
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

class Token(BaseModel):
    access_token: str
    token_type: str
    user_info: UserResponse