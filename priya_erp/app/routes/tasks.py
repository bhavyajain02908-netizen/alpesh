from flask import Blueprint, render_template, redirect, url_for, flash, request
from flask_login import login_required, current_user
from app import db
from app.models import Task, User
from app.forms import TaskForm
from datetime import datetime

tasks_bp = Blueprint('tasks', __name__)

@tasks_bp.route('/tasks')
@login_required
def index():
    if current_user.role.name == 'Super Admin':
        tasks = Task.query.all()
    else:
        # Show tasks assigned to user OR created by user
        tasks = Task.query.filter((Task.assigned_to == current_user) | (Task.created_by == current_user)).all()
    return render_template('tasks/task_list.html', tasks=tasks)

@tasks_bp.route('/tasks/new', methods=['GET', 'POST'])
@login_required
def new_task():
    form = TaskForm()
    # Populate 'assigned_to' choices
    # Minimal logic: Show all users for now. In future, filter by department.
    form.assigned_to.choices = [(u.id, u.username) for u in User.query.all()]
    
    if form.validate_on_submit():
        task = Task(
            title=form.title.data,
            description=form.description.data,
            status=form.status.data,
            priority=form.priority.data,
            due_date=datetime.strptime(form.due_date.data, '%Y-%m-%d') if form.due_date.data else None,
            created_by=current_user,
            assigned_to_id=form.assigned_to.data
        )
        db.session.add(task)
        db.session.commit()
        flash('Task created successfully!', 'success')
        return redirect(url_for('tasks.index'))
    return render_template('tasks/task_form.html', form=form, title='New Task')

@tasks_bp.route('/tasks/<int:task_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_task(task_id):
    task = Task.query.get_or_404(task_id)
    # Permission check: Allow Admin, Creator, or Assignee to edit
    if current_user.role.name != 'Super Admin' and task.created_by != current_user and task.assigned_to != current_user:
         flash('You are not authorized to edit this task.', 'danger')
         return redirect(url_for('tasks.index'))

    form = TaskForm(obj=task)
    form.assigned_to.choices = [(u.id, u.username) for u in User.query.all()]

    if form.validate_on_submit():
        task.title = form.title.data
        task.description = form.description.data
        task.status = form.status.data
        task.priority = form.priority.data
        task.assigned_to_id = form.assigned_to.data
        if form.due_date.data:
             # handle both date object and string depending on what form returns or if it wasn't changed
             # simplified for now, assuming input is string from HTML5 date input
             try:
                task.due_date = datetime.strptime(form.due_date.data, '%Y-%m-%d')
             except ValueError:
                pass # Already a date object or invalid?
        else:
             task.due_date = None
             
        db.session.commit()
        flash('Task updated successfully!', 'success')
        return redirect(url_for('tasks.index'))
    
    # Pre-populate due_date field if it exists
    if task.due_date:
        form.due_date.data = task.due_date.strftime('%Y-%m-%d')

    return render_template('tasks/task_form.html', form=form, title='Edit Task')

@tasks_bp.route('/tasks/<int:task_id>/delete', methods=['POST'])
@login_required
def delete_task(task_id):
    task = Task.query.get_or_404(task_id)
    if current_user.role.name != 'Super Admin' and task.created_by != current_user:
        flash('You are not authorized to delete this task.', 'danger')
        return redirect(url_for('tasks.index'))
    
    db.session.delete(task)
    db.session.commit()
    flash('Task deleted.', 'success')
    return redirect(url_for('tasks.index'))
