import unittest
from app import create_app
from app.database import get_db, init_db
import os
import tempfile

class BasicTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app()
        self.db_fd, self.app.config['DATABASE'] = tempfile.mkstemp()
        self.app.config['TESTING'] = True
        self.client = self.app.test_client()

        with self.app.app_context():
            init_db()
            # Create a test user
            db = get_db()
            from werkzeug.security import generate_password_hash
            db.execute("INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?)",
                       ('testadmin', generate_password_hash('testpass'), 'Super Admin'))
            db.commit()

    def tearDown(self):
        # Close all connections
        from app.database import close_db
        with self.app.app_context():
            close_db()
        
        # Windows needs a bit of time or ensure all handles are closed
        try:
            os.close(self.db_fd)
            os.unlink(self.app.config['DATABASE'])
        except Exception as e:
            print(f"Warning: could not delete temp db: {e}")

    def login(self, username, password):
        return self.client.post('/login', data=dict(
            username=username,
            password=password
        ), follow_redirects=True)

    def logout(self):
        return self.client.get('/logout', follow_redirects=True)

    def test_login_logout(self):
        rv = self.login('testadmin', 'testpass')
        self.assertIn(b'Super Admin Dashboard', rv.data)
        rv = self.logout()
        self.assertIn(b'Login', rv.data)

    def test_hr_page(self):
        self.login('testadmin', 'testpass')
        rv = self.client.get('/hr/')
        self.assertIn(b'HR Portal', rv.data)

    def test_create_employee(self):
        self.login('testadmin', 'testpass')
        rv = self.client.post('/hr/submit_employee', data=dict(
            full_name='John Doe',
            father_name='Richard Doe',
            mobile='1234567890',
            email='john@example.com',
            address_current='123 St',
            role='Staff',
            department='HR',
            work_type='Office',
            joining_date='2023-01-01',
            probation_period='3',
            salary_basic='1000'
        ), follow_redirects=True)
        
        if b'John Doe' not in rv.data:
            print("Create Employee Failed. Response data subset:", rv.data[:500])
            
        self.assertIn(b'John Doe', rv.data)

    def test_task_creation(self):
        self.login('testadmin', 'testpass')
        rv = self.client.post('/tasks/create', data=dict(
            title='Test Task',
            description='Test Description',
            priority='High',
            assigned_to='', 
            department='HR',
            deadline='2023-12-31T23:59'
        ), follow_redirects=True)
        self.assertIn(b'Test Task', rv.data)

if __name__ == '__main__':
    unittest.main()
