from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3, os
from functools import wraps
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SKILLBRIDGE_SECRET", "change-this-demo-secret")
DB = os.path.join(os.path.dirname(__file__), "skillbridge.db")

def db():
    conn = sqlite3.connect(DB)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
          email TEXT UNIQUE NOT NULL, password TEXT NOT NULL,
          role TEXT NOT NULL CHECK(role IN ('student','employer','admin')),
          skills TEXT DEFAULT '', bio TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS opportunities(
          id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL,
          organization TEXT NOT NULL, description TEXT NOT NULL,
          skills TEXT NOT NULL, category TEXT NOT NULL, posted_by INTEGER,
          status TEXT DEFAULT 'open', created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          FOREIGN KEY(posted_by) REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS applications(
          id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
          opportunity_id INTEGER NOT NULL, message TEXT DEFAULT '',
          status TEXT DEFAULT 'submitted', created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          UNIQUE(user_id, opportunity_id),
          FOREIGN KEY(user_id) REFERENCES users(id),
          FOREIGN KEY(opportunity_id) REFERENCES opportunities(id));
        """)
        if not c.execute("SELECT id FROM users WHERE email='admin@skillbridge.local'").fetchone():
            c.execute("INSERT INTO users(name,email,password,role,bio) VALUES(?,?,?,?,?)",
                      ("Demo Administrator","admin@skillbridge.local",
                       generate_password_hash("Admin@123"),"admin","Platform administrator"))
        if c.execute("SELECT COUNT(*) FROM opportunities").fetchone()[0] == 0:
            employer_id = c.execute("INSERT INTO users(name,email,password,role,bio) VALUES(?,?,?,?,?)",
              ("Demo Organization","demo@skillbridge.local",generate_password_hash("Demo@123"),
               "employer","Demo employer account")).lastrowid
            samples = [
              ("Junior Web Developer Intern","BrightByte Studio","Build responsive pages, fix UI issues, and collaborate with a mentor.","HTML, CSS, JavaScript","Web Development"),
              ("IT Support Trainee","Northstar Services","Help document common support issues and assist with basic troubleshooting.","Networking, Windows, Communication","IT Support"),
              ("Data Assistant Micro-Project","InsightWorks","Clean a small sample dataset and prepare a short summary for review.","Excel, Python, Data Analysis","Data & Analytics"),
              ("UI Design Micro-Internship","PixelNest","Create a low-fidelity user flow and clickable prototype for a small feature.","Figma, UI Design, Communication","Design")
            ]
            c.executemany("INSERT INTO opportunities(title,organization,description,skills,category,posted_by) VALUES(?,?,?,?,?,?)",
                          [(a,b,d,s,cat,employer_id) for a,b,d,s,cat in samples])

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please sign in to continue.", "warning")
            return redirect(url_for("login"))
        return fn(*args, **kwargs)
    return wrapped

def role_required(*roles):
    def deco(fn):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            if not session.get("user_id"):
                return redirect(url_for("login"))
            if session.get("role") not in roles:
                flash("You do not have permission for that action.", "danger")
                return redirect(url_for("dashboard"))
            return fn(*args, **kwargs)
        return wrapped
    return deco

@app.route("/")
def index():
    with db() as c:
        items = c.execute("SELECT * FROM opportunities WHERE status='open' ORDER BY id DESC LIMIT 6").fetchall()
    return render_template("index.html", items=items)

@app.route("/register", methods=["GET","POST"])
def register():
    if request.method == "POST":
        name=request.form.get("name","").strip()
        email=request.form.get("email","").strip().lower()
        password=request.form.get("password","")
        role=request.form.get("role","student")
        if not name or not email or len(password)<8 or role not in ("student","employer"):
            flash("Enter a name, valid email, password of at least 8 characters, and allowed role.", "danger")
            return render_template("register.html")
        try:
            with db() as c:
                c.execute("INSERT INTO users(name,email,password,role) VALUES(?,?,?,?)",
                          (name,email,generate_password_hash(password),role))
            flash("Account created. Please sign in.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("That email is already registered.", "danger")
    return render_template("register.html")

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method=="POST":
        email=request.form.get("email","").strip().lower()
        password=request.form.get("password","")
        with db() as c: user=c.execute("SELECT * FROM users WHERE email=?",(email,)).fetchone()
        if user and check_password_hash(user["password"],password):
            session.clear()
            session["user_id"]=user["id"]; session["name"]=user["name"]; session["role"]=user["role"]
            flash("Welcome back, "+user["name"]+".", "success")
            return redirect(url_for("dashboard"))
        flash("Email or password was not correct.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have signed out.", "success")
    return redirect(url_for("index"))

@app.route("/opportunities")
def opportunities():
    q=request.args.get("q","").strip()
    category=request.args.get("category","").strip()
    sql="SELECT * FROM opportunities WHERE status='open'"
    args=[]
    if q:
        sql += " AND (title LIKE ? OR organization LIKE ? OR skills LIKE ? OR description LIKE ?)"
        args += [f"%{q}%"]*4
    if category:
        sql += " AND category=?"; args.append(category)
    sql += " ORDER BY created_at DESC"
    with db() as c:
        items=c.execute(sql,args).fetchall()
        categories=[r["category"] for r in c.execute("SELECT DISTINCT category FROM opportunities ORDER BY category").fetchall()]
    return render_template("opportunities.html",items=items,q=q,category=category,categories=categories)

@app.route("/apply/<int:oid>", methods=["POST"])
@login_required
@role_required("student")
def apply(oid):
    message=request.form.get("message","").strip()[:1000]
    try:
        with db() as c:
            exists=c.execute("SELECT id FROM opportunities WHERE id=? AND status='open'",(oid,)).fetchone()
            if not exists:
                flash("This opportunity is no longer open.", "warning")
            else:
                c.execute("INSERT INTO applications(user_id,opportunity_id,message) VALUES(?,?,?)",
                          (session["user_id"],oid,message))
                flash("Application submitted successfully.", "success")
    except sqlite3.IntegrityError:
        flash("You have already applied to this opportunity.", "warning")
    return redirect(request.referrer or url_for("opportunities"))

@app.route("/dashboard")
@login_required
def dashboard():
    with db() as c:
        user=c.execute("SELECT * FROM users WHERE id=?",(session["user_id"],)).fetchone()
        if session["role"]=="student":
            apps=c.execute("""SELECT a.*,o.title,o.organization,o.category FROM applications a
              JOIN opportunities o ON o.id=a.opportunity_id WHERE a.user_id=? ORDER BY a.created_at DESC""",
              (session["user_id"],)).fetchall()
            items=[]
        elif session["role"]=="employer":
            items=c.execute("SELECT * FROM opportunities WHERE posted_by=? ORDER BY created_at DESC",(session["user_id"],)).fetchall()
            apps=c.execute("""SELECT a.*,u.name applicant,o.title FROM applications a
              JOIN users u ON u.id=a.user_id JOIN opportunities o ON o.id=a.opportunity_id
              WHERE o.posted_by=? ORDER BY a.created_at DESC""",(session["user_id"],)).fetchall()
        else:
            items=c.execute("SELECT * FROM opportunities ORDER BY created_at DESC").fetchall()
            apps=c.execute("""SELECT a.*,u.name applicant,o.title FROM applications a
              JOIN users u ON u.id=a.user_id JOIN opportunities o ON o.id=a.opportunity_id
              ORDER BY a.created_at DESC""").fetchall()
    return render_template("dashboard.html",user=user,items=items,apps=apps)

@app.route("/profile", methods=["GET","POST"])
@login_required
def profile():
    if request.method=="POST":
        skills=request.form.get("skills","").strip()[:500]
        bio=request.form.get("bio","").strip()[:1000]
        with db() as c: c.execute("UPDATE users SET skills=?,bio=? WHERE id=?",(skills,bio,session["user_id"]))
        flash("Profile updated.", "success")
        return redirect(url_for("profile"))
    with db() as c: user=c.execute("SELECT * FROM users WHERE id=?",(session["user_id"],)).fetchone()
    return render_template("profile.html",user=user)

@app.route("/opportunity/new", methods=["GET","POST"])
@login_required
@role_required("employer","admin")
def new_opportunity():
    if request.method=="POST":
        title=request.form.get("title","").strip()
        organization=request.form.get("organization","").strip()
        description=request.form.get("description","").strip()
        skills=request.form.get("skills","").strip()
        category=request.form.get("category","").strip()
        if not all([title,organization,description,skills,category]):
            flash("Please complete every field.", "danger")
        else:
            with db() as c:
                c.execute("INSERT INTO opportunities(title,organization,description,skills,category,posted_by) VALUES(?,?,?,?,?,?)",
                          (title,organization,description,skills,category,session["user_id"]))
            flash("Opportunity published.", "success")
            return redirect(url_for("dashboard"))
    return render_template("new_opportunity.html")

@app.route("/application/<int:aid>/status", methods=["POST"])
@login_required
@role_required("employer","admin")
def application_status(aid):
    status=request.form.get("status","")
    if status not in ("reviewing","shortlisted","declined","accepted"):
        flash("Invalid status.", "danger")
    else:
        with db() as c:
            if session["role"]=="admin":
                c.execute("UPDATE applications SET status=? WHERE id=?",(status,aid))
            else:
                c.execute("""UPDATE applications SET status=? WHERE id=? AND opportunity_id IN
                    (SELECT id FROM opportunities WHERE posted_by=?)""",(status,aid,session["user_id"]))
        flash("Application status updated if the record belongs to your account.", "success")
    return redirect(url_for("dashboard"))

@app.route("/admin/opportunity/<int:oid>/toggle", methods=["POST"])
@login_required
@role_required("admin")
def toggle_opportunity(oid):
    with db() as c:
        row=c.execute("SELECT status FROM opportunities WHERE id=?",(oid,)).fetchone()
        if row:
            new="closed" if row["status"]=="open" else "open"
            c.execute("UPDATE opportunities SET status=? WHERE id=?",(new,oid))
            flash("Opportunity status changed to "+new+".", "success")
    return redirect(url_for("dashboard"))

@app.route("/health")
def health():
    return {"status":"ok","application":"SkillBridge","database":"SQLite"}

if __name__ == "__main__":
    init_db()
    app.run(debug=True)
