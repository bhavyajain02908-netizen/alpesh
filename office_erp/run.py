from app import create_app

app = create_app()

if __name__ == '__main__':
    print("=" * 50)
    print("  Office ERP - Priya Agency")
    print("=" * 50)
    print("  URL:   http://localhost:5000")
    print("  Login: admin / admin")
    print("=" * 50)
    app.run(host='0.0.0.0', debug=True, port=5000)
