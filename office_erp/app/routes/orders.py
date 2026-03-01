from flask import Blueprint, render_template, request, redirect, url_for, flash, session
from ..database import get_db
import datetime

bp = Blueprint('orders', __name__, url_prefix='/orders')

# Login required decorator helper (simplified)
def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            # For testing/dev, if no login, assume admin or redirect
            session['user_id'] = 1 # Force admin for MVP if no auth
        return f(*args, **kwargs)
    return decorated_function

@bp.route('/')
@login_required
def index():
    status_filter = request.args.get('status', 'active')
    db = get_db()
    orders_rows = db.execute('''
        SELECT * FROM purchase_orders ORDER BY created_at DESC
    ''').fetchall()
    
    all_orders = [dict(row) for row in orders_rows]
    
    if status_filter == 'all':
        display_orders = all_orders
    elif status_filter == 'active':
        display_orders = [o for o in all_orders if o['order_status'].lower() not in ('received', 'cancelled')]
    else:
        display_orders = [o for o in all_orders if o['order_status'].lower() == status_filter.lower().replace('-', ' ')]
        
    # Dashboard Metrics
    metrics = {
        'total': len(all_orders),
        'pending': sum(1 for o in all_orders if o['order_status'].lower() == 'pending'),
        'order_given': sum(1 for o in all_orders if o['order_status'].lower() == 'order given'),
        'waiting': sum(1 for o in all_orders if o['order_status'].lower() == 'waiting for confirmation'),
        'received': sum(1 for o in all_orders if o['order_status'].lower() == 'received'),
        'cancelled': sum(1 for o in all_orders if o['order_status'].lower() == 'cancelled')
    }
    
    return render_template('orders.html', orders=display_orders, metrics=metrics, current_status=status_filter)

@bp.route('/new', methods=['GET', 'POST'])
@login_required
def new_order():
    if request.method == 'GET':
        return render_template('new_order.html')
        
    if request.method == 'POST':
        data = request.json
        if not data:
            return {'success': False, 'error': 'Invalid Data'}
            
        order_date = data.get('order_date', datetime.date.today().strftime('%Y-%m-%d'))
        party_from = data.get('party_from')
        order_status = data.get('order_status', 'Pending')
        items = data.get('items', [])
        user_id = session.get('user_id', 1)

        db = get_db()
        for i in items:
            db.execute('''
                INSERT INTO purchase_orders (order_date, item, company, model_number, qty, party_from, courier_detail, order_status, created_by)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (order_date, i.get('item'), i.get('company'), i.get('model_number'), i.get('qty'), party_from, data.get('courier_detail'), order_status, user_id))
        
        db.commit()
        from flask import jsonify
        return jsonify({'success': True, 'redirect': url_for('orders.index')})

@bp.route('/update_status/<int:id>', methods=['POST'])
@login_required
def update_status(id):
    new_status = request.form['order_status']
    db = get_db()
    db.execute('UPDATE purchase_orders SET order_status = ? WHERE id = ?', (new_status, id))
    db.commit()
    return redirect(url_for('orders.index'))

@bp.route('/edit/<int:id>', methods=['POST'])
@login_required
def edit_order(id):
    order_date = request.form.get('order_date')
    item = request.form.get('item')
    company = request.form.get('company')
    model_number = request.form.get('model_number')
    qty = request.form.get('qty')
    party_from = request.form.get('party_from')
    courier_detail = request.form.get('courier_detail')
    dispatch_date = request.form.get('dispatch_date')
    order_status = request.form.get('order_status')
    
    db = get_db()
    db.execute('''
        UPDATE purchase_orders 
        SET order_date = ?, item = ?, company = ?, model_number = ?, qty = ?, party_from = ?, courier_detail = ?, dispatch_date = ?, order_status = ?
        WHERE id = ?
    ''', (order_date, item, company, model_number, qty, party_from, courier_detail, dispatch_date, order_status, id))
    db.commit()
    return redirect(url_for('orders.index'))

@bp.route('/delete/<int:id>', methods=['POST'])
@login_required
def delete_order(id):
    db = get_db()
    db.execute('DELETE FROM purchase_orders WHERE id = ?', (id,))
    db.commit()
    return redirect(url_for('orders.index'))
