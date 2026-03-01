
from app import create_app, db
from app.models import Role, User

app = create_app()

def setup():
    with app.app_context():
        # Create all tables
        db.create_all()
        print("Database tables created.")

        # Create Roles
        roles = ['Super Admin', 'Sales', 'Marketing', 'HR', 'Accounts', 'Service', 'Technician']
        for role_name in roles:
            if not Role.query.filter_by(name=role_name).first():
                role = Role(name=role_name)
                db.session.add(role)
        db.session.commit()
        print("Roles initialized.")

        # Create Admin User
        admin_role = Role.query.filter_by(name='Super Admin').first()
        if not User.query.filter_by(email='admin@priya.com').first():
            admin = User(email='admin@priya.com', username='admin', role=admin_role)
            admin.password = 'admin123'
            db.session.add(admin)
            db.session.commit()
            print("Admin user created (admin@priya.com / admin123)")
        else:
            print("Admin user already exists.")

if __name__ == '__main__':
    setup()
