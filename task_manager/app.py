from flask import Flask, render_template, redirect, url_for, request, flash, session
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from models import db, User, Task, Candidate, Attendance, Leave, Payroll, Document, PerformanceReview, TaskTemplate, DailyTask
import os
from datetime import datetime

app = Flask(__name__)
app.config['SECRET_KEY'] = 'your_secret_key_here_secure_it'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///task_manager.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'

# Ensure upload directory exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

db.init_app(app)
login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Initialize Database & Default Admin
with app.app_context():
    db.create_all()
    if not User.query.filter_by(username='admin').first():
        hashed_password = generate_password_hash('admin123', method='pbkdf2:sha256')
        admin = User(username='admin', password=hashed_password, role='Super Admin', full_name='System Owner')
        db.session.add(admin)
        db.session.commit()
        print("Super Admin created!")

# --- Decorators for Role Access ---
def role_required(roles):
    def decorator(f):
        def wrapped(*args, **kwargs):
            if current_user.role not in roles:
                flash('Access Denied: You do not have permission.', 'error')
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        wrapped.__name__ = f.__name__
        return login_required(wrapped)
    return decorator

# --- Routes ---

@app.route('/')
def home():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password, password):
            login_user(user)
            if user.role == 'Super Admin':
                return redirect(url_for('admin_dashboard'))
            elif user.role == 'HR Admin':
                return redirect(url_for('hr_dashboard'))
            elif user.role == 'Dept Head':
                return redirect(url_for('dept_dashboard'))
            else:
                return redirect(url_for('user_dashboard'))
        else:
            flash('Login Failed. Check credentials.', 'error')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# --- Dashboards ---

@app.route('/dashboard')
@login_required
def dashboard():
    if current_user.role == 'Super Admin':
        return redirect(url_for('admin_dashboard'))
    elif current_user.role == 'HR Admin':
        return redirect(url_for('hr_dashboard'))
    elif current_user.role == 'Dept Head':
        return redirect(url_for('dept_dashboard'))
    else:
        return redirect(url_for('user_dashboard'))

@app.route('/admin')
@role_required(['Super Admin'])
def admin_dashboard():
    users = User.query.all()
    tasks = Task.query.all()
    
    # Fetch Today's Daily Tasks for Global View
    today = datetime.today().date()
    daily_tasks = DailyTask.query.filter_by(date=today).all()
    
    return render_template('admin_dashboard.html', users=users, tasks=tasks, daily_tasks=daily_tasks)

@app.route('/hr')
@role_required(['Super Admin', 'HR Admin'])
def hr_dashboard():
    candidates = Candidate.query.all()
    leaves = Leave.query.filter_by(status='Pending').all()
    users = User.query.all()
    return render_template('hr_dashboard.html', candidates=candidates, leaves=leaves, users=users)

@app.route('/department')
@role_required(['Super Admin', 'Dept Head'])
def dept_dashboard():
    # Determine Department
    dept_name = current_user.department
    
    # If Super Admin, show everything OR a dropdown (For now, let's show all or filtered if arg provided)
    if current_user.role == 'Super Admin':
        dept_arg = request.args.get('dept')
        if dept_arg:
            dept_name = dept_arg
        else:
            # If no dept specified, maybe redirect to Admin Dashboard or show "Select Dept"
            # For simplicity, let's default to 'Sales' or show nothing relevant
            pass 

    # Fetch Department Data
    if dept_name:
        dept_users = User.query.filter_by(department=dept_name).all()
        dept_user_ids = [u.id for u in dept_users]
        
        today = datetime.today().date()
        daily_tasks = DailyTask.query.filter(DailyTask.user_id.in_(dept_user_ids), DailyTask.date == today).all()
        leaves = Leave.query.filter(Leave.user_id.in_(dept_user_ids), Leave.status == 'Pending').all()
    else:
        # Fallback for Super Admin without specific dept view
        dept_users = User.query.all()
        daily_tasks = DailyTask.query.filter_by(date=datetime.today().date()).all()
        leaves = Leave.query.all()
        dept_name = "All Departments (Super Admin View)"

    return render_template('dept_dashboard.html', dept_name=dept_name, staff=dept_users, tasks=daily_tasks, leaves=leaves)


