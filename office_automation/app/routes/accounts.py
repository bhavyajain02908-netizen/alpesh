from flask import Blueprint, render_template, request, session, redirect, url_for
from app.database import get_db
from app.utils.busy_db import BusyDB
from datetime import datetime, timedelta

bp = Blueprint('accounts', __name__, url_prefix='/accounts')

@bp.route('/busy_analytics')
def busy_analytics():
    if 'user_id' not in session or (session.get('role') not in ['Super Admin', 'Admin', 'Accounts'] and not session.get('permissions', {}).get('accounts_view')):
        return redirect(url_for('dashboard.home'))

    # Default to current month
    today = datetime.today()
    first_day = today.replace(day=1).strftime('%Y-%m-%d')
    last_day = today.strftime('%Y-%m-%d')

    start_date = request.args.get('start_date', first_day)
    end_date = request.args.get('end_date', last_day)

    busy = BusyDB()
    if not busy.enabled:
        return render_template('accounts/busy_analytics.html', enabled=False)

    metrics = busy.get_analytics(start_date, end_date)

    return render_template('accounts/busy_analytics.html', 
                         enabled=True,
                         start_date=start_date,
                         end_date=end_date,
                         metrics=metrics)

@bp.route('/outstandings')
def outstandings():
    if 'user_id' not in session or (session.get('role') not in ['Super Admin', 'Admin', 'Accounts'] and not session.get('permissions', {}).get('accounts_view')):
        return redirect(url_for('dashboard.home'))

    db = get_db() # Get DB connection for templates
    busy = BusyDB()
    if not busy.enabled:
        return render_template('accounts/outstandings.html', enabled=False)

    outstandings_list = busy.get_outstandings()
    total_due = sum(item['due_amount'] for item in outstandings_list)

    # Fetch email templates for the Reminder Modal
    templates = db.execute('SELECT id, template_name FROM email_templates ORDER BY template_name').fetchall()

    return render_template('accounts/outstandings.html', 
                         enabled=True,
                         outstandings=outstandings_list,
                         total_due=total_due,
                         templates=templates)

@bp.route('/followups')
def followups():
    if 'user_id' not in session or (session.get('role') not in ['Super Admin', 'Admin', 'Accounts'] and not session.get('permissions', {}).get('accounts_view')):
        return redirect(url_for('dashboard.home'))
        
    db = get_db()
    
    # Get Date filter (default to today)
    selected_date = request.args.get('date', datetime.today().strftime('%Y-%m-%d'))
    today_str = datetime.today().strftime('%Y-%m-%d')
    
    # Overdue/Pending (Committed date < today AND Pending)
    overdue_rows = db.execute('''
        SELECT * FROM payment_followups 
        WHERE status='Pending' AND committed_date < ?
        ORDER BY committed_date ASC
    ''', (today_str,)).fetchall()
    total_overdue = len(overdue_rows)
    
    # 7-Day Planning Horizon
    seven_days = []
    base_date = datetime.today()
    for i in range(7):
        target_dt = base_date + timedelta(days=i)
        t_str = target_dt.strftime('%Y-%m-%d')
        # Count pending followups for this specific upcoming date
        day_count = db.execute('''
            SELECT COUNT(*) FROM payment_followups
            WHERE committed_date = ? AND status='Pending'
        ''', (t_str,)).fetchone()[0]
        
        seven_days.append({
            'date_str': t_str,
            'display': target_dt.strftime('%a, %d %b'), # e.g. "Mon, 23 Feb"
            'count': day_count
        })
    
    # Follow-ups for selected date
    date_rows = db.execute('''
        SELECT * FROM payment_followups 
        WHERE committed_date = ? AND status='Pending'
        ORDER BY created_at DESC
    ''', (selected_date,)).fetchall()
    
    # Get dynamic Due Amount natively from BUSY just to reflect live balances
    busy = BusyDB()
    busy_outstandings = {o['party_name']: o['due_amount'] for o in busy.get_outstandings()} if busy.enabled else {}
    
    def enrich(rows):
        res = []
        for r in rows:
            # Avoid strict dict type issues by creating a fresh dict
            d = {k: r[k] for k in r.keys()}
            
            # Add live due amount from BUSY
            d['live_due_amount'] = busy_outstandings.get(d['party_name'], d.get('due_amount', 0))
            
            # Calculate overdue days
            try:
                c_date_str = d.get('committed_date', '')
                if c_date_str:
                    c_date = datetime.strptime(c_date_str, '%Y-%m-%d')
                    diff = (datetime.today() - c_date).days
                    d['overdue_days'] = diff if diff > 0 else 0
                else:
                    d['overdue_days'] = 0
            except:
                d['overdue_days'] = 0
            
            res.append(d)
        return res
        
    # Fetch email templates for Forward Modal
    templates = db.execute('SELECT id, template_name FROM email_templates ORDER BY template_name').fetchall()

    return render_template('accounts/payment_followup.html',
                         overdue=enrich(overdue_rows),
                         total_overdue=total_overdue,
                         seven_days=seven_days,
                         date_list=enrich(date_rows),
                         selected_date=selected_date,
                         today=today_str,
                         templates=templates)

