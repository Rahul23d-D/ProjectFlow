# ProjectFlow — Team Project Management System

A Flask + SQLite project management workspace with a responsive dashboard and account-based sign-in.

## Features
- User registration and login with securely hashed passwords
- Session-based authentication and basic CSRF protection for state-changing requests
- Shared team workspace for authenticated users
- Dashboard with project/task statistics and completion percentage
- Create, edit and delete projects and tasks
- Assign tasks to team members; manage priorities, statuses and deadlines
- Search and filters, responsive layout, modern styling
- SQLite persistence for local development

## Run locally (Windows)
1. Open a terminal in this folder.
2. Create a virtual environment: `py -m venv venv`
3. Activate it: `venv\Scripts\activate`
4. Install packages: `python -m pip install -r requirements.txt`
5. Start the app: `python app.py`
6. Open `http://127.0.0.1:5000` and create your account.

Each teammate should create an account using the same deployed app URL and the team invite code. Accounts share one workspace; this prototype does not yet have per-project permissions or role-based access control. If `TEAM_INVITE_CODE` is not configured, registration is open to anyone who can reach the site.

## GitHub
Commit the source files, but do not commit `venv/`, `__pycache__/`, `.env`, or `projectflow.db`. Use environment variables for secrets.

## Deploy on Render
- Push this repository to GitHub.
- In Render, create a new **Web Service** and connect the repository.
- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app`
- Add environment variable `SECRET_KEY` with a long random value.
- Add `TEAM_INVITE_CODE` and share that code privately with your teammates. Registration will require it.
- Set `FLASK_ENV` to `production` so session cookies use the secure flag behind HTTPS.

Important: SQLite on many ephemeral hosting disks can reset on redeploy/restart. For a persistent public deployment, attach a persistent disk and store the SQLite database there, or migrate to a managed PostgreSQL database. The current app uses a local SQLite file, so treat the Render deployment as a demo until persistent storage is configured.

## Files
- `app.py`: Flask routes, authentication, APIs and SQLite access.
- `templates/index.html`: authenticated workspace layout.
- `templates/login.html`: sign-in and registration screen.
- `static/style.css`: dashboard styling and responsive layout.
- `static/auth.css`: authentication screen styling.
- `static/app.js`: dashboard rendering and API interactions.
- `static/auth.js`: sign-in and registration interactions.

## Security notes
Passwords are stored as Werkzeug password hashes, not plain text. Use a unique production `SECRET_KEY`. This is a learning/demo app: before real production use, add account recovery, rate limiting, stronger authorization/roles, audit logging, and a managed persistent database.