# Helper to generate tasks for a specific user
def ensure_todays_tasks(user):
    today = datetime.today().date()
    templates = TaskTemplate.query.all()
    
    for temp in templates:
        # Check if template applies to user
        is_relevant = False
        if temp.assigned_to_id == user.id:
            is_relevant = True
        elif temp.role and temp.role == user.role:
            is_relevant = True
            
        if is_relevant:
            # Check for Duplicate
            exists = DailyTask.query.filter_by(user_id=user.id, template_id=temp.id, date=today).first()
            if exists: continue

            # CHECK LEAVE STATUS
            on_leave = Leave.query.filter(
                Leave.user_id == user.id,
                Leave.status == 'Approved',
                Leave.start_date <= today,
                Leave.end_date >= today
            ).first()
            
            status = 'Pending'
            if on_leave:
                status = 'On Leave'
            
            daily_task = DailyTask(user_id=user.id, template_id=temp.id, date=today, status=status)
            db.session.add(daily_task)
    
    db.session.commit()

@app.route('/user')
@login_required
def user_dashboard():
    tasks = Task.query.filter_by(assigned_to_id=current_user.id).all()
    my_leaves = Leave.query.filter_by(user_id=current_user.id).all()
    attendance = Attendance.query.filter_by(user_id=current_user.id).order_by(Attendance.date.desc()).limit(5).all()
    
    # Ensure Daily Tasks are generated for this user
    ensure_todays_tasks(current_user)
    
    today = datetime.today().date()
    daily_tasks = DailyTask.query.filter_by(user_id=current_user.id, date=today).all()
    
    # Get all users for transfer dropdown
    all_users = User.query.filter(User.id != current_user.id).all()
    
    # Get Pool Tasks (Unassigned for my department)
    pool_tasks = Task.query.filter_by(status='Unassigned', department=current_user.department).all()
    
    today_date = datetime.today().strftime('%d %B %Y')

    return render_template('user_dashboard.html', tasks=tasks, leaves=my_leaves, attendance=attendance, daily_tasks=daily_tasks, users=all_users, today_date=today_date, pool_tasks=pool_tasks)

# --- HR Modules Implementation ---

# M1: Recruitment
@app.route('/recruitment')
@role_required(['Super Admin', 'HR Admin'])
def recruitment():
    candidates = Candidate.query.all()
    return render_template('recruitment.html', candidates=candidates)

@app.route('/add_candidate', methods=['POST'])
@role_required(['Super Admin', 'HR Admin'])
def add_candidate():
    name = request.form.get('name')
    role = request.form.get('role')
    # File upload logic would go here
    new_candidate = Candidate(name=name, applied_role=role)
    db.session.add(new_candidate)
    db.session.commit()
    flash('Candidate added!', 'success')
    return redirect(url_for('recruitment'))

@app.route('/update_candidate/<int:id>', methods=['POST'])
@role_required(['Super Admin', 'HR Admin'])
def update_candidate(id):
    candidate = Candidate.query.get_or_404(id)
    candidate.status = request.form.get('status')
    db.session.commit()
    return redirect(url_for('recruitment'))

# M2: Staff Management (Add User)
@app.route('/add_staff', methods=['POST'])
@role_required(['Super Admin', 'HR Admin'])
def add_staff():
    username = request.form.get('username')
    password = request.form.get('password')
    full_name = request.form.get('full_name')
    role = request.form.get('role')
    dept = request.form.get('department')
    
    if User.query.filter_by(username=username).first():
        flash('Username exists.', 'error')
    else:
        hashed = generate_password_hash(password, method='pbkdf2:sha256')
        new_user = User(username=username, password=hashed, role=role, full_name=full_name, department=dept)
        db.session.add(new_user)
        db.session.commit()
        flash('Staff created successfully!', 'success')
    return redirect(url_for('hr_dashboard'))

