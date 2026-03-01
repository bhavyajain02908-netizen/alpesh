from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from app.database import get_db

bp = Blueprint('settings', __name__, url_prefix='/settings')

@bp.route('/')
def index():
    if 'user_id' not in session or session.get('role') not in ['Super Admin', 'Admin', 'HR', 'Sales', 'Accounts', 'Service', 'Marketing']: 
        return redirect(url_for('dashboard.home'))
    return redirect(url_for('settings.roles'))

@bp.route('/roles')
def roles():
    if 'user_id' not in session or session.get('role') not in ['Super Admin', 'Admin', 'HR', 'Sales', 'Accounts', 'Service', 'Marketing']: 
        return redirect(url_for('dashboard.home'))
        
    db = get_db()
    departments = db.execute('SELECT * FROM departments').fetchall()
    return render_template('settings/roles.html', departments=departments)

@bp.route('/integrations')
def integrations():
    if 'user_id' not in session or session.get('role') not in ['Super Admin', 'Admin']: 
        return redirect(url_for('dashboard.home'))
        
    db = get_db()
    settings_rows = db.execute('SELECT * FROM global_settings').fetchall()
    g_settings = {row['setting_key']: row['setting_value'] for row in settings_rows}
    return render_template('settings/integrations.html', g_settings=g_settings)

@bp.route('/email')
def email():
    if 'user_id' not in session or session.get('role') not in ['Super Admin', 'Admin']: 
        return redirect(url_for('dashboard.home'))
        
    db = get_db()
    settings_rows = db.execute('SELECT * FROM global_settings').fetchall()
    g_settings = {row['setting_key']: row['setting_value'] for row in settings_rows}
    return render_template('settings/email.html', g_settings=g_settings)

@bp.route('/update_global', methods=['POST'])
def update_global():
    if 'user_id' not in session or session.get('role') != 'Super Admin':
        return redirect(url_for('dashboard.home'))
        
    db = get_db()
    for key, value in request.form.items():
        if key.startswith('gs_'):
            setting_key = key[3:]
            db.execute('''
                INSERT INTO global_settings (setting_key, setting_value)
                VALUES (?, ?)
                ON CONFLICT(setting_key) DO UPDATE SET setting_value=excluded.setting_value
            ''', (setting_key, value))
    
    # Handle checkboxes which don't send a value if unchecked
    if 'gs_busy_enabled' not in request.form:
        db.execute("UPDATE global_settings SET setting_value='0' WHERE setting_key='busy_enabled'")
        
    if 'gs_smtp_use_tls' not in request.form:
        db.execute("UPDATE global_settings SET setting_value='0' WHERE setting_key='smtp_use_tls'")
            
    db.commit()
    flash('Settings updated successfully')
    return redirect(request.referrer or url_for('settings.integrations'))

# --- ROLE MANAGEMENT ---
@bp.route('/roles/add', methods=['POST'])
def add_role():
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    
    name = request.form['name']
    department_id = request.form['department_id']
    
    db = get_db()
    try:
        db.execute('INSERT INTO roles (name, department_id) VALUES (?, ?)', (name, department_id))
        db.commit()
    except:
        pass # Handle duplicate
        
    return redirect(url_for('settings.roles'))

@bp.route('/roles/<int:id>/delete', methods=['POST'])
def delete_role(id):
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    db = get_db()
    db.execute('DELETE FROM roles WHERE id = ?', (id,))
    db.commit()
    return redirect(url_for('settings.roles'))

# --- PERMISSIONS ---
@bp.route('/permissions')
def permissions():
    if 'user_id' not in session or session.get('role') != 'Super Admin': 
        return redirect(url_for('dashboard.home'))
        
    db = get_db()
    
    # Fetch roles with department names
    roles = db.execute('''
        SELECT r.*, d.name as dept_name 
        FROM roles r 
        LEFT JOIN departments d ON r.department_id = d.id
        ORDER BY r.name
    ''').fetchall()
    
    # Parse JSON permissions for template
    roles_list = []
    import json
    for r in roles:
        r_dict = dict(r)
        try:
            r_dict['permissions_json'] = json.loads(r['permissions']) if r['permissions'] else {}
        except:
            r_dict['permissions_json'] = {}
        roles_list.append(r_dict)
        
    return render_template('settings/permissions.html', roles=roles_list)

