from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from app.database import get_db

bp = Blueprint('tasks', __name__, url_prefix='/tasks')

@bp.route('/')
def index():
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))
    
    db = get_db()
    # Fetch tasks
    # If Super Admin, fetch all. If User, fetch assigned to or created by.
    
    base_query = '''
        SELECT t.*, u_assigned.username as assigned_to_name, u_creator.username as created_by_name
        FROM tasks_assigned t
        LEFT JOIN users u_assigned ON t.assigned_to = u_assigned.id
        LEFT JOIN users u_creator ON t.assigned_by = u_creator.id
    '''
    
    if session.get('role') == 'Super Admin':
        tasks = db.execute(base_query + ' ORDER BY t.created_at DESC').fetchall()
    else:
        # Show assigned to ME or created by ME or department matches (if we add dept to users)
        user_id = session['user_id']
        tasks = db.execute(base_query + ' WHERE t.assigned_to = ? OR t.assigned_by = ? ORDER BY t.created_at DESC', 
                           (user_id, user_id)).fetchall()
        
    return render_template('tasks/board.html', tasks=tasks)

@bp.route('/create', methods=('GET', 'POST'))
def create():
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))
        
    db = get_db()
    
    if request.method == 'POST':
        title = request.form.get('title')
        task_master_id = request.form.get('task_master_id') or None
        description = request.form.get('description', '')
        assigned_to = request.form.get('assigned_to')
        task_type = request.form.get('task_type', 'One Time')
        points = request.form.get('points', 0)
        
        if task_master_id and not title:
            tm = db.execute('SELECT title FROM task_master WHERE id = ?', (task_master_id,)).fetchone()
            if tm:
                title = tm['title']
                
        if not assigned_to:
            flash('Please select an assignee.')
            return redirect(url_for('tasks.create'))
            
        assigned_by = session['user_id']
        from datetime import date
        
        db.execute('''
            INSERT INTO tasks_assigned (
                task_master_id, title, description, task_type, 
                assigned_to, assigned_by, assigned_date, status, score_earned
            ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Pending', ?)
        ''', (task_master_id, title, description, task_type, assigned_to, assigned_by, date.today(), points))
        db.commit()
        flash('Task assigned successfully')
        return redirect(url_for('tasks.index'))
        
    users = db.execute('SELECT id, username, role FROM users WHERE role != "Super Admin"').fetchall()
    task_masters = db.execute('SELECT * FROM task_master').fetchall()
    
    return render_template('tasks/create.html', users=users, task_masters=task_masters)

@bp.route('/<int:id>/update_status/<status>')
def update_status(id, status):
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))
        
    db = get_db()
    if status == 'Done':
        db.execute('''
            UPDATE tasks_assigned 
            SET status = ?, completed_at = CURRENT_TIMESTAMP 
            WHERE id = ?
        ''', (status, id))
    else:
        db.execute('''
            UPDATE tasks_assigned 
            SET status = ? 
            WHERE id = ?
        ''', (status, id))
        
    db.commit()
    # Redirect back to the page the user came from (either dashboard or tasks board)
    return redirect(request.referrer or url_for('dashboard.home'))


@bp.route('/forward', methods=['POST'])
def forward_task():
    if 'user_id' not in session: return "Unauthorized", 401
    
    db = get_db()
    task_id = request.form['task_id']
    forwarded_to = request.form['forwarded_to']
    forward_reason = request.form['forward_reason']
    user_id = session['user_id']
    
    # Get original task
    task = db.execute('SELECT * FROM tasks_assigned WHERE id = ? AND assigned_to = ?', (task_id, user_id)).fetchone()
    if not task:
        flash("Task not found or permission denied.")
        return redirect(request.referrer or url_for('dashboard.home'))
        
    # Update current task
    db.execute('''
        UPDATE tasks_assigned 
        SET status = 'Forward', forwarded_to = ?, forward_reason = ? 
        WHERE id = ?
    ''', (forwarded_to, forward_reason, task_id))
    
    # Create new task for target user
    from datetime import date
    db.execute('''
        INSERT INTO tasks_assigned (
            task_master_id, title, description, task_type, 
            assigned_to, assigned_by, assigned_date, status, parent_forward_id
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 'Pending', ?)
    ''', (
        task['task_master_id'], task['title'], task['description'], task['task_type'],
        forwarded_to, user_id, date.today(), task_id
    ))
    
    db.commit()
    flash("Task forwarded successfully.")
    return redirect(request.referrer or url_for('dashboard.home'))

