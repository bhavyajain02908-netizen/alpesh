from flask import Blueprint, render_template, request, redirect, url_for, session
from app.database import get_db

bp = Blueprint('hr', __name__, url_prefix='/hr')

@bp.route('/')
def index():
    if 'user_id' not in session: # basic auth check
        return redirect(url_for('auth.login'))

    db = get_db()
    
    # Stats
    total = db.execute('SELECT COUNT(*) FROM employees').fetchone()[0]
    active = db.execute("SELECT COUNT(*) FROM employees WHERE status='Active'").fetchone()[0]
    probation = db.execute("SELECT COUNT(*) FROM employees WHERE status='Probation'").fetchone()[0]
    
    # Fetch Employees
    employees = db.execute('SELECT * FROM employees ORDER BY created_at DESC').fetchall()
    
    return render_template('hr_dashboard.html', 
                           total_employees=total, 
                           active_employees=active, 
                           probation_employees=probation,
                           employees=employees)

@bp.route('/add_employee')
def add_employee_form():
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))
        
    db = get_db()
    roles = db.execute('SELECT * FROM roles ORDER BY name').fetchall()
    departments = db.execute('SELECT * FROM departments ORDER BY name').fetchall()
    
    return render_template('add_employee.html', roles=roles, departments=departments)

