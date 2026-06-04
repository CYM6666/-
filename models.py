"""数据库模型 — SQLite，含用户/学期/成绩构成/操作日志"""
import sqlite3, hashlib, os
from datetime import datetime

DB = 'grades.db'

def get_db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    db = get_db()
    db.executescript('''
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'teacher' CHECK(role IN ('admin','teacher')),
            display_name TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS semesters (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            is_current INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT UNIQUE NOT NULL,
            name TEXT NOT NULL,
            class_name TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS courses (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            course_id TEXT NOT NULL,
            course_name TEXT NOT NULL,
            credit REAL DEFAULT 0,
            semester_id INTEGER NOT NULL,
            regular_weight REAL DEFAULT 0.1,
            midterm_weight REAL DEFAULT 0.2,
            final_weight REAL DEFAULT 0.6,
            lab_weight REAL DEFAULT 0.1,
            FOREIGN KEY (semester_id) REFERENCES semesters(id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS grades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            course_id INTEGER NOT NULL,
            regular_score REAL,
            midterm_score REAL,
            final_score REAL,
            lab_score REAL,
            total_score REAL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
            FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE,
            UNIQUE(student_id, course_id)
        );
        CREATE TABLE IF NOT EXISTS grade_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            grade_id INTEGER NOT NULL,
            user_id INTEGER,
            action TEXT NOT NULL,
            detail TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (grade_id) REFERENCES grades(id) ON DELETE CASCADE
        );
    ''')
    # 默认管理员
    pwd = hashlib.sha256('admin123'.encode()).hexdigest()
    db.execute("INSERT OR IGNORE INTO users (username,password_hash,role,display_name) VALUES ('admin',?,'admin','系统管理员')", (pwd,))
    db.execute("INSERT OR IGNORE INTO users (username,password_hash,role,display_name) VALUES ('teacher1',?,'teacher','张老师')", (pwd,))
    db.execute("INSERT OR IGNORE INTO semesters (name,is_current) VALUES ('2025-2026-1',1)")
    db.execute("INSERT OR IGNORE INTO semesters (name,is_current) VALUES ('2025-2026-2',0)")
    db.commit(); db.close()

# ============ 用户 ============
def verify_user(username, password):
    db = get_db()
    h = hashlib.sha256(password.encode()).hexdigest()
    row = db.execute("SELECT * FROM users WHERE username=? AND password_hash=?", (username, h)).fetchone()
    db.close()
    return row

def get_all_users():
    db = get_db(); rows = db.execute("SELECT id,username,role,display_name,created_at FROM users").fetchall(); db.close()
    return rows

def add_user(username, password, role, display_name):
    db = get_db()
    h = hashlib.sha256(password.encode()).hexdigest()
    db.execute("INSERT INTO users (username,password_hash,role,display_name) VALUES (?,?,?,?)", (username, h, role, display_name))
    db.commit(); db.close()

# ============ 学期 ============
def get_semesters():
    db = get_db(); rows = db.execute("SELECT * FROM semesters ORDER BY name DESC").fetchall(); db.close()
    return rows

def add_semester(name):
    db = get_db(); db.execute("INSERT INTO semesters (name) VALUES (?)", (name,)); db.commit(); db.close()

def set_current_semester(id):
    db = get_db(); db.execute("UPDATE semesters SET is_current=0"); db.execute("UPDATE semesters SET is_current=1 WHERE id=?", (id,)); db.commit(); db.close()

def get_current_semester():
    db = get_db(); row = db.execute("SELECT * FROM semesters WHERE is_current=1").fetchone(); db.close()
    return row

# ============ 学生 / 课程（同上个版本，略简） ============
def get_students():
    db = get_db(); return db.execute("SELECT * FROM students ORDER BY student_id").fetchall()
def add_student(sid, name, cls=''):
    db = get_db(); db.execute("INSERT INTO students (student_id,name,class_name) VALUES (?,?,?)", (sid, name, cls)); db.commit(); db.close()