@bp.route('/update_permissions', methods=['POST'])
def update_permissions():
    if 'user_id' not in session or session.get('role') != 'Super Admin': 
        return redirect(url_for('dashboard.home'))
    
    db = get_db()
    import json
    
    # Fetch all role IDs to iterate
    all_roles = db.execute('SELECT id FROM roles').fetchall()
    
    for role in all_roles:
        r_id = role['id']
        
        # Construct permission dict from checkboxes
        new_perms = {
            'hr_view': True if request.form.get(f'perms_{r_id}_hr') else False,
            'sales_view': True if request.form.get(f'perms_{r_id}_sales') else False,
            'reports_view': True if request.form.get(f'perms_{r_id}_reports') else False,
            'accounts_view': True if request.form.get(f'perms_{r_id}_accounts') else False,
            'service_view': True if request.form.get(f'perms_{r_id}_service') else False,
            'settings_view': True if request.form.get(f'perms_{r_id}_settings') else False,
        }
        
        db.execute('UPDATE roles SET permissions = ? WHERE id = ?', 
                   (json.dumps(new_perms), r_id))
                   
    db.commit()
    flash("Permissions updated successfully.")
    return redirect(url_for('settings.permissions'))

# --- EMAIL TEMPLATES MANAGEMENT ---
@bp.route('/email_templates')
def email_templates():
    if 'user_id' not in session or session.get('role') not in ['Super Admin', 'Admin', 'Marketing']: 
        return redirect(url_for('dashboard.home'))
        
    db = get_db()
    templates = db.execute('SELECT * FROM email_templates ORDER BY template_name').fetchall()
    
    # Check if a specific template is requested to edit
    edit_id = request.args.get('edit_id')
    edit_template = None
    if edit_id:
        edit_template = db.execute('SELECT * FROM email_templates WHERE id = ?', (edit_id,)).fetchone()
        
    return render_template('settings/email_templates.html', templates=templates, edit_template=edit_template)

@bp.route('/email_templates/save', methods=['POST'])
def save_email_template():
    if 'user_id' not in session or session.get('role') not in ['Super Admin', 'Admin', 'Marketing']: 
        return redirect(url_for('dashboard.home'))
        
    template_id = request.form.get('template_id')
    template_name = request.form.get('template_name')
    subject = request.form.get('subject')
    body_html = request.form.get('body_html')
    
    db = get_db()
    try:
        if template_id:
            # Update
            db.execute('''
                UPDATE email_templates 
                SET template_name=?, subject=?, body_html=?, updated_at=CURRENT_TIMESTAMP
                WHERE id=?
            ''', (template_name, subject, body_html, template_id))
            flash('Template updated successfully!', 'success')
        else:
            # Insert
            db.execute('''
                INSERT INTO email_templates (template_name, subject, body_html)
                VALUES (?, ?, ?)
            ''', (template_name, subject, body_html))
            flash('New Template created successfully!', 'success')
            
        db.commit()
    except Exception as e:
        flash(f'Error preserving template: {str(e)}', 'error')
        
    return redirect(url_for('settings.email_templates'))

@bp.route('/email_templates/delete/<int:id>', methods=['POST'])
def delete_email_template(id):
    if 'user_id' not in session or session.get('role') not in ['Super Admin', 'Admin']: 
        return redirect(url_for('dashboard.home'))
        
    db = get_db()
    db.execute('DELETE FROM email_templates WHERE id = ?', (id,))
    db.commit()
    flash('Template deleted.', 'success')
    return redirect(url_for('settings.email_templates'))

@bp.route('/test_smtp', methods=['POST'])
def test_smtp():
    if 'user_id' not in session or session.get('role') not in ['Super Admin', 'Admin']: 
        return redirect(url_for('dashboard.home'))
        
    from app.utils.email_sender import Mailer
    test_email = request.form.get('test_email')
    
    if not test_email:
        flash('Please provide an email address to send the test to.', 'error')
        return redirect(url_for('settings.email'))
        
    try:
        mailer = Mailer()
        if not mailer.is_configured():
            flash('SMTP configuration is missing. Save settings first.', 'error')
            return redirect(url_for('settings.email'))
            
        success, msg = mailer.send_email(
            to_email=test_email, 
            subject="Test Email from ERP", 
            body_html="<h3>Success!</h3><p>Your SMTP configuration is working perfectly.</p>"
        )
        
        if success:
            flash('Test email sent successfully! Please check your inbox.', 'success')
        else:
            flash(f'SMTP Error: {msg}', 'error')
            
    except Exception as e:
        flash(f'Test failed: {str(e)}', 'error')
        
    return redirect(url_for('settings.email'))
