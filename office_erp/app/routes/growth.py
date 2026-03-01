from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from app.database import get_db
import datetime

bp = Blueprint('growth', __name__, url_prefix='/growth')

# ==========================================
# EMPLOYEE ROUTES
# ==========================================
@bp.route('/')
def index():
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    
    db = get_db()
    user_id = session['user_id']
    
    # Get Employee's Role and Department
    user_info = db.execute('SELECT department_id, role FROM users WHERE id = ?', (user_id,)).fetchone()
    department_id = user_info['department_id'] if user_info else None
    role_name = user_info['role'] if user_info else None
    
    role_id = None
    if role_name:
        role_row = db.execute('SELECT id FROM roles WHERE name = ?', (role_name,)).fetchone()
        if role_row:
            role_id = role_row['id']
            
    # Fetch available modules for this user (matching dept, role, or available to all)
    modules = db.execute('''
        SELECT m.*, 
               (SELECT status FROM growth_progress WHERE user_id = ? AND module_id = m.id) as progress_status
        FROM growth_modules m
        WHERE (m.department_id = ? OR m.department_id IS NULL)
        AND (m.role_id = ? OR m.role_id IS NULL)
        ORDER BY m.created_at DESC
    ''', (user_id, department_id, role_id)).fetchall()
    
    # Calculate user's Total Growth Points
    total_points = db.execute('''
        SELECT SUM(points_earned) FROM growth_progress 
        WHERE user_id = ? AND status IN ('Completed', 'Passed')
    ''', (user_id,)).fetchone()[0] or 0
    
    return render_template('growth/index.html', modules=modules, total_points=total_points)

@bp.route('/module/<int:id>')
def view_module(id):
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    
    db = get_db()
    user_id = session['user_id']
    
    module = db.execute('SELECT * FROM growth_modules WHERE id = ?', (id,)).fetchone()
    if not module:
        return "Module not found", 404
        
    # If Exam, fetch questions
    questions = []
    if module['content_type'] == 'Exam':
        questions = db.execute('SELECT * FROM growth_questions WHERE module_id = ?', (id,)).fetchall()
        
    return render_template('growth/view_module.html', module=module, questions=questions)

@bp.route('/module/<int:id>/complete', methods=['POST'])
def complete_module(id):
    """ Used for Videos and Articles to mark as read/watched """
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    
    db = get_db()
    user_id = session['user_id']
    
    module = db.execute('SELECT * FROM growth_modules WHERE id = ?', (id,)).fetchone()
    
    # Check if already completed
    existing = db.execute('SELECT id FROM growth_progress WHERE user_id = ? AND module_id = ?', (user_id, id)).fetchone()
    
    if not existing:
        db.execute('''
            INSERT INTO growth_progress (user_id, module_id, status, points_earned)
            VALUES (?, ?, 'Completed', ?)
        ''', (user_id, id, module['points_reward']))
        db.commit()
        flash(f"Congratulations! You earned {module['points_reward']} Growth Points.")
        
    return redirect(url_for('growth.index'))

@bp.route('/module/<int:id>/submit_exam', methods=['POST'])
def submit_exam(id):
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    
    db = get_db()
    user_id = session['user_id']
    
    module = db.execute('SELECT * FROM growth_modules WHERE id = ?', (id,)).fetchone()
    questions = db.execute('SELECT id, correct_option FROM growth_questions WHERE module_id = ?', (id,)).fetchall()
    
    # Check if already passed
    existing = db.execute("SELECT status FROM growth_progress WHERE user_id = ? AND module_id = ?", (user_id, id)).fetchone()
    if existing and existing['status'] == 'Passed':
        flash("You have already passed this exam.")
        return redirect(url_for('growth.index'))
    
    correct_count = 0
    total_count = len(questions)
    
    for q in questions:
        user_answer = request.form.get(f"q_{q['id']}")
        if user_answer == q['correct_option']:
            correct_count += 1
            
    if total_count == 0:
        score_percent = 100
    else:
        score_percent = (correct_count / total_count) * 100
        
    # Let's say 70% is passing
    if score_percent >= 70:
        status = 'Passed'
        points = module['points_reward']
        flash(f"You Passed! Score: {int(score_percent)}%. You earned {points} Growth Points.")
    else:
        status = 'Failed'
        points = 0
        flash(f"You Failed. Score: {int(score_percent)}%. Please review the material and try again.", "error")
        
    if existing:
        # Update existing record
        db.execute('''
            UPDATE growth_progress
            SET status = ?, score_percentage = ?, points_earned = ?, completed_at = CURRENT_TIMESTAMP
            WHERE user_id = ? AND module_id = ?
        ''', (status, score_percent, points, user_id, id))
    else:
        # Insert new record
        db.execute('''
            INSERT INTO growth_progress (user_id, module_id, status, score_percentage, points_earned)
            VALUES (?, ?, ?, ?, ?)
        ''', (user_id, id, status, score_percent, points))
        
    db.commit()
    return redirect(url_for('growth.index'))


