# ProjectFlow Pro

A polished, responsive project-management workspace built with Flask, SQLAlchemy, PostgreSQL/SQLite, Flask-Login and Flask-WTF.

## Features
- Account registration, secure password hashing, login, remember-me and logout.
- Session-protected workspace and CSRF protection on all forms.
- Personalized dashboard greeting based on the signed-in account. It never uses a hardcoded sample name.
- Project creation, status, deadline and deletion.
- Task creation, priority, deadline, completion toggle and deletion.
- Live dashboard statistics, progress overview, overdue task count and recent tasks.
- Team directory showing registered accounts.
- Responsive dark glassmorphism interface.
- SQLite for local development and PostgreSQL support for deployment.

## Run locally (Windows PowerShell)
1. Extract the ZIP.
2. Open the extracted `ProjectFlow_Pro` folder in VS Code.
3. Open Terminal and run:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python app.py
```

4. Open http://127.0.0.1:5000

If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that terminal, then activate again.

## Team access
- Create your own account first.
- Share `/register` with teammates.
- To require an invite code, set `TEAM_INVITE_CODE` in `.env` and share that code privately.
- All authenticated users share the same workspace data. This starter does not implement per-project role permissions.

## Deploy to Vercel
This project includes `vercel.json` and exposes the Flask WSGI app as `app` in `app.py`.

1. Push this folder's contents to a GitHub repository.
2. Import the repository into Vercel.
3. Add these environment variables in Vercel Project Settings → Environment Variables:
   - `SECRET_KEY`: a long, random secret.
   - `DATABASE_URL`: a managed PostgreSQL connection string (for example, from Neon).
   - `TEAM_INVITE_CODE`: optional; leave unset if you do not want an invite code.
4. Redeploy after adding environment variables.

**Important:** Do not rely on SQLite on Vercel for production data. Serverless deployments do not provide durable local filesystem storage. Use PostgreSQL and set `DATABASE_URL`. The app converts standard `postgresql://` and legacy `postgres://` URLs to the psycopg SQLAlchemy driver.

## GitHub update commands
From the project folder:

```powershell
git add .
git commit -m "Upgrade ProjectFlow UI and features"
git push
```

If you are replacing the old project in the existing repository, back up your current folder first and then copy these files into the repository folder.


### Interface layout
The workspace uses a horizontal top navigation bar for Overview, Projects, Tasks, and Team. On narrow screens, the navigation becomes horizontally scrollable while the dashboard content remains responsive.