@bp.route('/<int:id>/edit', methods=('GET', 'POST'))
def edit(id):
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))
    
    db = get_db()
    task = db.execute('SELECT * FROM tasks WHERE id = ?', (id,)).fetchone()
    
    if request.method == 'POST':
        title = request.form['title']
        description = request.form['description']
        assigned_to = request.form.get('assigned_to')
        priority = request.form['priority']
        deadline = request.form['deadline']
        department = request.form['department']
        
        db.execute('''
            UPDATE tasks 
            SET title = ?, description = ?, assigned_to = ?, priority = ?, deadline = ?, department = ?
            WHERE id = ?
        ''', (title, description, assigned_to, priority, deadline, department, id))
        db.commit()
        flash('Task updated successfully')
        return redirect(url_for('tasks.index'))
        
    users = db.execute('SELECT id, username, role FROM users').fetchall()
    return render_template('tasks/edit.html', task=task, users=users)

@bp.route('/<int:id>/delete', methods=('POST',))
def delete(id):
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))
    
    db = get_db()
    db.execute('DELETE FROM tasks_assigned WHERE id = ?', (id,))
    db.commit()
    flash('Task deleted successfully')
    return redirect(url_for('tasks.index'))

@bp.route('/master', methods=['GET', 'POST'])
def master():
    if 'user_id' not in session or session.get('role') != 'Super Admin':
        flash('Access Denied. Admins only.')
        return redirect(url_for('dashboard.home'))
        
    db = get_db()
    
    if request.method == 'POST':
        title = request.form['title']
        description = request.form.get('description', '')
        task_type = request.form['task_type']
        target_departments = ','.join(request.form.getlist('target_departments'))
        target_roles = ','.join(request.form.getlist('target_roles'))
        target_users = ','.join(request.form.getlist('target_users'))

        start_time = request.form.get('start_time') or None
        end_time = request.form.get('end_time') or None
        score_point = request.form.get('score_point', 1)
        is_mandatory = 1 if request.form.get('is_mandatory') else 0
        auto_assign = 1 if request.form.get('auto_assign') else 0
        
        db.execute('''
            INSERT INTO task_master (
                title, description, task_type, target_departments, target_roles,
                target_users, start_time, end_time, score_point,
                is_mandatory, auto_assign
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (title, description, task_type, target_departments, target_roles, 
              target_users, start_time, end_time, score_point, is_mandatory, auto_assign))
        db.commit()
        flash('Template created successfully')
        return redirect(url_for('tasks.master'))
        
    templates = db.execute('''
        SELECT tm.*, d.name as dept_name, r.name as role_name, u.username as user_name 
        FROM task_master tm
        LEFT JOIN departments d ON tm.department_id = d.id
        LEFT JOIN roles r ON tm.role_id = r.id
        LEFT JOIN users u ON tm.assigned_to = u.id
        ORDER BY tm.id DESC
    ''').fetchall()
    
    departments = db.execute('SELECT * FROM departments').fetchall()
    roles = db.execute('SELECT * FROM roles').fetchall()
    users = db.execute('SELECT id, username FROM users WHERE role != "Super Admin"').fetchall()
    
    return render_template('tasks/master.html', templates=templates, departments=departments, roles=roles, users=users)

@bp.route('/master/<int:id>/edit', methods=['GET', 'POST'])
def edit_master(id):
    if 'user_id' not in session or session.get('role') != 'Super Admin':
        flash('Access Denied. Admins only.')
        return redirect(url_for('dashboard.home'))
        
    db = get_db()
    
    if request.method == 'POST':
        title = request.form['title']
        description = request.form.get('description', '')
        task_type = request.form['task_type']
        target_departments = ','.join(request.form.getlist('target_departments'))
        target_roles = ','.join(request.form.getlist('target_roles'))
        target_users = ','.join(request.form.getlist('target_users'))

        score_point = request.form.get('score_point', 0)
        is_mandatory = 1 if request.form.get('is_mandatory') else 0
        auto_assign = 1 if request.form.get('auto_assign') else 0
        
        db.execute('''
            UPDATE task_master 
            SET title = ?, description = ?, task_type = ?, target_departments = ?, target_roles = ?,
                target_users = ?, score_point = ?, is_mandatory = ?, auto_assign = ?
            WHERE id = ?
        ''', (title, description, task_type, target_departments, target_roles, 
              target_users, score_point, is_mandatory, auto_assign, id))
        db.commit()
        flash('Template updated successfully')
        return redirect(url_for('tasks.master'))
        
    template = db.execute('SELECT * FROM task_master WHERE id = ?', (id,)).fetchone()
    departments = db.execute('SELECT * FROM departments').fetchall()
    roles = db.execute('SELECT * FROM roles').fetchall()
    users = db.execute('SELECT id, username FROM users WHERE role != "Super Admin"').fetchall()
    return render_template('tasks/master_edit.html', template=template, departments=departments, roles=roles, users=users)

@bp.route('/master/<int:id>/delete', methods=['POST'])
def delete_master(id):
    if 'user_id' not in session or session.get('role') != 'Super Admin':
        flash('Access Denied. Admins only.')
        return redirect(url_for('dashboard.home'))
        
    db = get_db()
    # Delete associated assigned tasks if needed, or just delete the template.
    # We will just delete the template for now.
    db.execute('DELETE FROM task_master WHERE id = ?', (id,))
    db.commit()
    flash('Template deleted successfully')
    return redirect(url_for('tasks.master'))

@bp.route('/reports', methods=['GET'])
def reports():
    if 'user_id' not in session or session.get('role') not in ['Super Admin', 'Admin', 'HR']:
        flash('Access Denied. Admins and HR only.')
        return redirect(url_for('dashboard.home'))

    db = get_db()
    
    # Filters
    user_id_filter = request.args.get('user_id', '')
    status_filter = request.args.get('status', '')
    start_date = request.args.get('start_date', '')
    end_date = request.args.get('end_date', '')
    
    # Build query
    query = '''
        SELECT t.*, u_assigned.username as assigned_to_name, u_creator.username as created_by_name
        FROM tasks_assigned t
        LEFT JOIN users u_assigned ON t.assigned_to = u_assigned.id
        LEFT JOIN users u_creator ON t.assigned_by = u_creator.id
        WHERE 1=1
    '''
    params = []
    
    if user_id_filter:
        query += ' AND t.assigned_to = ?'
        params.append(user_id_filter)
        
    if status_filter:
        query += ' AND t.status = ?'
        params.append(status_filter)
        
    if start_date:
        query += ' AND DATE(t.created_at) >= ?'
        params.append(start_date)
        
    if end_date:
        query += ' AND DATE(t.created_at) <= ?'
        params.append(end_date)
        
    query += ' ORDER BY t.created_at DESC'
    
    tasks = db.execute(query, params).fetchall()
    
    # Calculate Summary Points
    total_earned = sum(t['score_earned'] for t in tasks if t['status'] == 'Done')
    total_potential = sum(t['score_earned'] for t in tasks) # Assuming score_earned holds the potential points initially, or we need to join task_master. Wait, tasks_assigned has score_earned which is populated from template. Let's just sum score_earned for Done.
    
    # We should get potential points. In tasks_assigned we have score_earned, but it's used to store potential points when created, and kept when done. Actually, let's just sum score_earned for Done tasks.
    
    users = db.execute('SELECT id, username FROM users WHERE role != "Super Admin"').fetchall()
    
    return render_template('tasks/reports.html', tasks=tasks, users=users, total_earned=total_earned)