# ==========================================
# ADMIN ROUTES
# ==========================================
@bp.route('/admin')
def admin_dashboard():
    if 'user_id' not in session or session.get('role') not in ['Super Admin', 'Admin', 'HR']:
        flash("Access Denied")
        return redirect(url_for('dashboard.home'))
        
    db = get_db()
    
    modules = db.execute('''
        SELECT m.*, d.name as dept_name, r.name as role_name
        FROM growth_modules m
        LEFT JOIN departments d ON m.department_id = d.id
        LEFT JOIN roles r ON m.role_id = r.id
        ORDER BY m.created_at DESC
    ''').fetchall()
    
    departments = db.execute('SELECT * FROM departments').fetchall()
    roles = db.execute('SELECT * FROM roles').fetchall()
    
    return render_template('growth/admin.html', modules=modules, departments=departments, roles=roles)

@bp.route('/admin/module/add', methods=['POST'])
def admin_add_module():
    if 'user_id' not in session or session.get('role') not in ['Super Admin', 'Admin', 'HR']: return redirect(url_for('dashboard.home'))
    
    db = get_db()
    title = request.form['title']
    description = request.form['description']
    content_type = request.form['content_type']
    content_url = request.form.get('content_url', '')
    content_text = request.form.get('content_text', '')
    points_reward = request.form.get('points_reward', 1)
    department_id = request.form.get('department_id') or None
    role_id = request.form.get('role_id') or None
    
    db.execute('''
        INSERT INTO growth_modules (title, description, content_type, content_url, content_text, points_reward, department_id, role_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    ''', (title, description, content_type, content_url, content_text, points_reward, department_id, role_id))
    db.commit()
    flash("Module added successfully")
    return redirect(url_for('growth.admin_dashboard'))

@bp.route('/admin/module/<int:id>/edit')
def admin_edit_module(id):
    if 'user_id' not in session or session.get('role') not in ['Super Admin', 'Admin', 'HR']: return redirect(url_for('dashboard.home'))
    db = get_db()
    module = db.execute('SELECT * FROM growth_modules WHERE id = ?', (id,)).fetchone()
    questions = db.execute('SELECT * FROM growth_questions WHERE module_id = ?', (id,)).fetchall()
    return render_template('growth/admin_edit.html', module=module, questions=questions)

@bp.route('/admin/module/<int:id>/add_question', methods=['POST'])
def admin_add_question(id):
    if 'user_id' not in session or session.get('role') not in ['Super Admin', 'Admin', 'HR']: return redirect(url_for('dashboard.home'))
    
    db = get_db()
    question_text = request.form['question_text']
    option_a = request.form['option_a']
    option_b = request.form['option_b']
    option_c = request.form['option_c']
    option_d = request.form['option_d']
    correct_option = request.form['correct_option']
    
    db.execute('''
        INSERT INTO growth_questions (module_id, question_text, option_a, option_b, option_c, option_d, correct_option)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    ''', (id, question_text, option_a, option_b, option_c, option_d, correct_option))
    db.commit()
    flash("Question added")
    return redirect(url_for('growth.admin_edit_module', id=id))
