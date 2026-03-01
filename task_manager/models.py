from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

# -- Core Models --
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(150), unique=True, nullable=False)
    password = db.Column(db.String(150), nullable=False)
    role = db.Column(db.String(50), nullable=False, default='Employee') # Super Admin, HR Admin, Dept Head, Employee
    
    # Profile Details
    full_name = db.Column(db.String(150))
    staff_id = db.Column(db.String(50), unique=True)
    email = db.Column(db.String(150))
    phone = db.Column(db.String(20))
    designation = db.Column(db.String(100))
    department = db.Column(db.String(100)) # Sales, Accounts, Service, HR
    joining_date = db.Column(db.Date)
    
    # Hierarchy
    manager_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    manager = db.relationship('User', remote_side=[id], backref='subordinates')

    # Status
    is_active = db.Column(db.Boolean, default=True)

class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=True)
    status = db.Column(db.String(50), default='Pending') 
    priority = db.Column(db.String(20), default='Medium')
    due_date = db.Column(db.DateTime, nullable=True)
    transfer_reason = db.Column(db.String(200)) # If transferred
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    assigned_to_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    assigned_to_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    assigned_to = db.relationship('User', backref=db.backref('tasks', lazy=True), foreign_keys=[assigned_to_id])
    department = db.Column(db.String(100)) # For Pool Tasks filtering

# -- HR Modules --

# M1: Recruitment
class Candidate(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100))
    phone = db.Column(db.String(20))
    applied_role = db.Column(db.String(100))
    status = db.Column(db.String(50), default='Applied') # Applied, Shortlisted, Interviewed, Selected, Rejected
    resume_path = db.Column(db.String(300))
    interview_date = db.Column(db.DateTime)
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# M3: Attendance
class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    date = db.Column(db.Date, nullable=False)
    clock_in = db.Column(db.DateTime)
    clock_out = db.Column(db.DateTime)
    status = db.Column(db.String(20)) # Present, Absent, Half-Day, Late
    user = db.relationship('User', backref='attendance_records')

# M4: Leave
class Leave(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    leave_type = db.Column(db.String(50)) # Casual, Sick, Paid, Unpaid
    start_date = db.Column(db.Date, nullable=False)
    end_date = db.Column(db.Date, nullable=False)
    reason = db.Column(db.Text)
    status = db.Column(db.String(50), default='Pending') # Pending, Recommended, Approved, Rejected
    manager_remark = db.Column(db.Text)
    hr_remark = db.Column(db.Text)
    user = db.relationship('User', backref='leave_applications')

# M5: Payroll
class Payroll(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    month = db.Column(db.String(20)) # e.g., "October 2023"
    basic_salary = db.Column(db.Float)
    incentives = db.Column(db.Float, default=0.0)
    deductions = db.Column(db.Float, default=0.0)
    net_salary = db.Column(db.Float)
    status = db.Column(db.String(50), default='Draft') # Draft, Approved, Paid
    generated_at = db.Column(db.DateTime, default=datetime.utcnow)
    user = db.relationship('User', backref='payrolls')

# M6: Paserformance
class PerformanceReview(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    month = db.Column(db.String(20))
    rating = db.Column(db.Integer) # 1-5
    feedback = db.Column(db.Text)
    reviewer_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# M9: Documents
class Document(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    doc_type = db.Column(db.String(50)) # Aadhaar, PAN, Offer Letter
    file_path = db.Column(db.String(300))
    uploaded_at = db.Column(db.DateTime, default=datetime.utcnow)

# -- Automation Modules (Phase 2) --

class TaskTemplate(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(50)) # Optional if assigned to specific user
    assigned_to_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True) # Specific user
    time_slot = db.Column(db.String(50)) # e.g., '10:00 - 12:00'
    target = db.Column(db.String(100)) # e.g., '50 Calls'
    frequency = db.Column(db.String(20), default='Daily') # Daily, Monthly
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    assigned_to = db.relationship('User', backref='templates')

class DailyTask(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    template_id = db.Column(db.Integer, db.ForeignKey('task_template.id'))
    date = db.Column(db.Date, nullable=False)
    status = db.Column(db.String(20), default='Pending') # Pending, In Progress, Completed, Missed, On Leave
    proof_data = db.Column(db.String(300)) # Text summary or file path
    remarks = db.Column(db.Text)
    transfer_reason = db.Column(db.String(200)) # Reason for transfer
    started_at = db.Column(db.DateTime)
    completed_at = db.Column(db.DateTime)
    
    user = db.relationship('User', backref='daily_tasks')
    template = db.relationship('TaskTemplate')
