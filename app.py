from flask import Flask, render_template, request, jsonify, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
import os
import secrets
from pathlib import Path
from datetime import date

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-only-change-this-before-deployment")
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
if os.environ.get("FLASK_ENV") == "production":
    app.config["SESSION_COOKIE_SECURE"] = True
DB_PATH = Path(__file__).with_name("projectflow.db")

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with db() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE COLLATE NOCASE,
            password_hash TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS members (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'Team Member',
            email TEXT DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS projects (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            deadline TEXT DEFAULT '',
            status TEXT NOT NULL DEFAULT 'Active',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            project_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT DEFAULT '',
            assignee_id INTEGER,
            priority TEXT NOT NULL DEFAULT 'Medium',
            status TEXT NOT NULL DEFAULT 'To Do',
            deadline TEXT DEFAULT '',
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(project_id) REFERENCES projects(id) ON DELETE CASCADE,
            FOREIGN KEY(assignee_id) REFERENCES members(id) ON DELETE SET NULL
        );
        """)
        if conn.execute("SELECT COUNT(*) FROM members").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO members(name, role, email) VALUES (?, ?, ?)",
                [
                    ("Alex Morgan", "Project Lead", "alex@example.com"),
                    ("Sam Lee", "Frontend Developer", "sam@example.com"),
                    ("Jordan Patel", "Backend Developer", "jordan@example.com"),
                    ("Taylor Kim", "UI/UX Designer", "taylor@example.com"),
                ],
            )
        if conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 0:
            cur = conn.execute(
                "INSERT INTO projects(name, description, deadline, status) VALUES (?, ?, ?, ?)",
                ("Campus Event Portal", "Build a portal to manage college events and registrations.", "2027-01-15", "Active"),
            )
            pid = cur.lastrowid
            conn.executemany(
    """INSERT INTO tasks(project_id, title, description, assignee_id, priority, status, deadline)
       VALUES (?, ?, ?, ?, ?, ?, ?)""",
    [
        (pid, "Create wireframes", "Prepare the main page layouts.", 4, "High", "Done", "2026-12-08"),
        (pid, "Build dashboard UI", "Implement responsive dashboard components.", 2, "High", "In Progress", "2026-12-18"),
        (pid, "Create API endpoints", "Build project and registration APIs.", 3, "Medium", "In Progress", "2026-12-22"),
        (pid, "Test registration flow", "Test form validation and edge cases.", 1, "Low", "To Do", "2027-01-05"),
    ],
)

def clean_choice(value, allowed, default, label):
    value = value or default
    if value not in allowed:
        raise ValueError(f"Invalid {label}. Choose: {', '.join(allowed)}.")
    return value

def rowdict(row):
    return dict(row) if row else None

@app.before_request
def protect_workspace():
    if request.endpoint == "static":
        return
    # Check CSRF tokens on every state-changing request, including sign-in/out.
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        token = session.get("csrf_token")
        supplied = request.headers.get("X-CSRFToken") or request.form.get("csrf_token")
        if not token or not supplied or not secrets.compare_digest(token, supplied):
            return jsonify(error="Your session token is missing or expired. Refresh and try again."), 400
    # Authentication pages are public; the workspace and its APIs are protected.
    if request.endpoint in ("login_page", "register", "login", "logout"):
        return
    if not session.get("user_id"):
        if request.path.startswith("/api/"):
            return jsonify(error="Please log in to continue."), 401
        return redirect(url_for("login_page"))

@app.context_processor
def inject_template_values():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    return {"csrf_token": session["csrf_token"]}

@app.get("/login")
def login_page():
    if session.get("user_id"):
        return redirect(url_for("home"))
    return render_template("login.html")

@app.post("/auth/register")
def register():
    data = request.get_json(silent=True) or request.form
    name = (data.get("name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    invite_code = (data.get("invite_code") or "").strip()
    required_code = os.environ.get("TEAM_INVITE_CODE")
    if required_code and not secrets.compare_digest(invite_code, required_code):
        return jsonify(error="A valid team invite code is required to register."), 403
    if not name or not email or len(password) < 8:
        return jsonify(error="Enter your name, a valid email, and a password with at least 8 characters."), 400
    try:
        with db() as conn:
            cur = conn.execute(
                "INSERT INTO users(name, email, password_hash) VALUES (?, ?, ?)",
                (name, email, generate_password_hash(password))
            )
            user_id = cur.lastrowid
    except sqlite3.IntegrityError:
        return jsonify(error="An account with this email already exists."), 409
    session.clear()
    session["user_id"] = user_id
    session["user_name"] = name
    session["user_email"] = email
    session["csrf_token"] = secrets.token_urlsafe(32)
    return jsonify(ok=True, redirect=url_for("home")), 201

@app.post("/auth/login")
def login():
    data = request.get_json(silent=True) or request.form
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    with db() as conn:
        user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify(error="Incorrect email or password."), 401
    session.clear()
    session["user_id"] = user["id"]
    session["user_name"] = user["name"]
    session["user_email"] = user["email"]
    session["csrf_token"] = secrets.token_urlsafe(32)
    return jsonify(ok=True, redirect=url_for("home"))

@app.post("/auth/logout")
def logout():
    session.clear()
    return jsonify(ok=True, redirect=url_for("login_page"))

@app.route("/")
def home():
    if not session.get("user_id"):
        return redirect(url_for("login_page"))
    return render_template("index.html", current_user={"name": session.get("user_name", "Team Member"), "email": session.get("user_email", "")})

@app.get("/api/health")
def health():
    return jsonify(status="ok", application="ProjectFlow")

@app.get("/api/overview")
def overview():
    with db() as conn:
        projects = conn.execute("""
            SELECT p.*,
            COUNT(t.id) AS total_tasks,
            SUM(CASE WHEN t.status='Done' THEN 1 ELSE 0 END) AS completed_tasks
            FROM projects p LEFT JOIN tasks t ON t.project_id=p.id
            GROUP BY p.id ORDER BY p.id DESC
        """).fetchall()
        tasks = conn.execute("""
            SELECT t.*, p.name AS project_name, m.name AS assignee_name
            FROM tasks t JOIN projects p ON p.id=t.project_id
            LEFT JOIN members m ON m.id=t.assignee_id
            ORDER BY t.created_at DESC, t.id DESC
        """).fetchall()
        members = conn.execute("SELECT * FROM members ORDER BY name").fetchall()
        total_tasks = len(tasks)
        completed = sum(1 for t in tasks if t["status"] == "Done")
        active_projects = sum(1 for p in projects if p["status"] == "Active")
        overdue = sum(1 for t in tasks if t["deadline"] and t["deadline"] < date.today().isoformat() and t["status"] != "Done")
        return jsonify({
            "projects": [dict(p) for p in projects],
            "tasks": [dict(t) for t in tasks],
            "members": [dict(m) for m in members],
            "stats": {
                "projects": len(projects),
                "active_projects": active_projects,
                "tasks": total_tasks,
                "completed": completed,
                "pending": total_tasks - completed,
                "overdue": overdue,
                "progress": round(completed / total_tasks * 100) if total_tasks else 0
            }
        })

@app.post("/api/projects")
def create_project():
    data = request.get_json() or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify(error="Project name is required."), 400
    try:
        status = clean_choice(data.get("status"), ("Active", "On Hold", "Completed"), "Active", "project status")
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO projects(name, description, deadline, status) VALUES (?, ?, ?, ?)",
            (name, (data.get("description") or "").strip(), data.get("deadline", ""), status)
        )
        item = conn.execute("SELECT * FROM projects WHERE id=?", (cur.lastrowid,)).fetchone()
        return jsonify(dict(item)), 201

@app.put("/api/projects/<int:item_id>")
def update_project(item_id):
    data = request.get_json() or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify(error="Project name is required."), 400
    try:
        status = clean_choice(data.get("status"), ("Active", "On Hold", "Completed"), "Active", "project status")
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    with db() as conn:
        cur = conn.execute(
            "UPDATE projects SET name=?, description=?, deadline=?, status=? WHERE id=?",
            (name, (data.get("description") or "").strip(), data.get("deadline", ""),
             status, item_id)
        )
        if cur.rowcount == 0:
            return jsonify(error="Project not found."), 404
        return jsonify(dict(conn.execute("SELECT * FROM projects WHERE id=?", (item_id,)).fetchone()))

@app.delete("/api/projects/<int:item_id>")
def delete_project(item_id):
    with db() as conn:
        cur = conn.execute("DELETE FROM projects WHERE id=?", (item_id,))
        if cur.rowcount == 0:
            return jsonify(error="Project not found."), 404
        return jsonify(ok=True)

@app.post("/api/tasks")
def create_task():
    data = request.get_json() or {}
    title = (data.get("title") or "").strip()
    if not title or not data.get("project_id"):
        return jsonify(error="Task title and project are required."), 400
    try:
        priority = clean_choice(data.get("priority"), ("Low", "Medium", "High"), "Medium", "priority")
        status = clean_choice(data.get("status"), ("To Do", "In Progress", "Done"), "To Do", "task status")
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    with db() as conn:
        project = conn.execute("SELECT id FROM projects WHERE id=?", (data["project_id"],)).fetchone()
        if not project:
            return jsonify(error="Selected project does not exist."), 400
        assignee_id = data.get("assignee_id") or None
        if assignee_id and not conn.execute("SELECT id FROM members WHERE id=?", (assignee_id,)).fetchone():
            return jsonify(error="Selected team member does not exist."), 400
        cur = conn.execute(
            """INSERT INTO tasks(project_id, title, description, assignee_id, priority, status, deadline)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (data["project_id"], title, (data.get("description") or "").strip(),
             assignee_id, priority, status, data.get("deadline", ""))
        )
        return jsonify(dict(conn.execute("SELECT * FROM tasks WHERE id=?", (cur.lastrowid,)).fetchone())), 201

