from flask import Blueprint, render_template, request, redirect, url_for, session, flash, jsonify
from app.database import get_db

bp = Blueprint('service', __name__, url_prefix='/service')

@bp.route('/dashboard')
def dashboard():
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    
    db = get_db()
    # Stats counters
    stats = {
        'total': db.execute("SELECT COUNT(*) FROM service_entries").fetchone()[0],
        'pending_dispatch': db.execute("SELECT COUNT(*) FROM service_entries WHERE status IN ('Received', 'Pending Dispatch')").fetchone()[0],
        'dispatched': db.execute("SELECT COUNT(*) FROM service_entries WHERE status='Dispatched'").fetchone()[0],
        'ready': db.execute("SELECT COUNT(*) FROM service_entries WHERE status='Ready'").fetchone()[0]
    }
    
    return render_template('service/dashboard.html', stats=stats)

@bp.route('/customer_search')
def customer_search():
    if 'user_id' not in session: return jsonify([])
    query = request.args.get('q', '')
    db = get_db()
    customers = db.execute("SELECT * FROM service_customers WHERE name LIKE ? OR mobile LIKE ? LIMIT 10", 
                           (f'%{query}%', f'%{query}%')).fetchall()
    return jsonify([dict(row) for row in customers])

@bp.route('/entry', methods=['GET', 'POST'])
def entry():
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    db = get_db()
    
    if request.method == 'POST':
        data = request.json # Expecting JSON now for multi-item
        
        if not data:
            return jsonify({'error': 'No data received'}), 400

        # 1. Handle Customer
        customer_name = data.get('customer_name')
        mobile = data.get('mobile')
        address = data.get('address')
        gst_no = data.get('gst_no')
        
        # Check if customer exists
        cust = db.execute("SELECT id FROM service_customers WHERE mobile = ? OR name = ?", (mobile, customer_name)).fetchone()
        
        if cust:
            customer_id = cust['id']
            # Optional: Update address if changed?
            db.execute("UPDATE service_customers SET address=?, gst_no=? WHERE id=?", (address, gst_no, customer_id))
        else:
            db.execute("INSERT INTO service_customers (name, mobile, address, gst_no) VALUES (?, ?, ?, ?)",
                       (customer_name, mobile, address, gst_no))
            customer_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
            
        # 2. Process Items
        items = data.get('items', [])
        entry_date = data.get('entry_date') # User date
        ref_no = data.get('ref_no')
        
        for item in items:
            db.execute('''
                INSERT INTO service_entries (
                    customer_id, product_name, brand, model_no, serial_no, 
                    warranty_status, problem_description, accessories, 
                    customer_ref_no, created_at, status, created_by
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Received', ?)
            ''', (
                customer_id, item['product_name'], item['brand'], item['model_no'], item['serial_no'],
                item['warranty'], item['problem'], item['accessories'], 
                ref_no, entry_date, session['user_id']
            ))
            
        db.commit()
        flash(f"{len(items)} Items Received Successfully!")
        return jsonify({'success': True, 'redirect': url_for('service.dashboard')})
        
    return render_template('service/entry.html')

@bp.route('/list')
def list_entries():
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    db = get_db()
    
    status_filter = request.args.get('status')
    
    if status_filter:
        if status_filter == 'Pending Dispatch':
            entries = db.execute('''
                SELECT s.*, c.name as customer_name, c.mobile 
                FROM service_entries s
                JOIN service_customers c ON s.customer_id = c.id
                WHERE s.status IN ('Received', 'Pending Dispatch')
                ORDER BY s.created_at DESC
            ''').fetchall()
        else:
            entries = db.execute('''
                SELECT s.*, c.name as customer_name, c.mobile 
                FROM service_entries s
                JOIN service_customers c ON s.customer_id = c.id
                WHERE s.status = ?
                ORDER BY s.created_at DESC
            ''', (status_filter,)).fetchall()
    else:
        entries = db.execute('''
            SELECT s.*, c.name as customer_name, c.mobile 
            FROM service_entries s
            JOIN service_customers c ON s.customer_id = c.id
            ORDER BY s.created_at DESC
        ''').fetchall()
    
    return render_template('service/list.html', entries=[dict(row) for row in entries], current_status=status_filter)