def update_student(id, sid, name, cls=''):
    db = get_db(); db.execute("UPDATE students SET student_id=?,name=?,class_name=? WHERE id=?", (sid, name, cls, id)); db.commit(); db.close()
def delete_student(id):
    db = get_db(); db.execute("DELETE FROM students WHERE id=?", (id,)); db.commit(); db.close()
def get_students_by_class(cls):
    db = get_db(); return db.execute("SELECT * FROM students WHERE class_name=? ORDER BY student_id", (cls,)).fetchall()

def get_courses(semester_id=None):
    db = get_db()
    if semester_id: rows = db.execute("SELECT c.*, s.name as sem_name FROM courses c JOIN semesters s ON c.semester_id=s.id WHERE c.semester_id=? ORDER BY c.course_id", (semester_id,)).fetchall()
    else: rows = db.execute("SELECT c.*, s.name as sem_name FROM courses c JOIN semesters s ON c.semester_id=s.id ORDER BY s.name DESC, c.course_id").fetchall()
    db.close(); return rows
def add_course(cid, name, credit, semester_id, rw=0.1, mw=0.2, fw=0.6, lw=0.1):
    db = get_db(); db.execute("INSERT INTO courses (course_id,course_name,credit,semester_id,regular_weight,midterm_weight,final_weight,lab_weight) VALUES (?,?,?,?,?,?,?,?)", (cid, name, credit, semester_id, rw, mw, fw, lw)); db.commit(); db.close()
def update_course(id, cid, name, credit, rw, mw, fw, lw):
    db = get_db(); db.execute("UPDATE courses SET course_id=?,course_name=?,credit=?,regular_weight=?,midterm_weight=?,final_weight=?,lab_weight=? WHERE id=?", (cid, name, credit, rw, mw, fw, lw, id)); db.commit(); db.close()
def delete_course(id):
    db = get_db(); db.execute("DELETE FROM courses WHERE id=?", (id,)); db.commit(); db.close()

# ============ 成绩（多组件加权） ============
def compute_total(course, regular, midterm, final, lab):
    """加权计算总分，缺失项权重不计入"""
    total = 0; wsum = 0
    for score, w in [(regular, course['regular_weight']), (midterm, course['midterm_weight']),
                      (final, course['final_weight']), (lab, course['lab_weight'])]:
        if score is not None and score >= 0:
            total += score * w; wsum += w
    return round(total / wsum, 1) if wsum > 0 else 0

def get_grades(semester_id=None):
    db = get_db()
    q = '''SELECT g.*, s.student_id, s.name as student_name, s.class_name,
           c.course_id as course_code, c.course_name, c.credit,
           c.regular_weight, c.midterm_weight, c.final_weight, c.lab_weight
           FROM grades g JOIN students s ON g.student_id=s.id
           JOIN courses c ON g.course_id=c.id'''
    if semester_id:
        q += ' WHERE c.semester_id=?'
        rows = db.execute(q + ' ORDER BY s.student_id, c.course_id', (semester_id,)).fetchall()
    else:
        rows = db.execute(q + ' ORDER BY s.student_id, c.course_id').fetchall()
    db.close(); return rows

def save_grade(student_db_id, course_db_id, regular, midterm, final, lab, user_id):
    db = get_db()
    course = db.execute("SELECT * FROM courses WHERE id=?", (course_db_id,)).fetchone()
    if not course: db.close(); return
    total = compute_total(course, regular, midterm, final, lab)
    db.execute('''INSERT INTO grades (student_id,course_id,regular_score,midterm_score,final_score,lab_score,total_score,updated_at)
        VALUES (?,?,?,?,?,?,?,CURRENT_TIMESTAMP)
        ON CONFLICT(student_id,course_id) DO UPDATE SET
        regular_score=excluded.regular_score, midterm_score=excluded.midterm_score,
        final_score=excluded.final_score, lab_score=excluded.lab_score,
        total_score=excluded.total_score, updated_at=CURRENT_TIMESTAMP''',
        (student_db_id, course_db_id, regular, midterm, final, lab, total))
    grade_id = db.execute("SELECT id FROM grades WHERE student_id=? AND course_id=?", (student_db_id, course_db_id)).fetchone()['id']
    db.execute("INSERT INTO grade_logs (grade_id,user_id,action,detail) VALUES (?,?,?,?)",
        (grade_id, user_id, '录入/修改', f'平时{regular} 期中{midterm} 期末{final} 实验{lab} 总分{total}'))
    db.commit(); db.close()

