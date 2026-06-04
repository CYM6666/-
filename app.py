"""成绩管理系统 V2 — 多学期 / 成绩加权 / 用户认证 / 操作日志 / GPA"""

from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify, send_file
from functools import wraps
import models, io, csv
from datetime import datetime

app = Flask(__name__)
app.secret_key = 'grade_v2_secret_2024'

# ========== 认证 ==========
def login_required(f):
    @wraps(f)
    def wrap(*a, **kw):
        if 'user_id' not in session: return redirect(url_for('login'))
        return f(*a, **kw)
    return wrap

def admin_required(f):
    @wraps(f)
    @login_required
    def wrap(*a, **kw):
        if session.get('role') != 'admin':
            flash('需要管理员权限', 'danger'); return redirect(url_for('index'))
        return f(*a, **kw)
    return wrap

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        user = models.verify_user(request.form['username'], request.form['password'])
        if user:
            session['user_id'] = user['id']; session['username'] = user['username']
            session['role'] = user['role']; session['display_name'] = user['display_name']
            return redirect(url_for('index'))
        flash('用户名或密码错误', 'danger')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear(); return redirect(url_for('login'))

# ========== 首页 ==========
@app.route('/')
@login_required
def index():
    s, c, g = models.get_total_counts()
    sem = models.get_current_semester()
    classes = [dict(row) for row in models.get_class_stats(sem['id'] if sem else None)]
    gpa_top = models.get_student_gpa(sem['id'] if sem else None)[:10]
    logs = models.get_grade_logs(8)
    return render_template('index.html', students=s, courses=c, grades=g,
                           sem=sem, classes=classes, gpa_top=gpa_top, logs=logs)

# ========== 用户管理 ==========
@app.route('/users')
@admin_required
def users():
    return render_template('users.html', users=models.get_all_users())

@app.route('/users/add', methods=['POST'])
@admin_required
def add_user():
    models.add_user(request.form['username'], request.form['password'],
                     request.form['role'], request.form['display_name'])
    flash('用户已添加', 'success'); return redirect(url_for('users'))

# ========== 学期管理 ==========
@app.route('/semesters')
@admin_required
def semesters():
    return render_template('semesters.html', semesters=models.get_semesters())

@app.route('/semesters/add', methods=['POST'])
@admin_required
def add_semester(): models.add_semester(request.form['name']); flash('已添加', 'success'); return redirect(url_for('semesters'))
@app.route('/semesters/set_current/<int:id>', methods=['POST'])
@admin_required
def set_current(id): models.set_current_semester(id); flash('已切换', 'success'); return redirect(url_for('semesters'))

# ========== 学生 ==========
@app.route('/students')
@login_required
def students():
    return render_template('students.html', students=models.get_students(),
                           classes=sorted(set(s['class_name'] for s in models.get_students() if s['class_name'])))

@app.route('/students/add', methods=['POST'])
def add_student(): models.add_student(request.form['student_id'], request.form['name'], request.form.get('class_name','')); flash('已添加', 'success'); return redirect(url_for('students'))
@app.route('/students/edit/<int:id>', methods=['POST'])
def edit_student(id): models.update_student(id, request.form['student_id'], request.form['name'], request.form.get('class_name','')); flash('已更新', 'success'); return redirect(url_for('students'))
@app.route('/students/delete/<int:id>', methods=['POST'])
def delete_student(id): models.delete_student(id); flash('已删除', 'success'); return redirect(url_for('students'))

# ========== 课程 ==========
@app.route('/courses')
@login_required
def courses():
    return render_template('courses.html', courses=models.get_courses(), semesters=models.get_semesters())

@app.route('/courses/add', methods=['POST'])
def add_course():
    models.add_course(request.form['course_id'], request.form['course_name'], float(request.form.get('credit',0)),
        int(request.form['semester_id']), float(request.form.get('regular_weight',0.1)),
        float(request.form.get('midterm_weight',0.2)), float(request.form.get('final_weight',0.6)),
        float(request.form.get('lab_weight',0.1)))
    flash('已添加', 'success'); return redirect(url_for('courses'))

@app.route('/courses/edit/<int:id>', methods=['POST'])
def edit_course(id):
    models.update_course(id, request.form['course_id'], request.form['course_name'], float(request.form.get('credit',0)),
        float(request.form.get('regular_weight',0.1)), float(request.form.get('midterm_weight',0.2)),
        float(request.form.get('final_weight',0.6)), float(request.form.get('lab_weight',0.1)))
    flash('已更新', 'success'); return redirect(url_for('courses'))