@bp.route('/dispatch', methods=['GET', 'POST'])
def dispatch():
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    db = get_db()
    
    if request.method == 'POST':
        # 1. Create Challan
        service_center_id = request.form.get('service_center_id')
        new_sc_name = request.form.get('new_service_center_name')
        courier_name = request.form.get('courier_name')
        tracking_id = request.form.get('tracking_id')
        dispatch_date = request.form.get('dispatch_date')
        selected_entries = request.form.getlist('entry_ids')
        
        # Handle New Service Center
        if service_center_id == 'NEW' and new_sc_name:
            db.execute("INSERT INTO service_centers (name) VALUES (?)", (new_sc_name,))
            service_center_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        
        if not selected_entries:
            flash("No items selected for dispatch!")
            return redirect(url_for('service.dispatch'))
            
        # Generate Challan No (Simple Logic)
        import time
        challan_no = f"CH-{int(time.time())}"
        
        db.execute("INSERT INTO service_challans (challan_number, service_center_id, courier_name, tracking_id, dispatch_date, created_by) VALUES (?, ?, ?, ?, ?, ?)",
                   (challan_no, service_center_id, courier_name, tracking_id, dispatch_date, session['user_id']))
        challan_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        
        # 2. Update Entries
        for entry_id in selected_entries:
            db.execute("UPDATE service_entries SET status='Dispatched', challan_id=?, assigned_service_center_id=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                       (challan_id, service_center_id, entry_id))
        
        db.commit()
        flash(f"Dispatch Challan {challan_no} Created Successfully!")
        return redirect(url_for('service.print_challan', challan_id=challan_id))

    # GET: Show pending items
    pending_items = db.execute('''
        SELECT s.*, c.name as customer_name 
        FROM service_entries s
        JOIN service_customers c ON s.customer_id = c.id
        WHERE s.status IN ('Received', 'Pending Dispatch')
    ''').fetchall()
    
    service_centers = db.execute("SELECT * FROM service_centers").fetchall()
    
    return render_template('service/dispatch.html', 
                           pending_items=[dict(row) for row in pending_items],
                           service_centers=[dict(row) for row in service_centers])

@bp.route('/challan/<int:challan_id>/print')
def print_challan(challan_id):
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    db = get_db()
    
    challan = db.execute('''
        SELECT ch.*, sc.name as service_center_name, u.full_name as created_by_name
        FROM service_challans ch
        JOIN service_centers sc ON ch.service_center_id = sc.id
        LEFT JOIN users un ON ch.created_by = un.id
        LEFT JOIN employees u ON un.employee_id = u.id
        WHERE ch.id = ?
    ''', (challan_id,)).fetchone()
    
    if not challan:
        flash("Challan not found")
        return redirect(url_for('service.dashboard'))
        
    items = db.execute('''
        SELECT s.id, s.product_name, s.brand, s.model_no, s.serial_no, s.problem_description, s.accessories, c.name as customer_name
        FROM service_entries s
        JOIN service_customers c ON s.customer_id = c.id
        WHERE s.challan_id = ?
    ''', (challan_id,)).fetchall()
    
    return render_template('service/challan_print.html', challan=dict(challan), items=[dict(row) for row in items])


@bp.route('/receive_back', methods=['GET', 'POST'])
def receive_back():
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    db = get_db()
    
    if request.method == 'POST':
        entry_id = request.form['entry_id']
        status = request.form['status'] # Ready, Sent Back, etc
        
        db.execute("UPDATE service_entries SET status=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
                   (status, entry_id))
        db.commit()
        flash("Item Status Updated!")
        return redirect(url_for('service.receive_back'))
        
    # GET: Show Dispatched items
    dispatched_items = db.execute('''
        SELECT s.*, sc.name as center_name, c.name as customer_name, ch.challan_number
        FROM service_entries s
        JOIN service_centers sc ON s.assigned_service_center_id = sc.id
        JOIN service_customers c ON s.customer_id = c.id
        LEFT JOIN service_challans ch ON s.challan_id = ch.id
        WHERE s.status = 'Dispatched'
    ''').fetchall()
    
    return render_template('service/receive_back.html', items=[dict(row) for row in dispatched_items])

@bp.route('/export')
def export():
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    db = get_db()
    
    # Fetch all entries
    query = '''
        SELECT s.id, s.created_at, c.name as customer_name, c.mobile, 
               s.product_name, s.model_no, s.serial_no, s.problem_description, s.status,
               sc.name as service_center, ch.challan_number
        FROM service_entries s
        JOIN service_customers c ON s.customer_id = c.id
        LEFT JOIN service_centers sc ON s.assigned_service_center_id = sc.id
        LEFT JOIN service_challans ch ON s.challan_id = ch.id
        ORDER BY s.created_at DESC
    '''
    rows = db.execute(query).fetchall()
    
    # Generate CSV
    import csv
    import io
    from flask import Response
    
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['Job ID', 'Date', 'Customer', 'Mobile', 'Product', 'Model', 'Serial', 'Problem', 'Status', 'Service Center', 'Challan'])
    
    for row in rows:
        writer.writerow([
            row['id'], row['created_at'], row['customer_name'], row['mobile'],
            row['product_name'], row['model_no'], row['serial_no'], row['problem_description'],
            row['status'], row['service_center'] or '', row['challan_number'] or ''
        ])
        
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-disposition": "attachment; filename=service_entries.csv"}
    )

@bp.route('/get_entry_details/<int:entry_id>')
def get_entry_details(entry_id):
    if 'user_id' not in session: return jsonify({'error': 'Unauthorized'}), 401
    db = get_db()
    
    # Needs to fetch entry details + customer + challan (if dispatched)
    entry = db.execute('''
        SELECT s.*, c.name as customer_name, c.mobile, c.address, 
               ch.challan_number, ch.dispatch_date, ch.courier_name, ch.tracking_id,
               sc.name as service_center_name
        FROM service_entries s
        JOIN service_customers c ON s.customer_id = c.id
        LEFT JOIN service_challans ch ON s.challan_id = ch.id
        LEFT JOIN service_centers sc ON ch.service_center_id = sc.id
        WHERE s.id = ?
    ''', (entry_id,)).fetchone()
    
    if not entry:
        return jsonify({'error': 'Not found'}), 404
        
    return jsonify(dict(entry))