# SkillBridge — Student Skills & Micro-Internship Matching Platform

A runnable BS IT full-stack project prototype built with Python Flask, SQLite, HTML and CSS.

## Run locally
1. Install Python 3.10+.
2. Open a terminal in this folder.
3. Create a virtual environment (recommended): `python -m venv .venv`
4. Activate it, then install dependencies: `pip install -r requirements.txt`
5. Start: `python app.py`
6. Open `http://127.0.0.1:5000`

The database and demo data are initialized automatically on first run.

## Demo accounts
- Admin: `admin@skillbridge.local` / `Admin@123`
- Employer: `demo@skillbridge.local` / `Demo@123`
- Students can register from the website.

## Main features
- Student and employer registration, hashed passwords, sign-in and sign-out
- Search/filter opportunities by keyword and category
- Student profile skills/bio
- Apply to open opportunities with duplicate-application prevention
- Employer/admin opportunity posting
- Application status tracking and role-aware access checks
- Admin opportunity open/close controls
- JSON health endpoint at `/health`

## Academic honesty / deployment
This is a working educational prototype. Replace the demo secret key, configure production settings, add CSRF protection, rate limiting, HTTPS, backups, and privacy/security review before public deployment. Use your own screenshots and explain the code during your viva.
