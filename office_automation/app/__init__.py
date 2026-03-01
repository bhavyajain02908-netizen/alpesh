from flask import Flask
import os

def create_app():
    # Define the template folder explicitly (since we moved everything to app/templates)
    # The default behavior looks for 'templates' relative to the application package.
    # Since __init__.py is in 'app/', it will look for 'app/templates'.
    app = Flask(__name__)
    
    # Configuration
    app.config['SECRET_KEY'] = 'dev-secret-key-change-in-prod' # TODO: Move to env var
    
    # Path setup for SQLite
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    app.config['DATABASE'] = os.path.join(BASE_DIR, 'office_brain.db')

    # Explicitly set template folder
    template_dir = os.path.join(BASE_DIR, 'templates')
    app.template_folder = template_dir

    # Initialize Database
    from .database import init_db
    with app.app_context():
        init_db()

    # Register Blueprints
    from .routes import dashboard
    app.register_blueprint(dashboard.bp)

    from .routes import hr
    app.register_blueprint(hr.bp)

    from .routes import auth
    app.register_blueprint(auth.bp)

    from .routes import tasks
    app.register_blueprint(tasks.bp)

    from .routes import sales
    app.register_blueprint(sales.bp)

    from .routes import settings
    app.register_blueprint(settings.bp)

    from .routes import reports
    app.register_blueprint(reports.bp)

    from .routes import accounts
    app.register_blueprint(accounts.bp)

    from .routes import service
    app.register_blueprint(service.bp)

    from .routes import orders
    app.register_blueprint(orders.bp)

    from .routes import growth
    app.register_blueprint(growth.bp)

    return app
