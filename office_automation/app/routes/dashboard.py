from flask import Blueprint, render_template, session, redirect, url_for, request
from app.database import get_db
from app.utils.busy_db import BusyDB

bp = Blueprint('dashboard', __name__)

@bp.route('/')
def home():
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))
        
    db = get_db()
    
    # Check Role & Render Appropriate Dashboard
    role = session.get('role')

    if role in ['HR']:
        # HR HEAD DASHBOARD
        # Stats: Total Employees, Active, On Leave (Placeholder)
        total_employees = db.execute('SELECT COUNT(*) FROM employees').fetchone()[0]
        active_employees = db.execute('SELECT COUNT(*) FROM employees WHERE status="Active"').fetchone()[0]
        
        # Recent Employees
        recent_employees = db.execute('SELECT * FROM employees ORDER BY id DESC LIMIT 5').fetchall()
        
        return render_template('hr_dashboard_head.html', 
                               total=total_employees, 
                               active=active_employees, 
                               recent=recent_employees)

    elif role in ['Sales', 'Marketing']:
        # MARKETING/SALES HEAD DASHBOARD
        # Stats: Total Leads, conversion, etc.
        total_leads = db.execute('SELECT COUNT(*) FROM leads').fetchone()[0]
        new_leads = db.execute('SELECT COUNT(*) FROM leads WHERE status="New"').fetchone()[0]
        
        # Recent Leads
        recent_leads = db.execute('SELECT * FROM leads ORDER BY created_at DESC LIMIT 5').fetchall()
        
        return render_template('sales_dashboard_head.html',
                               total=total_leads,
                               new=new_leads,
                               recent=recent_leads)

    elif role not in ['Super Admin', 'Admin']:
        # EMPLOYEE DASHBOARD logic (Existing)
        user_id = session['user_id']
        today_str = __import__('datetime').date.today()
        
        # Fetch Employee Details
        employee = db.execute('SELECT * FROM employees WHERE id = (SELECT employee_id FROM users WHERE id = ?)', (user_id,)).fetchone()
        
        # --- AUTO EXPIRE PREVIOUS DAILY/ROUTINE TASKS ---
        db.execute('''
            UPDATE tasks_assigned 
            SET status = 'Uncompleted' 
            WHERE assigned_to = ? 
            AND status IN ('Pending', 'Working') 
            AND assigned_date < ? 
            AND task_type IN ('Daily', 'Routine Checklist')
        ''', (user_id, today_str))
        db.commit()

        # --- AUTO GENERATE DAILY TASKS ON DASHBOARD LOAD ---
        # Fetch Attendance
        attendance = db.execute('SELECT * FROM attendance WHERE user_id = ? AND date = ?', (user_id, today_str)).fetchone()
        clocked_in = True if attendance and attendance['clock_in'] and not attendance['clock_out'] else False
        clock_in_time = attendance['clock_in'].split(' ')[1][:5] if attendance and attendance['clock_in'] else None
        total_hours = round(attendance['total_hours'], 2) if attendance and attendance['total_hours'] else None
        
        # Auto-assign if they've clocked in today (even if they clocked out, they should still see their tasks)
        if attendance:
            user_info = db.execute('SELECT department_id, role FROM users WHERE id = ?', (user_id,)).fetchone()
            department_id = user_info['department_id'] if user_info else None
            role_name = user_info['role'] if user_info else None
            
            role_id = None
            if role_name:
                role_row = db.execute('SELECT id FROM roles WHERE name = ?', (role_name,)).fetchone()
                if role_row:
                    role_id = role_row['id']
                    
            # Fetch ALL potential daily auto-assign tasks
            daily_masters_all = db.execute('SELECT * FROM task_master WHERE auto_assign = 1').fetchall()
            
            daily_masters = []
            for m in daily_masters_all:
                t_users = m['target_users'].split(',') if m['target_users'] else []
                t_roles = m['target_roles'].split(',') if m['target_roles'] else []
                t_depts = m['target_departments'].split(',') if m['target_departments'] else []
                
                # If all targets are empty, it applies to EVERYONE (like before, default behavior)
                is_global = not t_users and not t_roles and not t_depts
                
                if (is_global or 
                    str(user_id) in t_users or 
                    (str(role_id) in t_roles if role_id else False) or 
                    (str(department_id) in t_depts if department_id else False)):
                    
                    daily_masters.append(m)
            
            for master in daily_masters:
                # Check if assigned TODAY
                existing_assigned = db.execute('''
                    SELECT id FROM tasks_assigned
                    WHERE task_master_id = ? AND assigned_to = ? AND assigned_date = ?
                ''', (master['id'], user_id, today_str)).fetchone()
                
                if not existing_assigned:
                    db.execute('''
                        INSERT INTO tasks_assigned (
                            task_master_id, title, description, task_type, 
                            assigned_to, assigned_by, assigned_date, status, score_earned
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Pending', ?)
                    ''', (
                        master['id'], master['title'], master['description'], master['task_type'],
                        user_id, 1, today_str, master['score_point']
                    ))
            db.commit()

        # Fetch Tasks for Today's Dashboard
        # Show all tasks generated for today or assigned for today, plus pending from previous days
        my_tasks = db.execute('''
            SELECT * FROM tasks_assigned 
            WHERE assigned_to = ? AND (assigned_date = ? OR status IN ('Pending', 'Working'))
            ORDER BY created_at DESC LIMIT 10
        ''', (user_id, today_str)).fetchall()
        
        tasks_pending = db.execute('SELECT COUNT(*) FROM tasks_assigned WHERE assigned_to = ? AND status = "Pending"', (user_id,)).fetchone()[0]
        tasks_working = db.execute('SELECT COUNT(*) FROM tasks_assigned WHERE assigned_to = ? AND status = "Working"', (user_id,)).fetchone()[0]
        tasks_done = db.execute('SELECT COUNT(*) FROM tasks_assigned WHERE assigned_to = ? AND status = "Done"', (user_id,)).fetchone()[0]
        
        # Calculate Points
        daily_score = db.execute('SELECT SUM(score_earned) FROM tasks_assigned WHERE assigned_to = ? AND status = "Done" AND DATE(completed_at) = ?', (user_id, today_str)).fetchone()[0] or 0
        from datetime import datetime
        first_day_of_month = datetime.today().replace(day=1).strftime('%Y-%m-%d')
        monthly_score = db.execute('SELECT SUM(score_earned) FROM tasks_assigned WHERE assigned_to = ? AND status = "Done" AND DATE(completed_at) >= ?', (user_id, first_day_of_month)).fetchone()[0] or 0
        total_score = db.execute('SELECT SUM(score_earned) FROM tasks_assigned WHERE assigned_to = ? AND status = "Done"', (user_id,)).fetchone()[0] or 0
        
        # Coworkers for Forwarding
        coworkers = db.execute('SELECT id, username FROM users WHERE role != "Super Admin" AND id != ?', (user_id,)).fetchall()
        
        return render_template('employee_dashboard.html', 
                               employee=employee,
                               today=today_str,
                               clocked_in=clocked_in,
                               clock_in_time=clock_in_time,
                               total_hours=total_hours,
                               my_tasks=my_tasks,
                               tasks_pending=tasks_pending,
                               tasks_working=tasks_working,
                               tasks_done=tasks_done,
                               daily_score=daily_score,
                               monthly_score=monthly_score,
                               total_score=total_score,
                               coworkers=coworkers,
                               attendance=attendance)

    # SUPER ADMIN DASHBOARD - LIVE STATUS
    
    import datetime
    today = datetime.date.today()
    
    # 1. Get all active employees
    employees = db.execute('SELECT * FROM employees WHERE status="Active" OR status="Probation"').fetchall()
    
    staff_status = []
    for emp in employees:
        e_dict = dict(emp)
        e_id = emp['id']
        
        # 2. Check Attendance for Today
        # We need to find the user_id corresponding to this employee to check attendance
        user = db.execute('SELECT id FROM users WHERE employee_id = ?', (e_id,)).fetchone()
        
        status = 'Absent' # Default
        clock_in = None
        clock_out = None
        
        if user:
            user_id = user['id']
            attn = db.execute('SELECT * FROM attendance WHERE user_id = ? AND date = ?', (user_id, today)).fetchone()
            if attn:
                clock_in = attn['clock_in']
                clock_out = attn['clock_out']
                if clock_out:
                    status = 'Checked Out'
                else:
                    status = 'Present'
        
        # 3. Check Leaves if not present
        if status == 'Absent':
            leave = db.execute('''
                SELECT * FROM leaves 
                WHERE employee_id = ? 
                AND status = "Approved" 
                AND start_date <= ? AND end_date >= ?
            ''', (e_id, today, today)).fetchone()
            if leave:
                status = 'On Leave'
                
        # 4. Fetch Task Stats
        if user:
            user_id = user['id']
            tasks_total = db.execute('SELECT COUNT(*) FROM tasks_assigned WHERE assigned_to = ?', (user_id,)).fetchone()[0]
            tasks_pending = db.execute('SELECT COUNT(*) FROM tasks_assigned WHERE assigned_to = ? AND status = "Pending"', (user_id,)).fetchone()[0]
            tasks_done = db.execute('SELECT COUNT(*) FROM tasks_assigned WHERE assigned_to = ? AND status = "Done"', (user_id,)).fetchone()[0]
        else:
            tasks_total = tasks_pending = tasks_done = 0
        
        e_dict['live_status'] = status
        e_dict['clock_in'] = clock_in
        e_dict['clock_out'] = clock_out
        e_dict['tasks_total'] = tasks_total
        e_dict['tasks_pending'] = tasks_pending
        e_dict['tasks_done'] = tasks_done
        staff_status.append(e_dict)

    # Tickets with sorting
    tickets = db.execute('''
        SELECT t.*, s.name as staff_name 
        FROM tickets t 
        LEFT JOIN staff s ON t.assigned_to = s.id 
        ORDER BY t.created_at DESC LIMIT 10
    ''').fetchall()
    
    # Service Stats for Admin Dashboard
    service_stats = {
        'received': db.execute("SELECT COUNT(*) FROM service_entries WHERE status='Received'").fetchone()[0],
        'pending_dispatch': db.execute("SELECT COUNT(*) FROM service_entries WHERE status='Pending Dispatch'").fetchone()[0],
        'dispatched': db.execute("SELECT COUNT(*) FROM service_entries WHERE status='Dispatched'").fetchone()[0],
        'ready': db.execute("SELECT COUNT(*) FROM service_entries WHERE status='Ready'").fetchone()[0]
    }

    # Order Flow Metrics for Admin Dashboard
    all_orders = [dict(row) for row in db.execute('SELECT order_status FROM purchase_orders').fetchall()]
    order_metrics = {
        'total': len(all_orders),
        'pending': sum(1 for o in all_orders if o['order_status'].lower() == 'pending'),
        'order_given': sum(1 for o in all_orders if o['order_status'].lower() == 'order given'),
        'waiting': sum(1 for o in all_orders if o['order_status'].lower() == 'waiting for confirmation'),
        'received': sum(1 for o in all_orders if o['order_status'].lower() == 'received'),
        'cancelled': sum(1 for o in all_orders if o['order_status'].lower() == 'cancelled')
    }

    # Top Performers (Task Management)
    from datetime import datetime
    first_day_of_month = datetime.today().replace(day=1).strftime('%Y-%m-%d')
    top_performers = db.execute('''
        SELECT u.username, 
               SUM(CASE WHEN t.status = 'Done' AND DATE(t.completed_at) >= ? THEN t.score_earned ELSE 0 END) as monthly_score,
               COUNT(CASE WHEN t.status = 'Pending' THEN 1 END) as pending_count,
               COUNT(CASE WHEN t.status = 'Done' THEN 1 END) as done_count
        FROM users u
        JOIN tasks_assigned t ON u.id = t.assigned_to
        GROUP BY u.id
        ORDER BY monthly_score DESC
        LIMIT 5
    ''', (first_day_of_month,)).fetchall()

    # BUSY Financial Metrics
    busy_db = BusyDB()
    busy_metrics = busy_db.get_dashboard_metrics()

    return render_template('index.html', 
                         total_staff=len(employees),
                         present_count=len([s for s in staff_status if s['live_status'] == 'Present']),
                         leave_count=len([s for s in staff_status if s['live_status'] == 'On Leave']),
                         staff_list=staff_status,
                         tickets=tickets,
                         service_stats=service_stats,
                         order_metrics=order_metrics,
                         top_performers=top_performers,
                         busy_metrics=busy_metrics)

