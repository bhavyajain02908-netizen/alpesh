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

    # --- CORE TABLES ---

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
        weekly_off TEXT,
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

    # 6. Departments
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

    # 7. Roles (Dynamic Role Master)
    c.execute('''CREATE TABLE IF NOT EXISTS roles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL UNIQUE,
        department_id INTEGER,
        permissions TEXT,
        FOREIGN KEY(department_id) REFERENCES departments(id)
    )''')

    # Seed Roles if empty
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
            except sqlite3.IntegrityError:
                pass

    # 8. Users (For Login Access)
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL,
        employee_id INTEGER,
        department_id INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(employee_id) REFERENCES employees(id),
        FOREIGN KEY(department_id) REFERENCES departments(id)
    )''')

    # Seed Admin User if not exists
    c.execute("SELECT count(*) FROM users WHERE username='admin'")
    if c.fetchone()[0] == 0:
        from werkzeug.security import generate_password_hash
        admin_pass = generate_password_hash('admin')
        c.execute("INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                  ('admin', admin_pass, 'Super Admin'))
        print("[OK] Super Admin user created (admin/admin).")

    # 9. Task Master (Templates)
    c.execute('''CREATE TABLE IF NOT EXISTS task_master (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        description TEXT,
        task_type TEXT NOT NULL,
        department_id INTEGER,
        role_id INTEGER,
        assigned_to INTEGER,
        start_time TIME,
        end_time TIME,
        score_point INTEGER DEFAULT 1,
        is_mandatory BOOLEAN DEFAULT 0,
        auto_assign BOOLEAN DEFAULT 0,
        FOREIGN KEY(department_id) REFERENCES departments(id),
        FOREIGN KEY(role_id) REFERENCES roles(id),
        FOREIGN KEY(assigned_to) REFERENCES users(id)
    )''')

    # 10. Tasks Assigned (Actual Tasks)
    c.execute('''CREATE TABLE IF NOT EXISTS tasks_assigned (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        task_master_id INTEGER,
        title TEXT NOT NULL,
        description TEXT,
        task_type TEXT,
        assigned_to INTEGER NOT NULL,
        assigned_by INTEGER,
        assigned_date DATE,
        status TEXT DEFAULT 'Pending',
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

    # 11. Leads (Sales CRM)
    c.execute('''CREATE TABLE IF NOT EXISTS leads (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_name TEXT NOT NULL,
        contact_person TEXT,
        phone TEXT,
        email TEXT,
        source TEXT,
        status TEXT DEFAULT 'New',
        assigned_to INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        notes TEXT,
        next_follow_up DATETIME,
        FOREIGN KEY(assigned_to) REFERENCES users(id)
    )''')

    # 12. Quotations
    c.execute('''CREATE TABLE IF NOT EXISTS quotations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        lead_id INTEGER,
        client_name TEXT NOT NULL,
        products_json TEXT,
        total_amount REAL,
        status TEXT DEFAULT 'Draft',
        created_by INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(lead_id) REFERENCES leads(id),
        FOREIGN KEY(created_by) REFERENCES users(id)
    )''')

    # 13. Attendance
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

    # 14. Leaves (Leave Management)
    c.execute('''CREATE TABLE IF NOT EXISTS leaves (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        employee_id INTEGER,
        start_date DATE,
        end_date DATE,
        leave_type TEXT,
        reason TEXT,
        status TEXT DEFAULT 'Pending',
        approved_by INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(employee_id) REFERENCES employees(id),
        FOREIGN KEY(approved_by) REFERENCES users(id)
    )''')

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

    # 18. Service Challans (BEFORE service_entries due to FK dependency)
    c.execute('''CREATE TABLE IF NOT EXISTS service_challans (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        challan_number TEXT UNIQUE,
        service_center_id INTEGER,
        courier_name TEXT,
        tracking_id TEXT,
        dispatch_date DATE,
        created_by INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(service_center_id) REFERENCES service_centers(id),
        FOREIGN KEY(created_by) REFERENCES users(id)
    )''')

    # 19. Service Entries (Job Cards)
    c.execute('''CREATE TABLE IF NOT EXISTS service_entries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id INTEGER NOT NULL,
        product_name TEXT NOT NULL,
        brand TEXT,
        model_no TEXT,
        serial_no TEXT,
        warranty_status TEXT,
        purchase_date DATE,
        problem_description TEXT,
        accessories TEXT,
        customer_ref_no TEXT,
        status TEXT DEFAULT 'Received',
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

    # --- NEW: RECRUITMENT MODULE (from task_manager) ---

    # 20. Candidates
    c.execute('''CREATE TABLE IF NOT EXISTS candidates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT,
        phone TEXT,
        applied_role TEXT,
        status TEXT DEFAULT 'Applied',
        resume_path TEXT,
        interview_date DATE,
        notes TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    # 21. Global Settings (for integrations like BUSY ERP)
    c.execute('''CREATE TABLE IF NOT EXISTS global_settings (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        setting_key TEXT UNIQUE NOT NULL,
        setting_value TEXT
    )''')

    # 22. Growth Modules
    c.execute('''CREATE TABLE IF NOT EXISTS growth_modules (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        title TEXT NOT NULL,
        description TEXT,
        content_type TEXT DEFAULT 'Article',
        content_url TEXT,
        content_text TEXT,
        points_reward INTEGER DEFAULT 1,
        department_id INTEGER,
        role_id INTEGER,
        is_active BOOLEAN DEFAULT 1,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(department_id) REFERENCES departments(id),
        FOREIGN KEY(role_id) REFERENCES roles(id)
    )''')

    # 23. Growth Questions (MCQ for Exams)
    c.execute('''CREATE TABLE IF NOT EXISTS growth_questions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        module_id INTEGER,
        question_text TEXT NOT NULL,
        option_a TEXT,
        option_b TEXT,
        option_c TEXT,
        option_d TEXT,
        correct_option TEXT,
        order_seq INTEGER DEFAULT 0,
        FOREIGN KEY(module_id) REFERENCES growth_modules(id)
    )''')

    # 24. Growth Progress
    c.execute('''CREATE TABLE IF NOT EXISTS growth_progress (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        module_id INTEGER,
        status TEXT DEFAULT 'Pending',
        score_percentage REAL,
        points_earned INTEGER DEFAULT 0,
        completed_at TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id),
        FOREIGN KEY(module_id) REFERENCES growth_modules(id)
    )''')

    # 25. Email Templates
    c.execute('''CREATE TABLE IF NOT EXISTS email_templates (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        template_name TEXT NOT NULL,
        subject TEXT,
        body TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')

    # 26. Payment Follow-ups
    c.execute('''CREATE TABLE IF NOT EXISTS payment_followups (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        party_name TEXT NOT NULL,
        due_amount REAL,
        committed_date DATE,
        status TEXT DEFAULT 'Pending',
        reminded_via TEXT,
        reply_notes TEXT,
        party_email TEXT,
        email_template_id INTEGER,
        auto_email_sent BOOLEAN DEFAULT 0,
        last_reminder_date TIMESTAMP,
        created_by INTEGER,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(email_template_id) REFERENCES email_templates(id),
        FOREIGN KEY(created_by) REFERENCES users(id)
    )''')

    # --- MIGRATIONS FOR EXISTING DATABASES ---
    # These safely add columns to tables if they don't already exist

    migrations = [
        ("users", "department_id", "INTEGER REFERENCES departments(id)"),
        ("employees", "shift_start_time", "TIME"),
        ("employees", "shift_end_time", "TIME"),
        ("employees", "weekly_off", "TEXT"),
        ("service_entries", "brand", "TEXT"),
        ("service_entries", "accessories", "TEXT"),
        ("service_entries", "customer_ref_no", "TEXT"),
        ("service_challans", "dispatch_date", "DATE"),
        ("leads", "next_follow_up", "DATETIME"),
    ]

    for table, column, col_type in migrations:
        try:
            c.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_type}")
        except sqlite3.OperationalError:
            pass  # Column already exists

    conn.commit()
    conn.close()
