from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import check_password_hash
from app.database import get_db

bp = Blueprint('auth', __name__)

@bp.route('/login', methods=('GET', 'POST'))
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        db = get_db()
        error = None
        user = db.execute('SELECT * FROM users WHERE username = ?', (username,)).fetchone()

        if user is None:
            error = 'Incorrect username.'
        elif not check_password_hash(user['password_hash'], password):
            error = 'Incorrect password.'

        if error is None:
            session.clear()
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            session['department_id'] = user['department_id'] if 'department_id' in user.keys() else None

            # Fetch Permissions from roles table
            role_record = db.execute('SELECT permissions FROM roles WHERE name = ?', (user['role'],)).fetchone()
            import json
            perms = {}
            if role_record and role_record['permissions']:
                try:
                    perms = json.loads(role_record['permissions'])
                except (json.JSONDecodeError, TypeError):
                    pass
            session['permissions'] = perms

            return redirect(url_for('dashboard.home'))

        flash(error)

    return render_template('login.html')

@bp.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('auth.login'))