# M3: Attendance
@app.route('/attendance')
@login_required
def attendance():
    today = datetime.today().date()
    record = Attendance.query.filter_by(user_id=current_user.id, date=today).first()
    return render_template('attendance.html', record=record)

@app.route('/clock_in', methods=['POST'])
@login_required
def clock_in():
    today = datetime.today().date()
    if Attendance.query.filter_by(user_id=current_user.id, date=today).first():
        flash('Already clocked in today!', 'warning')
    else:
        new_attend = Attendance(user_id=current_user.id, date=today, clock_in=datetime.now(), status='Present')
        db.session.add(new_attend)
        db.session.commit()
        flash('Clocked In successfully!', 'success')
    return redirect(url_for('attendance'))

@app.route('/clock_out', methods=['POST'])
@login_required
def clock_out():
    today = datetime.today().date()
    record = Attendance.query.filter_by(user_id=current_user.id, date=today).first()
    if record and not record.clock_out:
        record.clock_out = datetime.now()
        db.session.commit()
        flash('Clocked Out successfully!', 'success')
    else:
        flash('Cannot clock out. Either not clocked in or already out.', 'error')
    return redirect(url_for('attendance'))

# M4: Leave
@app.route('/apply_leave', methods=['POST'])
@login_required
def apply_leave():
    l_type = request.form.get('type')
    start = datetime.strptime(request.form.get('start_date'), '%Y-%m-%d').date()
    end = datetime.strptime(request.form.get('end_date'), '%Y-%m-%d').date()
    reason = request.form.get('reason')
    
    new_leave = Leave(user_id=current_user.id, leave_type=l_type, start_date=start, end_date=end, reason=reason)
    db.session.add(new_leave)
    db.session.commit()
    flash('Leave application submitted!', 'success')
    return redirect(url_for('user_dashboard'))

@app.route('/approve_leave/<int:id>', methods=['POST'])
@role_required(['Super Admin', 'HR Admin', 'Dept Head'])
def approve_leave(id):
    leave = Leave.query.get_or_404(id)
    action = request.form.get('action') # Approve/Reject
    leave.status = action
    db.session.commit()
    return redirect(url_for('hr_dashboard'))

# --- Task Management Routes (Unified) ---
@app.route('/create_task', methods=['POST'])
@login_required # Opened from role_required to all logged in
def create_task():
    # Helper: Check permissions
    # If Employee, can ONLY assign to Self
    assigned_to_id = request.form.get('assigned_to')
    
    if current_user.role == 'Employee':
        if int(assigned_to_id) != current_user.id:
            flash("Employees can only create tasks for themselves.", "error")
            return redirect(url_for('user_dashboard'))

    # Common Fields
    title = request.form.get('title') # Task Name
    assigned_to_id = request.form.get('assigned_to')
    time_slot = request.form.get('time_slot') # End Time / Slot
    frequency = request.form.get('frequency') # One Time, Daily, Monthly
    
    # Logic
    if frequency == 'One Time':
        # Create Standard Project Task
        due_date = None
        if time_slot:
            # Try parsing date, else keep null or handle strictly
            try:
                due_date = datetime.strptime(time_slot, '%Y-%m-%d')
            except:
                pass 
                
        new_task = Task(title=title, description=f"Target: {request.form.get('target')}", 
                        assigned_to_id=assigned_to_id, priority='Medium', due_date=due_date)
        db.session.add(new_task)
        flash('One-time Task Assigned!', 'success')
        
    else:
        # Create Routine Template (Daily/Monthly)
        new_template = TaskTemplate(name=title, role=None, assigned_to_id=assigned_to_id, 
                                    time_slot=time_slot, target=request.form.get('target'), frequency=frequency)
        db.session.add(new_template)
        db.session.commit() # Commit to get ID
        
        # Auto-generate for today immediately so it shows up
        today = datetime.today().date()
        
        # Check Leave
        on_leave = Leave.query.filter(
            Leave.user_id == assigned_to_id,
            Leave.status == 'Approved',
            Leave.start_date <= today,
            Leave.end_date >= today
        ).first()
        
        status = 'Pending'
        if on_leave: status = 'On Leave'
        
        daily_task = DailyTask(user_id=assigned_to_id, template_id=new_template.id, date=today, status=status)
        db.session.add(daily_task)
        
        flash(f'{frequency} Routine Created & Assigned for Today!', 'success')

    db.session.commit()
    return redirect(url_for('admin_dashboard'))

