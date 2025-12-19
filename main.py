from fastapi import FastAPI, HTTPException, Depends, status
from sqlalchemy.orm import Session
from sqlalchemy import func, and_
from database import engine, Base, get_db
from models import User, Complaint, EmployeeStats
from schemas import *
import requests
from auth import *
from datetime import datetime, timedelta
from typing import Optional, List

app = FastAPI(title="India Post Complaint System")

# Create tables
Base.metadata.create_all(bind=engine)

AI_SERVICE_URL = "http://localhost:8001/ai/classify"
DEPARTMENTS = ["Parcel Delivery", "Post Office", "Logistics", "Customer Support"]

def call_ai_service(complaint_text: str) -> dict:
    """Call Person 1's AI service"""
    try:
        response = requests.post(AI_SERVICE_URL, json={"complaint_text": complaint_text}, timeout=10)
        response.raise_for_status()
        return response.json()
    except Exception as e:
        print(f"AI service error: {e}")
        return {"department": "Customer Support", "priority": "medium", "department_confidence": 0.5, "priority_confidence": 0.5}

def assign_employee(db: Session, department: str) -> Optional[int]:
    """Priority scheduling: least workload + no violations"""
    employee = db.query(User.id, User.department, 
                       func.coalesce(EmployeeStats.active_complaints, 0).label('active'),
                       func.coalesce(EmployeeStats.violations, 0).label('violations')) \
                .outerjoin(EmployeeStats, User.id == EmployeeStats.employee_id) \
                .filter(User.role == "EMPLOYEE", User.department == department) \
                .order_by(func.coalesce(EmployeeStats.violations, 0).asc(),
                         func.coalesce(EmployeeStats.active_complaints, 0).asc()) \
                .first()
    return employee.id if employee else None

def update_employee_stats(db: Session, employee_id: int, resolved: bool = False):
    """Update employee statistics"""
    stats = db.query(EmployeeStats).filter(EmployeeStats.employee_id == employee_id).first()
    if not stats:
        stats = EmployeeStats(employee_id=employee_id)
        db.add(stats)
        db.commit()
    
    if resolved:
        stats.total_resolved += 1
    
    # Recalculate active complaints
    active_complaints = db.query(Complaint).filter(
        Complaint.assigned_employee_id == employee_id,
        Complaint.status != "RESOLVED"
    ).count()
    stats.active_complaints = active_complaints
    
    db.commit()

@app.post("/signup", response_model=UserResponse)
def signup(payload: SignupRequest, db: Session = Depends(get_db)):
    if payload.password != payload.confirm_password:
        raise HTTPException(status_code=400, detail="Passwords don't match")
    
    if db.query(User).filter(User.email == payload.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")
    
    role = payload.role.upper()
    if role not in ["USER", "EMPLOYEE", "ADMIN"]:
        raise HTTPException(status_code=400, detail="Invalid role")
    
    if role == "EMPLOYEE" and (not payload.department or payload.department not in DEPARTMENTS):
        raise HTTPException(status_code=400, detail=f"Department must be one of: {DEPARTMENTS}")
    
    hashed_pw = hash_password(payload.password)
    user = User(
        name=payload.name,
        email=payload.email,
        phone=payload.phone,
        password=hashed_pw,
        role=role,
        department=payload.department
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    
    # Create employee stats if employee
    if role == "EMPLOYEE":
        stats = EmployeeStats(employee_id=user.id)
        db.add(stats)
        db.commit()
    
    return user

@app.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email).first()
    if not user or not verify_password(payload.password, user.password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.email}, expires_delta=access_token_expires
    )
    return {"access_token": access_token, "token_type": "bearer", "user": UserResponse.from_orm(user)}