@bp.route('/add_followup', methods=['POST'])
def add_followup():
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    
    party_name = request.form.get('party_name')
    due_amount = request.form.get('due_amount', 0)
    committed_date = request.form.get('committed_date')
    reminded_via = request.form.get('reminded_via')
    reply_notes = request.form.get('reply_notes')
    party_email = request.form.get('party_email', '')
    email_template_id = request.form.get('email_template_id')
    source_page = request.form.get('source_page')
    
    # Handle empty string for template_id
    if not email_template_id:
        email_template_id = None
    
    db = get_db()
    
    # Check if this party already has a pending follow-up
    existing = db.execute('''
        SELECT id FROM payment_followups 
        WHERE party_name = ? AND status = 'Pending'
    ''', (party_name,)).fetchone()
    
    if existing:
        db.execute('''
            UPDATE payment_followups 
            SET due_amount = ?, committed_date = ?, reminded_via = ?, reply_notes = ?, last_reminder_date = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP, party_email = ?, email_template_id = ?, auto_email_sent = 0
            WHERE id = ?
        ''', (due_amount, committed_date, reminded_via, reply_notes, party_email, email_template_id, existing['id']))
    else:
        db.execute('''
            INSERT INTO payment_followups (party_name, due_amount, committed_date, reminded_via, reply_notes, last_reminder_date, party_email, email_template_id)
            VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP, ?, ?)
        ''', (party_name, due_amount, committed_date, reminded_via, reply_notes, party_email, email_template_id))
        
    db.commit()
    
    if source_page == 'followups':
        return redirect(url_for('accounts.followups'))
    return redirect(url_for('accounts.outstandings') + "?success=1")

@bp.route('/forward_followup/<int:f_id>', methods=['POST'])
def forward_followup(f_id):
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    
    new_date = request.form.get('new_date')
    reminded_via = request.form.get('reminded_via')
    reply_notes = request.form.get('reply_notes')
    party_email = request.form.get('party_email', '')
    email_template_id = request.form.get('email_template_id')
    
    if not email_template_id:
        email_template_id = None
        
    db = get_db()
    db.execute('''
        UPDATE payment_followups 
        SET committed_date = ?, reminded_via = ?, reply_notes = ?, last_reminder_date = CURRENT_TIMESTAMP, updated_at = CURRENT_TIMESTAMP, party_email = ?, email_template_id = ?, auto_email_sent = 0
        WHERE id = ?
    ''', (new_date, reminded_via, reply_notes, party_email, email_template_id, f_id))
    db.commit()
    return redirect(request.referrer or url_for('accounts.followups'))

@bp.route('/mark_done/<int:f_id>', methods=['POST'])
def mark_done(f_id):
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    db = get_db()
    db.execute('''
        UPDATE payment_followups SET status = 'Done', updated_at = CURRENT_TIMESTAMP WHERE id = ?
    ''', (f_id,))
    db.commit()
    return redirect(request.referrer or url_for('accounts.followups'))

@bp.route('/run_daily_emails', methods=['POST'])
def run_daily_emails():
    if 'user_id' not in session or (session.get('role') not in ['Super Admin', 'Admin', 'Accounts'] and not session.get('permissions', {}).get('accounts_view')):
        return redirect(url_for('dashboard.home'))
        
    from datetime import datetime
    db = get_db()
    today_str = datetime.today().strftime('%Y-%m-%d')
    
    pending = db.execute('''
        SELECT pf.*, et.template_name 
        FROM payment_followups pf
        JOIN email_templates et ON pf.email_template_id = et.id
        WHERE pf.status = 'Pending' 
          AND pf.committed_date <= ? 
          AND (pf.auto_email_sent IS NULL OR pf.auto_email_sent = 0)
          AND pf.party_email IS NOT NULL AND pf.party_email != ''
    ''', (today_str,)).fetchall()
    
    if not pending:
        flash("No pending auto-emails for today.", "info")
        return redirect(url_for('accounts.followups'))
        
    from app.utils.email_sender import Mailer
    try:
        mailer = Mailer()
        if not mailer.is_configured():
            flash("SMTP is not configured. Emails cannot be sent.", "error")
            return redirect(url_for('accounts.followups'))
            
        success_count = 0
        error_count = 0
        
        for f in pending:
            context = {
                'party_name': f['party_name'],
                'due_amount': '{:,.2f}'.format(f['due_amount']) if f['due_amount'] else '0.00',
                'today': today_str
            }
            subject, body = mailer.render_template(f['template_name'], context)
            ok, msg = mailer.send_email(f['party_email'], subject, body)
            
            if ok:
                success_count += 1
                db.execute('UPDATE payment_followups SET auto_email_sent = 1 WHERE id = ?', (f['id'],))
            else:
                error_count += 1
                
        db.commit()
        if error_count > 0:
            flash(f"Auto-Emails processed: {success_count} Sent, {error_count} Failed.", "warning")
        else:
            flash(f"Successfully sent {success_count} Auto-Emails!", "success")
        
    except Exception as e:
        flash(f"Error processing auto-emails: {str(e)}", "error")
        
    return redirect(url_for('accounts.followups'))
