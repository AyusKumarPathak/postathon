from sqlalchemy import Column, Integer, String, Float, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import relationship
from database import Base
import datetime

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    phone = Column(String, nullable=False)
    password = Column(String, nullable=False)
    role = Column(String, nullable=False)  # USER, EMPLOYEE, ADMIN
    department = Column(String, nullable=True)  # For employees only
    
    # FIXED: Explicit foreign_keys for relationships
    complaints = relationship("Complaint", back_populates="user", foreign_keys="Complaint.user_id")
    assigned_complaints = relationship("Complaint", back_populates="assigned_employee", foreign_keys="Complaint.assigned_employee_id")

class Complaint(Base):
    __tablename__ = "complaints"
    
    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    complaint_text = Column(String, nullable=False)
    department = Column(String, nullable=False)
    priority = Column(String, nullable=False)  # high, medium, low
    priority_confidence = Column(Float)
    department_confidence = Column(Float)
    status = Column(String, default="PENDING")  # PENDING, IN_PROGRESS, RESOLVED
    assigned_employee_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)
    requires_human_review = Column(Boolean, default=False)
    
    # FIXED: Explicit foreign_keys for relationships
    user = relationship("User", foreign_keys=[user_id], back_populates="complaints")
    assigned_employee = relationship("User", foreign_keys=[assigned_employee_id], back_populates="assigned_complaints")

class EmployeeStats(Base):
    __tablename__ = "employee_stats"
    employee_id = Column(Integer, ForeignKey("users.id"), primary_key=True)
    total_resolved = Column(Integer, default=0)
    active_complaints = Column(Integer, default=0)
    avg_resolution_time = Column(Float)
    violations = Column(Integer, default=0)  # Priority violation count
    
    employee = relationship("User")