def delete_grade(id):
    db = get_db(); db.execute("DELETE FROM grades WHERE id=?", (id,)); db.commit(); db.close()

def get_grade_logs(limit=50):
    db = get_db(); rows = db.execute('''SELECT gl.*, u.display_name, s.name as student_name, c.course_name
        FROM grade_logs gl LEFT JOIN users u ON gl.user_id=u.id
        JOIN grades g ON gl.grade_id=g.id JOIN students s ON g.student_id=s.id
        JOIN courses c ON g.course_id=c.id ORDER BY gl.created_at DESC LIMIT ?''', (limit,)).fetchall()
    db.close(); return rows

# ============ 统计 ============
def get_class_stats(semester_id=None):
    """按班级统计"""
    db = get_db()
    q = '''SELECT s.class_name, COUNT(DISTINCT s.id) as student_count,
           ROUND(AVG(g.total_score),1) as avg_score,
           ROUND(SUM(CASE WHEN g.total_score>=90 THEN 1 ELSE 0 END)*100.0/COUNT(g.id),1) as excellent_rate,
           ROUND(SUM(CASE WHEN g.total_score<60 THEN 1 ELSE 0 END)*100.0/COUNT(g.id),1) as fail_rate
           FROM students s JOIN grades g ON s.id=g.student_id
           JOIN courses c ON g.course_id=c.id'''
    if semester_id: q += ' WHERE c.semester_id=?'
    q += ' GROUP BY s.class_name ORDER BY avg_score DESC'
    rows = db.execute(q, (semester_id,) if semester_id else ()).fetchall()
    db.close(); return rows

def compute_gpa(score):
    """4.0 制 GPA 映射"""
    if score >= 90: return 4.0
    if score >= 85: return 3.7
    if score >= 82: return 3.3
    if score >= 78: return 3.0
    if score >= 75: return 2.7
    if score >= 72: return 2.3
    if score >= 68: return 2.0
    if score >= 64: return 1.5
    if score >= 60: return 1.0
    return 0.0

def get_student_gpa(semester_id=None):
    """计算每位学生的加权 GPA"""
    db = get_db()
    q = '''SELECT s.student_id, s.name, s.class_name, g.total_score, c.credit
           FROM students s JOIN grades g ON s.id=g.student_id
           JOIN courses c ON g.course_id=c.id'''
    if semester_id: q += ' WHERE c.semester_id=?'
    rows = db.execute(q, (semester_id,) if semester_id else ()).fetchall()
    db.close()
    gpa_map = {}
    for r in rows:
        key = (r['student_id'], r['name'], r['class_name'])
        if key not in gpa_map: gpa_map[key] = {'points': 0, 'credits': 0}
        gpa_map[key]['points'] += compute_gpa(r['total_score']) * r['credit']
        gpa_map[key]['credits'] += r['credit']
    result = []
    for (sid, name, cls), v in gpa_map.items():
        gpa = round(v['points'] / v['credits'], 2) if v['credits'] > 0 else 0
        result.append({'student_id': sid, 'name': name, 'class_name': cls, 'gpa': gpa, 'credits': v['credits']})
    result.sort(key=lambda x: x['gpa'], reverse=True)
    return result

def get_total_counts():
    db = get_db()
    s = db.execute("SELECT COUNT(*) as n FROM students").fetchone()['n']
    c = db.execute("SELECT COUNT(*) as n FROM courses").fetchone()['n']
    g = db.execute("SELECT COUNT(*) as n FROM grades").fetchone()['n']
    db.close(); return s, c, g
