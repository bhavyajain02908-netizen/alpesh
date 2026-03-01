from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from app.database import get_db
import json
from datetime import datetime

bp = Blueprint('sales', __name__, url_prefix='/sales')

@bp.route('/leads')
def leads_list():
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))
    
    db = get_db()
    # Filter by logged in user if not admin? 
    # For now, let's allow viewing all leads or just assigned ones.
    query = '''
        SELECT l.*, u.username as assigned_to_name 
        FROM leads l 
        LEFT JOIN users u ON l.assigned_to = u.id 
        ORDER BY l.created_at DESC
    '''
    leads = db.execute(query).fetchall()
    return render_template('sales/leads_list.html', leads=leads)

@bp.route('/leads/add', methods=('GET', 'POST'))
def add_lead():
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))
    
    db = get_db()
    if request.method == 'POST':
        client_name = request.form['client_name']
        contact_person = request.form['contact_person']
        phone = request.form['phone']
        email = request.form['email']
        source = request.form['source']
        status = request.form['status']
        assigned_to = request.form['assigned_to']
        notes = request.form['notes']
        next_follow_up = request.form['next_follow_up']
        
        cursor = db.execute('''
            INSERT INTO leads (client_name, contact_person, phone, email, source, status, assigned_to, notes, next_follow_up)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (client_name, contact_person, phone, email, source, status, assigned_to, notes, next_follow_up))
        
        lead_id = cursor.lastrowid
        
        # AUTO-TASK: If assigned, create a generic task
        if assigned_to:
            task_title = f"Follow up: {client_name}"
            task_desc = f"New Lead Added. Contact: {contact_person}, Phone: {phone}. Notes: {notes}"
            deadline = next_follow_up if next_follow_up else datetime.now().strftime('%Y-%m-%dT%H:%M')
            
            db.execute('''
                INSERT INTO tasks (title, description, assigned_to, assigned_by, department, priority, status, deadline)
                VALUES (?, ?, ?, ?, 'Sales', 'High', 'Pending', ?)
            ''', (task_title, task_desc, assigned_to, session['user_id'], deadline))

        db.commit()
        flash('Lead added successfully and Task created!', 'success')
        return redirect(url_for('sales.leads_list'))
        
    users = db.execute('SELECT id, username FROM users').fetchall()
    return render_template('sales/lead_form.html', users=users)
