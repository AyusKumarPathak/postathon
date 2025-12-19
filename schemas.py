from pydantic import BaseModel, EmailStr, constr
from typing import Optional, List, Dict, Any
from datetime import datetime

class SignupRequest(BaseModel):
    name: str
    email: EmailStr
    phone: str
    password: constr(min_length=6)
    confirm_password: str
    role: str  # USER, EMPLOYEE, ADMIN
    department: Optional[str] = None

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    phone: str
    role: str
    department: Optional[str] = None

    class Config:
        from_attributes = True  # Updated for Pydantic v2

class ComplaintCreate(BaseModel):
    complaint_text: str

class ComplaintResponse(BaseModel):
    id: int
    complaint_text: str
    department: str
    priority: str
    priority_confidence: Optional[float]
    department_confidence: Optional[float]
    status: str
    assigned_employee_id: Optional[int]
    created_at: datetime
    requires_human_review: bool

    class Config:
        from_attributes = True

class ComplaintUpdate(BaseModel):
    status: str  # IN_PROGRESS, RESOLVED

class LeaderboardEntry(BaseModel):
    employee_id: int
    name: str
    department: str
    total_resolved: int
    active_complaints: int
    avg_resolution_time: Optional[float]
    violations: int
    rank: int

class AdminDashboard(BaseModel):
    total_complaints: int
    pending: int
    in_progress: int
    resolved: int
    overdue: int
    employees_by_dept: Dict[str, int]
    high_priority_violations: int