@app.put("/api/tasks/<int:item_id>")
def update_task(item_id):
    data = request.get_json() or {}
    title = (data.get("title") or "").strip()
    if not title:
        return jsonify(error="Task title is required."), 400
    try:
        priority = clean_choice(data.get("priority"), ("Low", "Medium", "High"), "Medium", "priority")
        status = clean_choice(data.get("status"), ("To Do", "In Progress", "Done"), "To Do", "task status")
    except ValueError as exc:
        return jsonify(error=str(exc)), 400
    with db() as conn:
        if not conn.execute("SELECT id FROM projects WHERE id=?", (data.get("project_id"),)).fetchone():
            return jsonify(error="Selected project does not exist."), 400
        assignee_id = data.get("assignee_id") or None
        if assignee_id and not conn.execute("SELECT id FROM members WHERE id=?", (assignee_id,)).fetchone():
            return jsonify(error="Selected team member does not exist."), 400
        cur = conn.execute(
            """UPDATE tasks SET project_id=?, title=?, description=?, assignee_id=?,
               priority=?, status=?, deadline=? WHERE id=?""",
            (data["project_id"], title, (data.get("description") or "").strip(),
             assignee_id, priority, status, data.get("deadline", ""), item_id)
        )
        if cur.rowcount == 0:
            return jsonify(error="Task not found."), 404
        return jsonify(dict(conn.execute("SELECT * FROM tasks WHERE id=?", (item_id,)).fetchone()))

