
from app import create_app, db
from app.models import User, Role  # We will create these models soon

app = create_app()

@app.shell_context_processor
def make_shell_context():
    return {'db': db, 'User': User, 'Role': Role}

if __name__ == '__main__':
    app.run(debug=True, port=5001, host='0.0.0.0')