@app.post("/complaints", response_model=ComplaintResponse)
def create_complaint(payload: ComplaintCreate, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "USER":
        raise HTTPException(status_code=403, detail="Only users can create complaints")
    
    ai_result = call_ai_service(payload.complaint_text)
    
    assigned_employee_id = assign_employee(db, ai_result["department"]) if ai_result["department_confidence"] > 0.4 else None
    
    complaint = Complaint(
        user_id=current_user.id,
        complaint_text=payload.complaint_text,
        department=ai_result["department"],
        priority=ai_result["priority"],
        priority_confidence=ai_result["priority_confidence"],
        department_confidence=ai_result["department_confidence"],
        requires_human_review=assigned_employee_id is None
    )
    
    if assigned_employee_id:
        complaint.assigned_employee_id = assigned_employee_id
        update_employee_stats(db, assigned_employee_id)
    
    db.add(complaint)
    db.commit()
    db.refresh(complaint)
    return complaint

@app.get("/complaints/user/{user_id}", response_model=List[ComplaintResponse])
def get_user_complaints(user_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.id != user_id and current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Not authorized")
    return db.query(Complaint).filter(Complaint.user_id == user_id).all()

@app.get("/complaints/employee/{employee_id}", response_model=List[ComplaintResponse])
def get_employee_complaints(employee_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.id != employee_id and current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Not authorized")
    return db.query(Complaint).filter(Complaint.assigned_employee_id == employee_id).all()

@app.patch("/complaints/{complaint_id}/status")
def update_complaint_status(complaint_id: int, payload: ComplaintUpdate, 
                          current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    complaint = db.query(Complaint).filter(Complaint.id == complaint_id).first()
    if not complaint:
        raise HTTPException(status_code=404, detail="Complaint not found")
    
    if complaint.assigned_employee_id != current_user.id and current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Not authorized")
    
    old_status = complaint.status
    complaint.status = payload.status
    complaint.updated_at = datetime.utcnow()
    
    if payload.status == "RESOLVED" and complaint.assigned_employee_id:
        update_employee_stats(db, complaint.assigned_employee_id, resolved=True)
    
    db.commit()
    return {"message": "Status updated"}
# ... (keep everything same until leaderboard endpoint)

@app.get("/leaderboard", response_model=List[LeaderboardEntry])
def get_leaderboard(department: Optional[str] = None, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    query = db.query(
        User.id, User.name, User.department,
        func.coalesce(EmployeeStats.total_resolved, 0).label('total_resolved'),
        func.coalesce(EmployeeStats.active_complaints, 0).label('active_complaints'),
        EmployeeStats.avg_resolution_time,
        func.coalesce(EmployeeStats.violations, 0).label('violations')
    ).outerjoin(EmployeeStats, User.id == EmployeeStats.employee_id) \
     .filter(User.role == "EMPLOYEE")
    
    if department:
        query = query.filter(User.department == department)
    
    results = query.order_by(
        func.coalesce(EmployeeStats.violations, 0).asc(),
        func.coalesce(EmployeeStats.total_resolved, 0).desc()
    ).all()
    
    # FIXED: Proper leaderboard serialization
    leaderboard = []
    for i, result in enumerate(results):
        leaderboard.append({
            "employee_id": result.id,
            "name": result.name,
            "department": result.department,
            "total_resolved": result.total_resolved,
            "active_complaints": result.active_complaints,
            "avg_resolution_time": result.avg_resolution_time,
            "violations": result.violations,
            "rank": i + 1
        })
    return leaderboard

# ... rest of the code stays the same


@app.get("/admin/dashboard", response_model=AdminDashboard)
def admin_dashboard(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Admin only")
    
    total = db.query(Complaint).count()
    pending = db.query(Complaint).filter(Complaint.status == "PENDING").count()
    in_progress = db.query(Complaint).filter(Complaint.status == "IN_PROGRESS").count()
    resolved = db.query(Complaint).filter(Complaint.status == "RESOLVED").count()
    
    overdue = db.query(Complaint).filter(
        Complaint.priority == "high",
        Complaint.status != "RESOLVED",
        Complaint.created_at < datetime.utcnow() - timedelta(hours=24)
    ).count()
    
    emp_by_dept = db.query(User.department, func.count()).filter(User.role == "EMPLOYEE").group_by(User.department).all()
    emp_dict = {dept: count for dept, count in emp_by_dept}
    
    return AdminDashboard(
        total_complaints=total,
        pending=pending,
        in_progress=in_progress,
        resolved=resolved,
        overdue=overdue,
        employees_by_dept=emp_dict,
        high_priority_violations=overdue
    )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
