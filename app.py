import os
from datetime import datetime, date
from urllib.parse import urlparse

from dotenv import load_dotenv
from flask import Flask, flash, redirect, render_template, request, url_for
from flask_login import LoginManager, UserMixin, current_user, login_required, login_user, logout_user
from flask_sqlalchemy import SQLAlchemy
from flask_wtf.csrf import CSRFProtect
from werkzeug.security import check_password_hash, generate_password_hash

load_dotenv()

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "local-development-key-change-me")
database_url = os.getenv("DATABASE_URL", "").strip()

if database_url:
    if database_url.startswith("postgres://"):
        database_url = database_url.replace("postgres://", "postgresql+psycopg://", 1)
    elif database_url.startswith("postgresql://") and "+psycopg" not in database_url:
        database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)
    app.config["SQLALCHEMY_DATABASE_URI"] = database_url
else:
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(app.root_path, "projectflow.db")

app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
if os.getenv("VERCEL") or os.getenv("FLASK_ENV") == "production":
    app.config["SESSION_COOKIE_SECURE"] = True

db = SQLAlchemy(app)
csrf = CSRFProtect(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"
login_manager.login_message = "Please sign in to access your workspace."
login_manager.login_message_category = "info"


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(160), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    @property
    def first_name(self):
        return (self.name or "").strip().split(" ")[0] if self.name else "there"

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(140), nullable=False)
    description = db.Column(db.Text, default="")
    status = db.Column(db.String(30), default="Active", nullable=False)
    deadline = db.Column(db.Date, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    tasks = db.relationship("Task", backref="project", cascade="all, delete-orphan", lazy=True)


class Task(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, default="")
    status = db.Column(db.String(30), default="To Do", nullable=False)
    priority = db.Column(db.String(20), default="Medium", nullable=False)
    deadline = db.Column(db.Date, nullable=True)
    project_id = db.Column(db.Integer, db.ForeignKey("project.id"), nullable=False)
    assignee_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    assignee = db.relationship("User", foreign_keys=[assignee_id])


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


@app.context_processor
def inject_globals():
    hour = datetime.now().hour
    greeting = "Good morning" if hour < 12 else ("Good afternoon" if hour < 17 else "Good evening")
    return {"app_greeting": greeting, "today": date.today()}


@app.route("/")
@login_required
def dashboard():
    projects = Project.query.order_by(Project.created_at.desc()).all()
    tasks = Task.query.order_by(Task.created_at.desc()).limit(8).all()
    total_tasks = Task.query.count()
    completed = Task.query.filter_by(status="Done").count()
    active_projects = Project.query.filter_by(status="Active").count()
    overdue = Task.query.filter(Task.deadline < date.today(), Task.status != "Done").count()
    progress = round((completed / total_tasks) * 100) if total_tasks else 0
    return render_template(
        "dashboard.html",
        projects=projects,
        tasks=tasks,
        total_tasks=total_tasks,
        completed=completed,
        pending=total_tasks - completed,
        active_projects=active_projects,
        overdue=overdue,
        progress=progress,
    )


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user, remember=bool(request.form.get("remember")))
            flash(f"Welcome back, {user.first_name}.", "success")
            return redirect(url_for("dashboard"))
        flash("That email and password combination was not recognised.", "error")
    return render_template("auth.html", mode="login")


@app.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        name = " ".join(request.form.get("name", "").split())
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        invite = request.form.get("invite_code", "").strip()
        required_invite = os.getenv("TEAM_INVITE_CODE", "").strip()

        if len(name) < 2:
            flash("Please enter your full name.", "error")
        elif "@" not in email or "." not in email.split("@")[-1]:
            flash("Enter a valid email address.", "error")
        elif len(password) < 8:
            flash("Use a password with at least 8 characters.", "error")
        elif password != confirm:
            flash("Your passwords do not match.", "error")
        elif required_invite and invite != required_invite:
            flash("The team invite code is not valid.", "error")
        elif User.query.filter_by(email=email).first():
            flash("An account with that email already exists. Please sign in.", "error")
        else:
            user = User(name=name, email=email)
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            login_user(user)
            flash("Your account is ready. Welcome to ProjectFlow!", "success")
            return redirect(url_for("dashboard"))
    return render_template("auth.html", mode="register")


@app.post("/logout")
@login_required
def logout():
    logout_user()
    flash("You have been signed out.", "success")
    return redirect(url_for("login"))


@app.route("/projects", methods=["GET", "POST"])
@login_required
def projects():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        status = request.form.get("status", "Active")
        deadline_text = request.form.get("deadline", "").strip()
        if not name:
            flash("A project name is required.", "error")
        elif status not in ("Active", "On Hold", "Completed"):
            flash("Choose a valid project status.", "error")
        else:
            deadline = datetime.strptime(deadline_text, "%Y-%m-%d").date() if deadline_text else None
            db.session.add(Project(name=name, description=description, status=status, deadline=deadline))
            db.session.commit()
            flash("Project created successfully.", "success")
            return redirect(url_for("projects"))
    all_projects = Project.query.order_by(Project.created_at.desc()).all()
    return render_template("projects.html", projects=all_projects)


@app.post("/projects/<int:project_id>/delete")
@login_required
def delete_project(project_id):
    project = db.get_or_404(Project, project_id)
    db.session.delete(project)
    db.session.commit()
    flash("Project and its tasks were deleted.", "success")
    return redirect(url_for("projects"))


@app.route("/tasks", methods=["GET", "POST"])
@login_required
def tasks():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        project_id = request.form.get("project_id", type=int)
        priority = request.form.get("priority", "Medium")
        deadline_text = request.form.get("deadline", "").strip()
        description = request.form.get("description", "").strip()
        project = db.session.get(Project, project_id) if project_id else None
        if not title:
            flash("A task title is required.", "error")
        elif not project:
            flash("Choose a project for this task.", "error")
        elif priority not in ("Low", "Medium", "High"):
            flash("Choose a valid priority.", "error")
        else:
            deadline = datetime.strptime(deadline_text, "%Y-%m-%d").date() if deadline_text else None
            task = Task(title=title, description=description, project_id=project.id,
                        priority=priority, deadline=deadline, assignee_id=current_user.id)
            db.session.add(task)
            db.session.commit()
            flash("Task added to your workspace.", "success")
            return redirect(url_for("tasks"))
    all_tasks = Task.query.order_by(Task.created_at.desc()).all()
    all_projects = Project.query.order_by(Project.name.asc()).all()
    return render_template("tasks.html", tasks=all_tasks, projects=all_projects)


@app.post("/tasks/<int:task_id>/toggle")
@login_required
def toggle_task(task_id):
    task = db.get_or_404(Task, task_id)
    task.status = "Done" if task.status != "Done" else "To Do"
    db.session.commit()
    flash("Task status updated.", "success")
    return redirect(request.referrer or url_for("tasks"))


@app.post("/tasks/<int:task_id>/delete")
@login_required
def delete_task(task_id):
    task = db.get_or_404(Task, task_id)
    db.session.delete(task)
    db.session.commit()
    flash("Task deleted.", "success")
    return redirect(url_for("tasks"))


@app.route("/team")
@login_required
def team():
    members = User.query.order_by(User.created_at.asc()).all()
    return render_template("team.html", members=members)


@app.get("/health")
def health():
    return {"status": "ok", "app": "ProjectFlow"}


with app.app_context():
    db.create_all()


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "false").lower() == "true")