@bp.route('/clock_in', methods=['POST'])
def clock_in():
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    
    db = get_db()
    user_id = session['user_id']
    from datetime import datetime, date
    now = datetime.now()
    today_str = date.today()
    
    # Check if already clocked in
    existing = db.execute('SELECT * FROM attendance WHERE user_id = ? AND date = ?', (user_id, today_str)).fetchone()
    
    if not existing:
        # Clock In
        db.execute('INSERT INTO attendance (user_id, date, clock_in) VALUES (?, ?, ?)',
                   (user_id, today_str, now))
                   
        # Update Staff Status to 'Available'
        user = db.execute('SELECT employee_id FROM users WHERE id = ?', (user_id,)).fetchone()
        if user and user['employee_id']:
            employee = db.execute('SELECT mobile FROM employees WHERE id = ?', (user['employee_id'],)).fetchone()
            if employee:
                db.execute('UPDATE staff SET status = "Available" WHERE phone = ?', (employee['mobile'],))

        db.commit()
    
    return redirect(url_for('dashboard.home'))

@bp.route('/clock_out', methods=['POST'])
def clock_out():
    if 'user_id' not in session: return redirect(url_for('auth.login'))
        
    db = get_db()
    user_id = session['user_id']
    from datetime import datetime
    now = datetime.now()
    today_str = now.date()
    
    # Get attendance record
    row = db.execute('SELECT * FROM attendance WHERE user_id = ? AND date = ?', (user_id, today_str)).fetchone()
    
    if row and not row['clock_out']:
        # Calculate duration
        clock_in_time = datetime.strptime(row['clock_in'], '%Y-%m-%d %H:%M:%S.%f')
        duration = (now - clock_in_time).total_seconds() / 3600 # Hours
        
        db.execute('UPDATE attendance SET clock_out = ?, total_hours = ? WHERE id = ?',
                   (now, duration, row['id']))
                   
        # Update Staff Status to 'Offline'
        # Link via employee_id -> staff (phone match? or name?)
        # Current schema relies on sync. Let's find staff by user's employee_id
        user = db.execute('SELECT employee_id FROM users WHERE id = ?', (user_id,)).fetchone()
        if user and user['employee_id']:
            employee = db.execute('SELECT mobile FROM employees WHERE id = ?', (user['employee_id'],)).fetchone()
            if employee:
                # Update staff table based on phone (assuming simple sync for now)
                db.execute('UPDATE staff SET status = "Offline" WHERE phone = ?', (employee['mobile'],))

        # --- AUTO EXPIRE DAILY/ROUTINE TASKS FOR TODAY ---
        # If they clock out, their day is over, so any pending daily tasks are marked Uncompleted
        db.execute('''
            UPDATE tasks_assigned 
            SET status = 'Uncompleted' 
            WHERE assigned_to = ? 
            AND status IN ('Pending', 'Working') 
            AND assigned_date <= ? 
            AND task_type IN ('Daily', 'Routine Checklist')
        ''', (user_id, today_str))

        db.commit()
        
    return redirect(url_for('dashboard.home'))
