from fastapi import FastAPI, HTTPException, Depends
from sqlalchemy.orm import Session
from database import engine, Base, get_db
from models import User
from schemas import SignupRequest, LoginRequest, UserResponse
from auth import hash_password, verify_password
import json

app = FastAPI(title="India Post-Style Complaint System")

# Create tables
Base.metadata.create_all(bind=engine)

# Load states & districts
with open("india_states_districts.json") as f:
    STATE_DISTRICT = json.load(f)

DEPARTMENTS = ["Parcel Delivery", "Post Office", "Logistics", "Customer Support"]

@app.post("/signup", response_model=UserResponse)
def signup(payload: SignupRequest, db: Session = Depends(get_db)):
    # Validate role
    role = payload.role.upper()
    if role not in ["USER", "EMPLOYEE", "ADMIN"]:
        raise HTTPException(status_code=400, detail="Invalid role")

    # Validate email uniqueness
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")

    # Validate state & district
    if payload.state not in STATE_DISTRICT or payload.district not in STATE_DISTRICT[payload.state]:
        raise HTTPException(status_code=400, detail="Invalid state or district")

    # Employee must provide department
    if role == "EMPLOYEE":
        if not payload.department or payload.department not in DEPARTMENTS:
            raise HTTPException(status_code=400, detail=f"Department required: {DEPARTMENTS}")
    else:
        payload.department = None

    # Hash password
    hashed_pw = hash_password(payload.password)

    # Create user
    user = User(
        name=payload.name,
        email=payload.email,
        phone=payload.phone,
        password=hashed_pw,
        role=role,
        department=payload.department,
        state=payload.state,
        district=payload.district
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user

@app.post("/login", response_model=UserResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    return user
