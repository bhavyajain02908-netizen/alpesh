import sqlite3
from app import create_app

app = create_app()

with app.app_context():
    db_path = app.config['DATABASE']
    conn = sqlite3.connect(db_path)
    c = conn.cursor()
    
    print("Dropping old table: tasks")
    c.execute("DROP TABLE IF EXISTS tasks")
    
    print("Dropping old table: task_topics")
    c.execute("DROP TABLE IF EXISTS task_topics")
    
    conn.commit()
    conn.close()
    
    print("Initializing new schema...")
    from app.database import init_db
    init_db()
    
    print("Migration complete.")