@app.route('/update_task/<int:task_id>', methods=['POST'])
@login_required
def update_task(task_id):
    task = Task.query.get_or_404(task_id)
    if task.assigned_to_id != current_user.id:
        flash('Unauthorized!', 'error')
        return redirect(url_for('user_dashboard'))
        
    new_status = request.form.get('status')
    task.status = new_status
    db.session.commit()
    flash('Task status updated!', 'success')
    return redirect(url_for('user_dashboard'))

# --- Phase 2: Automation Routes ---

@app.route('/templates')
@role_required(['Super Admin', 'HR Admin'])
def task_templates():
    templates = TaskTemplate.query.all()
    return render_template('task_templates.html', templates=templates)

@app.route('/create_template', methods=['POST'])
@role_required(['Super Admin', 'HR Admin'])
def create_template():
    name = request.form.get('name')
    role = request.form.get('role')
    time_slot = request.form.get('time_slot')
    target = request.form.get('target')
    
    new_template = TaskTemplate(name=name, role=role, time_slot=time_slot, target=target)
    db.session.add(new_template)
    db.session.commit()
    flash('Task Template created!', 'success')
    return redirect(url_for('task_templates'))

@app.route('/generate_daily_tasks', methods=['POST'])
@role_required(['Super Admin', 'HR Admin'])
def generate_daily_tasks():
    today = datetime.today().date()
    # 1. Get all active templates
    templates = TaskTemplate.query.all()
    count = 0
    
    for temp in templates:
        user_id = temp.assigned_to_id
        
        # If template is role-based, find all users in that role
        users_to_assign = []
        if user_id:
            users_to_assign.append(User.query.get(user_id))
        elif temp.role:
            users_to_assign = User.query.filter_by(role=temp.role).all()
            
        for user in users_to_assign:
            if not user or not user.is_active: continue
            
            # Check for Duplicate
            exists = DailyTask.query.filter_by(user_id=user.id, template_id=temp.id, date=today).first()
            if exists: continue

            # CHECK LEAVE STATUS
            # Is user on Approved Leave today?
            on_leave = Leave.query.filter(
                Leave.user_id == user.id,
                Leave.status == 'Approved',
                Leave.start_date <= today,
                Leave.end_date >= today
            ).first()
            
            status = 'Pending'
            if on_leave:
                status = 'On Leave' # Special status, hidden from User, visible to Admin
            
            daily_task = DailyTask(user_id=user.id, template_id=temp.id, date=today, status=status)
            db.session.add(daily_task)
            count += 1
    
    db.session.commit()
    flash(f'{count} Daily tasks generated (Leave checks applied)!', 'success')
    return redirect(url_for('admin_dashboard'))

@app.route('/update_daily_task/<int:id>', methods=['POST'])
@login_required
def update_daily_task(id):
    task = DailyTask.query.get_or_404(id)
    if task.user_id != current_user.id:
         return redirect(url_for('user_dashboard'))
         
    task.status = 'Completed'
    task.completed_at = datetime.now()
    task.remarks = request.form.get('remarks')
    
    db.session.commit()
    flash('Task marked as Completed!', 'success')
    return redirect(url_for('user_dashboard'))

if __name__ == '__main__':

    app.run(debug=True)
