from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from app.database import get_db

bp = Blueprint('recruitment', __name__, url_prefix='/recruitment')

@bp.route('/')
def index():
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))
    if session.get('role') not in ['Super Admin', 'Admin', 'HR', 'HR Manager', 'HR Executive']:
        flash('Access denied.')
        return redirect(url_for('dashboard.home'))

    db = get_db()
    candidates = db.execute('SELECT * FROM candidates ORDER BY created_at DESC').fetchall()
    return render_template('recruitment.html', candidates=candidates)

@bp.route('/add', methods=['POST'])
def add_candidate():
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))

    name = request.form.get('name')
    email = request.form.get('email')
    phone = request.form.get('phone')
    applied_role = request.form.get('applied_role')
    interview_date = request.form.get('interview_date') or None
    notes = request.form.get('notes')

    if not name or not applied_role:
        flash('Name and Applied Role are required.')
        return redirect(url_for('recruitment.index'))

    db = get_db()
    db.execute(
        'INSERT INTO candidates (name, email, phone, applied_role, interview_date, notes) VALUES (?, ?, ?, ?, ?, ?)',
        (name, email, phone, applied_role, interview_date, notes)
    )
    db.commit()
    flash('Candidate added successfully!')
    return redirect(url_for('recruitment.index'))

@bp.route('/update/<int:id>', methods=['POST'])
def update_candidate(id):
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))

    new_status = request.form.get('status')
    notes = request.form.get('notes', '')

    db = get_db()
    if notes:
        db.execute('UPDATE candidates SET status = ?, notes = ? WHERE id = ?', (new_status, notes, id))
    else:
        db.execute('UPDATE candidates SET status = ? WHERE id = ?', (new_status, id))
    db.commit()
    flash(f'Candidate status updated to {new_status}!')
    return redirect(url_for('recruitment.index'))

@bp.route('/delete/<int:id>', methods=['POST'])
def delete_candidate(id):
    if 'user_id' not in session:
        return redirect(url_for('auth.login'))

    db = get_db()
    db.execute('DELETE FROM candidates WHERE id = ?', (id,))
    db.commit()
    flash('Candidate removed.')
    return redirect(url_for('recruitment.index'))
