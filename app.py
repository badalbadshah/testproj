from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from datetime import date, timedelta
import os

app = Flask(__name__)
app.secret_key = "change_this_secret"
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///attendance.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

class Employee(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    emp_id = db.Column(db.String(80), unique=True, nullable=False)
    name = db.Column(db.String(120), nullable=False)

class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.String(80), nullable=False)
    date = db.Column(db.Date, nullable=False, default=date.today)
    __table_args__ = (db.UniqueConstraint('employee_id', 'date', name='_employee_date_uc'),)

LOCAL_TESTING = True
ALLOWED_IP_PREFIX = '127.0.0.1' if LOCAL_TESTING else '192.168.1.'

if not os.path.exists('attendance.db'):
    with app.app_context():
        db.create_all()

@app.route('/', methods=['GET', 'POST'])
def dashboard():
    if request.method == 'POST':
        name = request.form.get('name','').strip()
        emp_id = request.form.get('emp_id','').strip()
        if not name or not emp_id:
            flash('Name and ID required','warning')
        elif Employee.query.filter_by(emp_id=emp_id).first():
            flash('Employee ID exists','warning')
        else:
            db.session.add(Employee(name=name, emp_id=emp_id))
            db.session.commit()
            flash(f'Employee {emp_id} added','success')
        return redirect(url_for('dashboard'))

    employees = Employee.query.order_by(Employee.emp_id).all()
    today = date.today()
    monday = today - timedelta(days=today.weekday())
    saturday = monday + timedelta(days=5)

    records = Attendance.query.filter(Attendance.date.between(monday, saturday)).all()
    compliance = {}
    for emp in employees:
        count = 0
        for r in records:
            if r.employee_id == emp.emp_id:
                count += 1
        if count >= 3:
            compliance[emp.emp_id] = 'Compliant'
        else:
            compliance[emp.emp_id] = 'Non-Compliant'

    return render_template('dashboard.html', employees=employees, compliance=compliance, monday=monday, saturday=saturday)

@app.route('/employee/<emp_id>', methods=['GET','POST'])
def employee_mark(emp_id):
    emp = Employee.query.filter_by(emp_id=emp_id).first()
    if not emp:
        return f"Employee {emp_id} not found.", 404

    if not request.remote_addr.startswith(ALLOWED_IP_PREFIX):
        return f"""
    <html>
      <head><title>Access Denied</title></head>
      <body style="text-align:center; font-family:Arial, sans-serif; margin-top:70px;">
        <img src="/static/acess_d.png" alt="Access Denied!" style="max-width:600px;"><br><br>
        <h2 style="color:red; font-family = sans-serif; font-weight:bold;">Access denied</h2>
        <h3> Please connect to your office network</h3>
      </body>
    </html>
    """, 403

    today = date.today()
    message = ""

    if today.weekday() == 6:
        message = "Attendance cannot be marked on Sunday."
        return render_template('mark.html', emp=emp, today=today, message=message, last7=[])

    if request.method == 'POST':
        if Attendance.query.filter_by(employee_id=emp_id, date=today).first():
            message = "Attendance already marked today."
        else:
            db.session.add(Attendance(employee_id=emp_id, date=today))
            db.session.commit()
            message = "Attendance marked successfully!"

    last7 = Attendance.query.filter_by(employee_id=emp_id).order_by(Attendance.date.desc()).limit(7).all()
    return render_template('mark.html', emp=emp, today=today, message=message, last7=last7)

@app.route('/edit_employee/<emp_id>', methods=['POST'])
def edit_employee(emp_id):
    emp = Employee.query.filter_by(emp_id=emp_id).first_or_404()
    new_name = request.form.get('name','').strip()
    if new_name:
        emp.name = new_name
        db.session.commit()
        flash(f'Employee {emp.emp_id} updated','success')
    else:
        flash('Name cannot be empty','warning')
    return redirect(url_for('dashboard'))

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=True)
