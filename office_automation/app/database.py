import sqlite3
import os
from flask import g, current_app

def get_db():
    if 'db' not in g:
        g.db = sqlite3.connect(current_app.config['DATABASE'])
        g.db.row_factory = sqlite3.Row
    return g.db

def close_db(e=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()

def init_db():
    db_path = current_app.config['DATABASE']
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    
    # --- EXISTING TABLES (Preserved) ---
    
    # 1. Staff Table
    c.execute('''CREATE TABLE IF NOT EXISTS staff (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        role TEXT NOT NULL,
        phone TEXT,
        status TEXT DEFAULT 'Available'
    )''')
    
    # 2. Tickets Table
    c.execute('''CREATE TABLE IF NOT EXISTS tickets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_name TEXT,
        issue_type TEXT,
        description TEXT,
        assigned_to INTEGER,
        status TEXT DEFAULT 'Open',
        source TEXT DEFAULT 'Manual',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(assigned_to) REFERENCES staff(id)
    )''')

    # 3. Employees Table (HR)
    c.execute('''CREATE TABLE IF NOT EXISTS employees (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        full_name TEXT NOT NULL,
        father_name TEXT,
        mobile TEXT,
        email TEXT,
        address_permanent TEXT,
        address_current TEXT,
        photo_path TEXT,
        id_proof_path TEXT,
        department TEXT,
        role TEXT,
        reporting_manager_id INTEGER,
        joining_date DATE,
        probation_period TEXT,
        work_type TEXT,
        status TEXT DEFAULT 'Active',
        salary_basic REAL,
        salary_structure_json TEXT,
        shift_start_time TIME,
        shift_end_time TIME,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    # 4. Training Modules
    c.execute('''CREATE TABLE IF NOT EXISTS training_modules (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        department_target TEXT,
        description TEXT,
        content_path TEXT,
        order_sequence INTEGER,
        checklist_json TEXT
    )''')
    
    # 5. Employee Training Tracking
    c.execute('''CREATE TABLE IF NOT EXISTS employee_training (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        employee_id INTEGER,
        module_id INTEGER,
        status TEXT DEFAULT 'Pending',
        completion_date DATE,
        FOREIGN KEY(employee_id) REFERENCES employees(id),
        FOREIGN KEY(module_id) REFERENCES training_modules(id)
    )''')

    # --- NEW TABLES (Phase 1) ---

    # 6. Users (For Login Access)
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL, -- Super Admin, HR, Sales, User
        employee_id INTEGER, -- Link to employee profile if exists
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(employee_id) REFERENCES employees(id)
    )''')

    # 7. Task Master (Templates)
    c.execute('''CREATE TABLE IF NOT EXISTS task_master (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        description TEXT,
        task_type TEXT NOT NULL, -- Daily, Routine Checklist, One Time
        department_id INTEGER,
        role_id INTEGER,
        assigned_to INTEGER, -- Specific user if needed
        start_time TIME,
        end_time TIME,
        score_point INTEGER DEFAULT 1,
        is_mandatory BOOLEAN DEFAULT 0,
        auto_assign BOOLEAN DEFAULT 0,
        FOREIGN KEY(department_id) REFERENCES departments(id),
        FOREIGN KEY(role_id) REFERENCES roles(id),
        FOREIGN KEY(assigned_to) REFERENCES users(id)
    )''')

    # 7b. Tasks Assigned (Actual Tasks)
    c.execute('''CREATE TABLE IF NOT EXISTS tasks_assigned (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        task_master_id INTEGER, -- Nullable for Ad-hoc tasks
        title TEXT NOT NULL,
        description TEXT,
        task_type TEXT,
        assigned_to INTEGER NOT NULL,
        assigned_by INTEGER,
        assigned_date DATE,
        status TEXT DEFAULT 'Pending', -- Pending, Working, Done, Forward, Cancel
        score_earned INTEGER DEFAULT 0,
        forwarded_to INTEGER,
        forward_reason TEXT,
        parent_forward_id INTEGER,
        completed_at TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(task_master_id) REFERENCES task_master(id),
        FOREIGN KEY(assigned_to) REFERENCES users(id),
        FOREIGN KEY(assigned_by) REFERENCES users(id),
        FOREIGN KEY(forwarded_to) REFERENCES users(id)
    )''')

    # 8. Leads (Sales CRM)
    # Ensure next_follow_up column exists (Migration hack)
    try:
        c.execute("SELECT next_follow_up FROM leads LIMIT 1")
    except sqlite3.OperationalError:
        try:
            c.execute("ALTER TABLE leads ADD COLUMN next_follow_up DATETIME")
        except:
             pass # Table might not exist yet, handled by CREATE TABLE below

    c.execute('''CREATE TABLE IF NOT EXISTS leads (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_name TEXT NOT NULL,
        contact_person TEXT,
        phone TEXT,
        email TEXT,
        source TEXT, -- Website, WhatsApp, Calling
        status TEXT DEFAULT 'New', -- New, Contacted, Quotation, Won, Lost
        assigned_to INTEGER, -- User ID (Sales Person)
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        notes TEXT,
        next_follow_up DATETIME,
        FOREIGN KEY(assigned_to) REFERENCES users(id)
    )''')

    # 9. Quotations
    c.execute('''CREATE TABLE IF NOT EXISTS quotations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        lead_id INTEGER,
        client_name TEXT NOT NULL,
        products_json TEXT, -- List of products with qty, rate
        total_amount REAL,
        status TEXT DEFAULT 'Draft', -- Draft, Sent, Approved, Rejected
        created_by INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(lead_id) REFERENCES leads(id),
        FOREIGN KEY(created_by) REFERENCES users(id)
    )''')

    # 10. Attendance
    c.execute('''CREATE TABLE IF NOT EXISTS attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        date DATE,
        clock_in DATETIME,
        clock_out DATETIME,
        total_hours REAL,
        status TEXT DEFAULT 'Present',
        FOREIGN KEY(user_id) REFERENCES users(id)
    )''')

    # 11. Departments
    c.execute('''CREATE TABLE IF NOT EXISTS departments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE
    )''')
    
    # Seed Departments
    depts = ['HR', 'Sales', 'Marketing', 'Accounts', 'Service', 'Inventory']
    for d in depts:
        try:
            c.execute("INSERT INTO departments (name) VALUES (?)", (d,))
        except sqlite3.IntegrityError:
            pass

    # 12. Deprecated Task Topics (Removed)
    # The old task_topics table logic has been replaced by task_master.
    
    # MIGRATIONS FOR EXISTING TABLES
    # Add department_id to users
    try:
        c.execute("ALTER TABLE users ADD COLUMN department_id INTEGER REFERENCES departments(id)")
    except Exception: pass
    
    # 13. Roles (Dynamic Role Master)
    c.execute('''CREATE TABLE IF NOT EXISTS roles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        department_id INTEGER,
        permissions TEXT,
        FOREIGN KEY(department_id) REFERENCES departments(id)
    )''')
    
    # Seed Data for Roles if empty
    c.execute("SELECT count(*) FROM roles")
    if c.fetchone()[0] == 0:
        default_roles = [
            ('Super Admin', None),
            ('HR Manager', 1), ('HR Executive', 1),
            ('Sales Manager', 2), ('Sales Executive', 2),
            ('Marketing Head', 3), ('Marketing Executive', 3),
            ('Accounts Manager', 4), ('Accountant', 4),
            ('Service Head', 5), ('Technician', 5),
            ('Inventory Manager', 6)
        ]
        for r_name, d_id in default_roles:
            try:
                c.execute("INSERT INTO roles (name, department_id) VALUES (?, ?)", (r_name, d_id))
            except: pass
            
    # 13. Roles (Dynamic Role Master)
    c.execute('''CREATE TABLE IF NOT EXISTS roles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        department_id INTEGER,
        permissions TEXT,
        FOREIGN KEY(department_id) REFERENCES departments(id)
    )''')
    
    # Seed Data for Roles if empty
    c.execute("SELECT count(*) FROM roles")
    if c.fetchone()[0] == 0:
        default_roles = [
            ('Super Admin', None),
            ('HR Manager', 1), ('HR Executive', 1),
            ('Sales Manager', 2), ('Sales Executive', 2),
            ('Marketing Head', 3), ('Marketing Executive', 3),
            ('Accounts Manager', 4), ('Accountant', 4),
            ('Service Head', 5), ('Technician', 5),
            ('Inventory Manager', 6)
        ]
        for r_name, d_id in default_roles:
            try:
                c.execute("INSERT INTO roles (name, department_id) VALUES (?, ?)", (r_name, d_id))
            except: pass

    # Seed Admin User if not exists
    # Default: admin / admin123 (In production use hashed passwords!)
    # For now, storing plain text for dev speed? NO, use werkzeug.security
    # I'll stick to simple check for now, can implement hash in auth.py
    
    # Check if admin exists
    c.execute("SELECT count(*) FROM users WHERE username='admin'")
    if c.fetchone()[0] == 0:
        # Pwd: 'admin' (Using simple hash for demo or plain for now? Let's use plain text check in auth.py for MVP speed, or proper hash? 
        # Standard: werkzeug.security.generate_password_hash('admin') -> 'pbkdf2:sha256:...'
        # I will inject the hashed password here.
        from werkzeug.security import generate_password_hash
        admin_pass = generate_password_hash('admin')
        
        c.execute("INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)", 
                  ('admin', admin_pass, 'Super Admin'))
        print("[OK] Super Admin user created (admin/admin).")


    # 14. Leaves (Leave Management)
    c.execute('''CREATE TABLE IF NOT EXISTS leaves (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        employee_id INTEGER,
        start_date DATE,
        end_date DATE,
        leave_type TEXT, -- Sick, Casual, Earned
        reason TEXT,
        status TEXT DEFAULT 'Pending', -- Pending, Approved, Rejected
        approved_by INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(employee_id) REFERENCES employees(id),
        FOREIGN KEY(approved_by) REFERENCES users(id)
    )''')

    # MIGRATION: Add shift columns to employees if not exist
    try:
        c.execute("ALTER TABLE employees ADD COLUMN shift_start_time TIME")
        c.execute("ALTER TABLE employees ADD COLUMN shift_end_time TIME")
    except Exception: pass

    # 15. Purchase Orders (Inventory/Accounts)
    c.execute('''CREATE TABLE IF NOT EXISTS purchase_orders (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_date DATE,
        item TEXT NOT NULL,
        company TEXT,
        model_number TEXT,
        qty INTEGER,
        party_from TEXT,
        courier_detail TEXT,
        dispatch_date DATE,
        order_status TEXT DEFAULT 'Pending',
        created_by INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(created_by) REFERENCES users(id)
    )''')

    # --- SERVICE MODULE TABLES ---

    # 16. Service Customers
    c.execute('''CREATE TABLE IF NOT EXISTS service_customers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        mobile TEXT UNIQUE NOT NULL,
        address TEXT,
        gst_no TEXT,
        email TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    # 17. Service Centers (Master Data)
    c.execute('''CREATE TABLE IF NOT EXISTS service_centers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        location TEXT,
        contact_person TEXT,
        mobile TEXT,
        email TEXT
    )''')

    # 18. Service Entries (Job Cards)
    c.execute('''CREATE TABLE IF NOT EXISTS service_entries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id INTEGER NOT NULL,
        product_name TEXT NOT NULL,
        brand TEXT,
        model_no TEXT,
        serial_no TEXT,
        warranty_status TEXT, -- In Warranty, Out of Warranty
        purchase_date DATE,
        problem_description TEXT,
        accessories TEXT,
        customer_ref_no TEXT,
        status TEXT DEFAULT 'Received', -- Received, Pending Dispatch, Dispatched, Ready, Closed
        assigned_service_center_id INTEGER,
        challan_id INTEGER,
        created_by INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(customer_id) REFERENCES service_customers(id),
        FOREIGN KEY(assigned_service_center_id) REFERENCES service_centers(id),
        FOREIGN KEY(challan_id) REFERENCES service_challans(id),
        FOREIGN KEY(created_by) REFERENCES users(id)
    )''')

    # 19. Service Challans (Dispatch Records)
    c.execute('''CREATE TABLE IF NOT EXISTS service_challans (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        challan_number TEXT UNIQUE, -- e.g. CH-2024-001
        service_center_id INTEGER,
        courier_name TEXT,
        tracking_id TEXT,
        dispatch_date DATE,
        created_by INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(service_center_id) REFERENCES service_centers(id),
        FOREIGN KEY(created_by) REFERENCES users(id)
    )''')

    # MIGRATION: Add missing columns to service_entries
    try:
        c.execute("ALTER TABLE service_entries ADD COLUMN brand TEXT")
    except Exception: pass
    try:
        c.execute("ALTER TABLE service_entries ADD COLUMN accessories TEXT")
    except Exception: pass
    try:
        c.execute("ALTER TABLE service_entries ADD COLUMN customer_ref_no TEXT")
    except Exception: pass
    
    try:
        c.execute("ALTER TABLE service_challans ADD COLUMN dispatch_date DATE")
    except Exception: pass

    conn.commit()
    conn.close()
