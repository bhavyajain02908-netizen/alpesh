from flask import Flask
import os
import sys

def create_app():
    app = Flask(__name__)

    # Load Configuration
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    import config
    app.config['SECRET_KEY'] = config.SECRET_KEY
    app.config['DATABASE'] = config.DATABASE

    # Path setup
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

    # Explicitly set template and static folders
    app.template_folder = os.path.join(BASE_DIR, 'templates')
    app.static_folder = os.path.join(BASE_DIR, 'static')

    # Ensure upload directory exists
    os.makedirs(os.path.join(BASE_DIR, 'static', 'uploads'), exist_ok=True)

    # Initialize Database
    from .database import init_db, close_db
    with app.app_context():
        init_db()

    # Register teardown for DB connection cleanup
    app.teardown_appcontext(close_db)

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

    from .routes import recruitment
    app.register_blueprint(recruitment.bp)

    return app
