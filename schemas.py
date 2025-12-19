from pydantic import BaseModel, EmailStr, constr
from typing import Optional, Annotated

class SignupRequest(BaseModel):
    name: str
    email: EmailStr
    phone: str
    password: Annotated[str, constr(min_length=6)]
    role: str  # USER / EMPLOYEE / ADMIN
    state: str
    district: str
    department: Optional[str] = None

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class UserResponse(BaseModel):
    id: int
    name: str
    email: str
    role: str
    state: str
    district: str
    department: Optional[str] = None

    class Config:
        orm_mode = True