@app.route('/courses/delete/<int:id>', methods=['POST'])
def delete_course(id): models.delete_course(id); flash('已删除', 'success'); return redirect(url_for('courses'))

# ========== 成绩 ==========
@app.route('/grades')
@login_required
def grades():
    sem_id = request.args.get('semester_id', type=int)
    semesters = models.get_semesters()
    if not sem_id and semesters:
        cur = [s for s in semesters if s['is_current']]
        sem_id = cur[0]['id'] if cur else semesters[0]['id']
    return render_template('grades.html', students=models.get_students(),
                           courses=models.get_courses(sem_id), grades=models.get_grades(sem_id),
                           semesters=semesters, current_semester_id=sem_id)

@app.route('/grades/save', methods=['POST'])
@login_required
def save_grade():
    def p(key): v = request.form.get(key); return float(v) if v and v.strip() else None
    models.save_grade(int(request.form['student_db_id']), int(request.form['course_db_id']),
        p('regular_score'), p('midterm_score'), p('final_score'), p('lab_score'), session['user_id'])
    flash('成绩已保存', 'success'); return redirect(url_for('grades', semester_id=request.form.get('semester_id')))

@app.route('/grades/delete/<int:id>', methods=['POST'])
def delete_grade(id): models.delete_grade(id); flash('已删除', 'success'); return redirect(url_for('grades'))

# ========== 日志 ==========
@app.route('/logs')
@login_required
def logs():
    return render_template('logs.html', logs=models.get_grade_logs(100))

# ========== 统计 ==========
@app.route('/stats')
@login_required
def stats():
    sem_id = request.args.get('semester_id', type=int)
    semesters = models.get_semesters()
    if not sem_id and semesters:
        cur = [s for s in semesters if s['is_current']]
        sem_id = cur[0]['id'] if cur else semesters[0]['id']
    return render_template('stats.html', classes=[dict(r) for r in models.get_class_stats(sem_id)],
                           gpa=models.get_student_gpa(sem_id), semesters=semesters, current_semester_id=sem_id)

# ========== Excel 导出 ==========
@app.route('/export/csv')
@login_required
def export_csv():
    sem_id = request.args.get('semester_id', type=int)
    grades = models.get_grades(sem_id)
    output = io.StringIO()
    w = csv.writer(output)
    w.writerow(['学号','姓名','班级','课程编号','课程名称','学分','平时成绩','期中成绩','期末成绩','实验成绩','总评成绩'])
    for g in grades:
        w.writerow([g['student_id'], g['student_name'], g['class_name'], g['course_code'],
                    g['course_name'], g['credit'], g['regular_score'] or '', g['midterm_score'] or '',
                    g['final_score'] or '', g['lab_score'] or '', g['total_score'] or ''])
    output.seek(0)
    return send_file(io.BytesIO(output.getvalue().encode('utf-8-sig')), mimetype='text/csv',
                     as_attachment=True, download_name=f'grades_{datetime.now().strftime("%Y%m%d")}.csv')

# ========== API ==========
@app.route('/api/class_stats')
@login_required
def api_class_stats():
    sem_id = request.args.get('semester_id', type=int)
    rows = models.get_class_stats(sem_id)
    return jsonify([dict(r) for r in rows])

@app.route('/api/gpa')
@login_required
def api_gpa():
    sem_id = request.args.get('semester_id', type=int)
    return jsonify(models.get_student_gpa(sem_id))


if __name__ == '__main__':
    models.init_db()
    import os, sys
    if os.environ.get('WERKZEUG_RUN_MAIN') != 'true':
        sys.stdout.write('\n' + '=' * 54 + '\n')
        sys.stdout.write('  ▎  成绩管理系统 V2  —  Flask + SQLite + Bootstrap\n')
        sys.stdout.write('  ▎  多学期 · 成绩加权 · 权限认证 · 操作日志\n')
        sys.stdout.write('=' * 54 + '\n')
        sys.stdout.write(f'  ▎  地址   http://127.0.0.1:5001\n')
        sys.stdout.write(f'  ▎  管理员 admin / admin123\n')
        sys.stdout.write(f'  ▎  教师   teacher1 / admin123\n')
        sys.stdout.write('=' * 54 + '\n\n')
        sys.stdout.flush()
    # 抑制 Flask 默认启动横幅
    import flask.cli as _cli
    _cli.show_server_banner = lambda *a, **kw: None
    app.run(debug=True, port=5001)