@app.patch("/api/tasks/<int:item_id>/status")
def update_task_status(item_id):
    data = request.get_json() or {}
    status = data.get("status")
    if status not in ("To Do", "In Progress", "Done"):
        return jsonify(error="Invalid task status."), 400
    with db() as conn:
        cur = conn.execute("UPDATE tasks SET status=? WHERE id=?", (status, item_id))
        if cur.rowcount == 0:
            return jsonify(error="Task not found."), 404
        return jsonify(ok=True)

@app.delete("/api/tasks/<int:item_id>")
def delete_task(item_id):
    with db() as conn:
        cur = conn.execute("DELETE FROM tasks WHERE id=?", (item_id,))
        if cur.rowcount == 0:
            return jsonify(error="Task not found."), 404
        return jsonify(ok=True)

@app.post("/api/members")
def create_member():
    data = request.get_json() or {}
    name = (data.get("name") or "").strip()
    if not name:
        return jsonify(error="Member name is required."), 400
    with db() as conn:
        cur = conn.execute(
            "INSERT INTO members(name, role, email) VALUES (?, ?, ?)",
            (name, (data.get("role") or "Team Member").strip(), (data.get("email") or "").strip())
        )
        return jsonify(dict(conn.execute("SELECT * FROM members WHERE id=?", (cur.lastrowid,)).fetchone())), 201

@app.delete("/api/members/<int:item_id>")
def delete_member(item_id):
    with db() as conn:
        cur = conn.execute("DELETE FROM members WHERE id=?", (item_id,))
        if cur.rowcount == 0:
            return jsonify(error="Member not found."), 404
        return jsonify(ok=True)

@app.errorhandler(500)
def server_error(_):
    return jsonify(error="An unexpected server error occurred."), 500

init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=os.environ.get("FLASK_DEBUG") == "1")
