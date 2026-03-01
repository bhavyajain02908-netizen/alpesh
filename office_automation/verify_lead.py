import sqlite3
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
db_path = os.path.join(BASE_DIR, 'office_brain.db')

conn = sqlite3.connect(db_path)
conn.row_factory = sqlite3.Row
c = conn.cursor()

try:
    print("--- LATEST LEAD ---")
    lead = c.execute("SELECT * FROM leads ORDER BY id DESC LIMIT 1").fetchone()
    if lead:
        print(f"ID: {lead['id']}")
        print(f"Client: {lead['client_name']}")
        print(f"Status: {lead['status']}")
    else:
        print("No leads found.")

    print("\n--- LATEST TASK ---")
    task = c.execute("SELECT * FROM tasks ORDER BY id DESC LIMIT 1").fetchone()
    if task:
        print(f"ID: {task['id']}")
        print(f"Title: {task['title']}")
        print(f"Desc: {task['description']}")
    else:
        print("No tasks found.")

except Exception as e:
    print(f"Error: {e}")
finally:
    conn.close()