@bp.route('/submit_employee', methods=['POST'])
def submit_employee():
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))

    if request.method == 'POST':
        full_name = request.form['full_name']
        father_name = request.form['father_name']
        mobile = request.form['mobile']
        email = request.form['email']
        address_current = request.form['address_current']
        department = request.form['department']
        role = request.form['role']
        work_type = request.form['work_type']
        joining_date = request.form['joining_date']
        probation = request.form['probation_period'] + " Months"
        salary = request.form['salary_basic']
        shift_start = request.form['shift_start_time']
        shift_end = request.form['shift_end_time']
        weekly_off = request.form.get('weekly_off', 'Sunday')
        
        db = get_db()
        cursor = db.execute('''
            INSERT INTO employees (full_name, father_name, mobile, email, address_current, 
                                   department, role, work_type, joining_date, probation_period, salary_basic, 
                                   shift_start_time, shift_end_time, weekly_off, status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (full_name, father_name, mobile, email, address_current, 
              department, role, work_type, joining_date, probation, salary, 
              shift_start, shift_end, weekly_off, 'Probation'))
        
        employee_id = cursor.lastrowid

        # Sync to staff table for consistency
        db.execute('INSERT INTO staff (name, role, phone, status) VALUES (?, ?, ?, ?)',
                     (full_name, department, mobile, 'Available'))
        
        # Create Login if provided
        username = request.form.get('username')
        password = request.form.get('password')
        
        if username and password:
            from werkzeug.security import generate_password_hash
            hashed_pw = generate_password_hash(password)
            try:
                db.execute('INSERT INTO users (username, password_hash, role, employee_id) VALUES (?, ?, ?, ?)',
                           (username, hashed_pw, role, employee_id))
            except Exception as e:
                # Handle duplicate username or other errors gracefully?
                print(f"Error creating user: {e}") 

        db.commit()
        return redirect(url_for('hr.index'))

@bp.route('/employee/<int:id>/edit', methods=('GET', 'POST'))
def edit_employee(id):
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))
    
    db = get_db()
    employee = db.execute('SELECT * FROM employees WHERE id = ?', (id,)).fetchone()
    
    if request.method == 'POST':
        full_name = request.form['full_name']
        father_name = request.form['father_name']
        mobile = request.form['mobile']
        email = request.form['email']
        address_current = request.form['address_current']
        department = request.form['department']
        role = request.form['role']
        work_type = request.form['work_type']
        salary = request.form['salary_basic']
        status = request.form['status']
        weekly_off = request.form.get('weekly_off', 'Sunday')
        shift_start_time = request.form.get('shift_start_time')
        shift_end_time = request.form.get('shift_end_time')
        
        db.execute('''
            UPDATE employees 
            SET full_name=?, father_name=?, mobile=?, email=?, address_current=?, 
                department=?, role=?, work_type=?, salary_basic=?, status=?,
                weekly_off=?, shift_start_time=?, shift_end_time=?
            WHERE id=?
        ''', (full_name, father_name, mobile, email, address_current, 
              department, role, work_type, salary, status, weekly_off, shift_start_time, shift_end_time, id))
        
        # Update Staff table as well for consistency
        # Check if staff exists
        staff = db.execute('SELECT * FROM staff WHERE phone = ?', (mobile,)).fetchone()
        if staff:
             db.execute('UPDATE staff SET name=?, role=?, status=? WHERE phone=?',
                        (full_name, department, 'Available', mobile))
        else:
            db.execute('UPDATE staff SET name=?, role=? WHERE name=?', (full_name, department, employee['full_name']))

        # Login Credentials Logic
        username = request.form.get('username')
        password = request.form.get('password')
        
        user = db.execute('SELECT * FROM users WHERE employee_id = ?', (id,)).fetchone()

        if user:
            # Update existing user (Password reset)
            if password:
                from werkzeug.security import generate_password_hash
                hashed_pw = generate_password_hash(password)
                db.execute('UPDATE users SET password_hash = ? WHERE id = ?', (hashed_pw, user['id']))
        else:
            # Create new user
            if username and password:
                from werkzeug.security import generate_password_hash
                hashed_pw = generate_password_hash(password)
                try:
                    db.execute('INSERT INTO users (username, password_hash, role, employee_id) VALUES (?, ?, ?, ?)',
                               (username, hashed_pw, role, id))
                except Exception as e:
                    print(f"Error creating user: {e}")

        db.commit()
        return redirect(url_for('hr.index'))
        
    user = db.execute('SELECT * FROM users WHERE employee_id = ?', (id,)).fetchone()
    return render_template('edit_employee.html', employee=employee, user=user)

@bp.route('/apply_leave', methods=('GET', 'POST'))
def apply_leave():
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    db = get_db()
    
    # Get logged in employee ID
    user = db.execute('SELECT * FROM users WHERE id = ?', (session['user_id'],)).fetchone()
    if not user or not user['employee_id']:
        # If admin tries to apply, maybe allow selecting employee? For now restrict.
        # Or if user is not linked to employee.
        pass 

    if request.method == 'POST':
        leave_type = request.form['leave_type']
        start_date = request.form['start_date']
        end_date = request.form['end_date']
        reason = request.form['reason']
        days_count = request.form.get('days_count', 0)
        
        db.execute('''
            INSERT INTO leaves (employee_id, start_date, end_date, leave_type, reason, days_count, status)
            VALUES (?, ?, ?, ?, ?, ?, 'Pending')
        ''', (user['employee_id'], start_date, end_date, leave_type, reason, days_count))
        db.commit()
        return redirect(url_for('hr.apply_leave'))

    # Show History
    my_leaves = db.execute('SELECT * FROM leaves WHERE employee_id = ? ORDER BY created_at DESC', (user['employee_id'],)).fetchall()
    return render_template('hr/apply_leave.html', my_leaves=my_leaves)

@bp.route('/leave_requests')
def leave_requests():
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    db = get_db()
    
    # Pending Requests
    requests = db.execute('''
        SELECT l.*, e.full_name, e.department 
        FROM leaves l
        JOIN employees e ON l.employee_id = e.id
        WHERE l.status = 'Pending'
        ORDER BY l.created_at ASC
    ''').fetchall()
    
    # History
    history = db.execute('''
        SELECT l.*, e.full_name, u.username as approver_name
        FROM leaves l
        JOIN employees e ON l.employee_id = e.id
        LEFT JOIN users u ON l.approved_by = u.id
        WHERE l.status != 'Pending'
        ORDER BY l.created_at DESC LIMIT 20
    ''').fetchall()
    
    return render_template('hr/leave_requests.html', requests=requests, history=history)

@bp.route('/leave_action', methods=['POST'])
def leave_action():
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    db = get_db()
    
    leave_id = request.form['leave_id']
    action = request.form['action'] # Approved / Rejected
    
    db.execute("UPDATE leaves SET status=?, approved_by=? WHERE id=?", 
               (action, session['user_id'], leave_id))
    db.commit()
    
    return redirect(url_for('hr.leave_requests'))
