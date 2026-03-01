from flask import Blueprint, render_template, request, redirect, url_for, session, Response
from app.database import get_db
import csv
import io

bp = Blueprint('reports', __name__, url_prefix='/reports')

@bp.route('/')
def index():
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    
    db = get_db()
    
    # Filters
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    user_id = request.args.get('user_id')
    
    # Build Query for Task Performance
    query = '''
        SELECT u.username, 
               u.department_id,
               COUNT(t.id) as total_tasks,
               SUM(CASE WHEN t.status = 'Pending' THEN 1 ELSE 0 END) as pending,
               SUM(CASE WHEN t.status = 'Done' THEN 1 ELSE 0 END) as completed,
               SUM(CASE WHEN t.status = 'Done' THEN t.score_earned ELSE 0 END) as total_points
        FROM users u
        LEFT JOIN tasks_assigned t ON u.id = t.assigned_to
        WHERE u.role != 'Super Admin'
    '''
    params = []
    
    if user_id:
        query += " AND u.id = ?"
        params.append(user_id)
        
    query += " GROUP BY u.id"
    
    report_data = db.execute(query, params).fetchall()
    users = db.execute('SELECT * FROM users').fetchall()
    
    return render_template('reports/index.html', report_data=report_data, users=users)

@bp.route('/export')
def export():
    if 'user_id' not in session: return redirect(url_for('auth.login'))
    
    db = get_db()
    
    # Fetch Data (Same logic as above, simplified for now)
    query = '''
        SELECT u.username, 
               t.title,
               t.status,
               t.score_earned as points,
               t.created_at
        FROM tasks_assigned t
        JOIN users u ON t.assigned_to = u.id
        ORDER BY t.created_at DESC
    '''
    rows = db.execute(query).fetchall()
    
    # Generate CSV
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['User', 'Task Title', 'Status', 'Points', 'Date'])
    
    for row in rows:
        writer.writerow([row['username'], row['title'], row['status'], row['points'], row['created_at']])
        
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-disposition": "attachment; filename=tasks_report.csv"}
    )
