from app import create_app, db
from app.models import Task, User, Role

app = create_app()

with app.app_context():
    # Check if table exists (via query)
    try:
        tasks_count = Task.query.count()
        print(f"Current task count: {tasks_count}")
        
        # Create a dummy task if none exist
        if tasks_count == 0:
            admin = User.query.filter_by(username='admin').first()
            if admin:
                task = Task(title="Test Task", description="This is a test task", created_by=admin)
                db.session.add(task)
                db.session.commit()
                print("Created test task.")
            else:
                print("Admin user not found. Cannot create task.")
        
        tasks_now = Task.query.all()
        print(f"Tasks in DB: {tasks_now}")

    except Exception as e:
        print(f"Error: {e}")
