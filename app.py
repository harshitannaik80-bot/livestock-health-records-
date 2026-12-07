"""Livestock Health Record Management - Flask backend (SQLite)."""
import os
import secrets
import sqlite3
from datetime import date, datetime, timedelta
from functools import wraps

from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
os.makedirs(INSTANCE_DIR, exist_ok=True)
DATABASE = os.environ.get("DATABASE_PATH", os.path.join(INSTANCE_DIR, "livestock.db"))

app = Flask(__name__)


def _load_secret_key():
    key = os.environ.get("SECRET_KEY")
    if key:
        return key
    path = os.path.join(INSTANCE_DIR, "secret.key")
    if not os.path.exists(path):
        with open(path, "w") as f:
            f.write(secrets.token_hex(32))
    with open(path) as f:
        return f.read().strip()


app.config.update(
    SECRET_KEY=_load_secret_key(),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    PERMANENT_SESSION_LIFETIME=timedelta(days=14),
)

ANIMAL_TYPES = {"Cow": "COW", "Buffalo": "BUF", "Goat": "GOT", "Sheep": "SHP",
                "Bull/Ox": "OXN", "Pig": "PIG", "Poultry": "PLT", "Other": "ANM"}
DUE_SOON_DAYS = 14


# ---------------------------------------------------------------- database
def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    with open(os.path.join(BASE_DIR, "schema.sql")) as f:
        script = f.read()
    db = sqlite3.connect(DATABASE)
    db.executescript(script)
    db.commit()
    db.close()


init_db()


# ---------------------------------------------------------------- security
def csrf_token():
    if "_csrf" not in session:
        session["_csrf"] = secrets.token_hex(16)
    return session["_csrf"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def csrf_protect():
    if request.method == "POST":
        sent = request.form.get("_csrf", "")
        if not sent or not secrets.compare_digest(sent, session.get("_csrf", "")):
            abort(400, "Invalid or missing form token. Please go back and try again.")


@app.after_request
def security_headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "SAMEORIGIN"
    resp.headers["Referrer-Policy"] = "same-origin"
    return resp


def login_required(view):
    @wraps(view)
    def wrapped(*a, **kw):
        if not session.get("user_id"):
            flash("Please log in to continue.", "warn")
            return redirect(url_for("login", next=request.path))
        return view(*a, **kw)
    return wrapped


@app.before_request
def load_user():
    g.user = None
    uid = session.get("user_id")
    if uid:
        g.user = get_db().execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        if g.user is None:
            session.clear()


def get_animal_or_404(animal_id):
    row = get_db().execute(
        "SELECT * FROM animals WHERE id = ? AND user_id = ?",
        (animal_id, g.user["id"])).fetchone()
    if row is None:
        abort(404)
    return row


# ---------------------------------------------------------------- helpers
def clean(name, maxlen=300):
    return (request.form.get(name) or "").strip()[:maxlen]


def valid_date(text):
    try:
        datetime.strptime(text, "%Y-%m-%d")
        return True
    except (TypeError, ValueError):
        return False


def next_animal_code(db, user_id, animal_type):
    prefix = ANIMAL_TYPES.get(animal_type, "ANM")
    rows = db.execute("SELECT animal_code FROM animals WHERE user_id = ? AND animal_code LIKE ?",
                      (user_id, prefix + "%")).fetchall()
    highest = 0
    for r in rows:
        tail = r["animal_code"][len(prefix):]
        if tail.isdigit():
            highest = max(highest, int(tail))
    return f"{prefix}{highest + 1:03d}"


def days_until(due):
    return (datetime.strptime(due, "%Y-%m-%d").date() - date.today()).days


@app.template_filter("pretty_date")
def pretty_date(value):
    if not value:
        return "-"
    try:
        return datetime.strptime(value, "%Y-%m-%d").strftime("%d %b %Y")
    except ValueError:
        return value


app.jinja_env.globals["days_until"] = days_until
app.jinja_env.globals["today"] = lambda: date.today().isoformat()
app.jinja_env.globals["ANIMAL_TYPES"] = list(ANIMAL_TYPES)


# ---------------------------------------------------------------- auth
@app.route("/")
def index():
    if g.user:
        return redirect(url_for("dashboard"))
    return render_template("home.html")


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if g.user:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        name, email = clean("full_name", 100), clean("email", 120).lower()
        farm, phone = clean("farm_name", 120), clean("phone", 30)
        pw, pw2 = request.form.get("password", ""), request.form.get("confirm", "")
        error = None
        if not name:
            error = "Please enter your name."
        elif "@" not in email or "." not in email.split("@")[-1]:
            error = "Please enter a valid email address."
        elif len(pw) < 6:
            error = "Password must be at least 6 characters."
        elif pw != pw2:
            error = "Passwords do not match."
        db = get_db()
        if not error and db.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
            error = "An account with this email already exists. Try logging in."
        if error:
            flash(error, "error")
            return render_template("signup.html", form=request.form)
        cur = db.execute(
            "INSERT INTO users (full_name, email, password_hash, farm_name, phone) VALUES (?,?,?,?,?)",
            (name, email, generate_password_hash(pw), farm, phone))
        db.commit()
        session.clear()
        session["user_id"] = cur.lastrowid
        session.permanent = True
        flash("Account created. Welcome!", "ok")
        return redirect(url_for("dashboard"))
    return render_template("signup.html", form={})


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email, pw = clean("email", 120).lower(), request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], pw):
            session.clear()
            session["user_id"] = user["id"]
            session.permanent = True
            nxt = request.args.get("next", "")
            if not nxt.startswith("/") or nxt.startswith("//"):
                nxt = url_for("dashboard")
            return redirect(nxt)
        flash("Incorrect email or password.", "error")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "ok")
    return redirect(url_for("login"))


# ---------------------------------------------------------------- dashboard
@app.route("/dashboard")
@login_required
def dashboard():
    db, uid = get_db(), g.user["id"]
    counts = {
        "animals": db.execute("SELECT COUNT(*) FROM animals WHERE user_id=?", (uid,)).fetchone()[0],
        "health": db.execute("""SELECT COUNT(*) FROM health_records h JOIN animals a ON a.id=h.animal_id
                                WHERE a.user_id=?""", (uid,)).fetchone()[0],
        "vacc": db.execute("""SELECT COUNT(*) FROM vaccinations v JOIN animals a ON a.id=v.animal_id
                              WHERE a.user_id=?""", (uid,)).fetchone()[0],
    }
    # Latest vaccination per animal+vaccine that has a due date -> reminders
    rows = db.execute("""
        SELECT v.*, a.name AS animal_name, a.animal_code, a.id AS aid
        FROM vaccinations v JOIN animals a ON a.id = v.animal_id
        WHERE a.user_id = ? AND v.next_due_date IS NOT NULL AND v.next_due_date <> ''
          AND v.given_date = (SELECT MAX(v2.given_date) FROM vaccinations v2
                              WHERE v2.animal_id = v.animal_id AND v2.vaccine_name = v.vaccine_name)
        ORDER BY v.next_due_date""", (uid,)).fetchall()
    overdue = [r for r in rows if days_until(r["next_due_date"]) < 0]
    soon = [r for r in rows if 0 <= days_until(r["next_due_date"]) <= DUE_SOON_DAYS]
    later = [r for r in rows if days_until(r["next_due_date"]) > DUE_SOON_DAYS][:5]
    recent = db.execute("""
        SELECT h.*, a.name AS animal_name, a.animal_code, a.id AS aid
        FROM health_records h JOIN animals a ON a.id=h.animal_id
        WHERE a.user_id=? ORDER BY h.visit_date DESC, h.id DESC LIMIT 5""", (uid,)).fetchall()
    return render_template("dashboard.html", counts=counts, overdue=overdue, soon=soon,
                           later=later, recent=recent, soon_days=DUE_SOON_DAYS)


# ---------------------------------------------------------------- animals
@app.route("/animals")
@login_required
def animals():
    q = request.args.get("q", "").strip()
    sql = "SELECT * FROM animals WHERE user_id = ?"
    args = [g.user["id"]]
    if q:
        sql += " AND (name LIKE ? OR animal_code LIKE ? OR type LIKE ? OR breed LIKE ?)"
        args += [f"%{q}%"] * 4
    sql += " ORDER BY animal_code"
    return render_template("animals.html", animals=get_db().execute(sql, args).fetchall(), q=q)


def _animal_form_values():
    age_raw = clean("age_years", 10)
    try:
        age = float(age_raw) if age_raw else None
        if age is not None and not (0 <= age <= 60):
            raise ValueError
    except ValueError:
        return None, "Age must be a number between 0 and 60."
    vals = dict(name=clean("name", 80), type=clean("type", 30), breed=clean("breed", 80),
                age_years=age, gender=clean("gender", 10), farm_details=clean("farm_details", 300))
    if not vals["name"]:
        return None, "Animal name is required."
    if vals["type"] not in ANIMAL_TYPES:
        return None, "Please choose an animal type."
    return vals, None


@app.route("/animals/new", methods=["GET", "POST"])
@login_required
def animal_new():
    if request.method == "POST":
        vals, err = _animal_form_values()
        if err:
            flash(err, "error")
            return render_template("animal_form.html", animal=request.form, mode="new")
        db = get_db()
        code = next_animal_code(db, g.user["id"], vals["type"])
        cur = db.execute("""INSERT INTO animals (user_id, animal_code, name, type, breed, age_years, gender, farm_details)
                            VALUES (?,?,?,?,?,?,?,?)""",
                         (g.user["id"], code, vals["name"], vals["type"], vals["breed"],
                          vals["age_years"], vals["gender"], vals["farm_details"]))
        db.commit()
        flash(f"Animal registered with ID {code}.", "ok")
        return redirect(url_for("animal_detail", animal_id=cur.lastrowid))
    return render_template("animal_form.html", animal={}, mode="new")


@app.route("/animals/<int:animal_id>/edit", methods=["GET", "POST"])
@login_required
def animal_edit(animal_id):
    animal = get_animal_or_404(animal_id)
    if request.method == "POST":
        vals, err = _animal_form_values()
        if err:
            flash(err, "error")
            return render_template("animal_form.html", animal=request.form, mode="edit", orig=animal)
        db = get_db()
        db.execute("""UPDATE animals SET name=?, type=?, breed=?, age_years=?, gender=?, farm_details=?
                      WHERE id=?""", (vals["name"], vals["type"], vals["breed"], vals["age_years"],
                                      vals["gender"], vals["farm_details"], animal_id))
        db.commit()
        flash("Animal details updated.", "ok")
        return redirect(url_for("animal_detail", animal_id=animal_id))
    return render_template("animal_form.html", animal=animal, mode="edit", orig=animal)


@app.route("/animals/<int:animal_id>/delete", methods=["POST"])
@login_required
def animal_delete(animal_id):
    animal = get_animal_or_404(animal_id)
    db = get_db()
    db.execute("DELETE FROM animals WHERE id = ?", (animal_id,))
    db.commit()
    flash(f"{animal['name']} ({animal['animal_code']}) and all its records were deleted.", "ok")
    return redirect(url_for("animals"))


@app.route("/animals/<int:animal_id>")
@login_required
def animal_detail(animal_id):
    animal = get_animal_or_404(animal_id)
    db = get_db()
    health = db.execute("SELECT * FROM health_records WHERE animal_id=? ORDER BY visit_date DESC, id DESC",
                        (animal_id,)).fetchall()
    vacc = db.execute("SELECT * FROM vaccinations WHERE animal_id=? ORDER BY given_date DESC, id DESC",
                      (animal_id,)).fetchall()
    # Combined history timeline (health history in one view)
    timeline = [dict(kind="health", date=r["visit_date"], id=r["id"], row=r) for r in health] + \
               [dict(kind="vaccine", date=r["given_date"], id=r["id"], row=r) for r in vacc]
    timeline.sort(key=lambda t: (t["date"], t["id"]), reverse=True)
    return render_template("animal_detail.html", animal=animal, health=health, vacc=vacc,
                           timeline=timeline, soon_days=DUE_SOON_DAYS)


# ---------------------------------------------------------------- health records
@app.route("/animals/<int:animal_id>/health/new", methods=["GET", "POST"])
@login_required
def health_new(animal_id):
    animal = get_animal_or_404(animal_id)
    if request.method == "POST":
        visit, symptoms = clean("visit_date", 10), clean("symptoms", 1000)
        err = None
        if not valid_date(visit):
            err = "Please enter a valid visit date."
        elif visit > date.today().isoformat():
            err = "Visit date cannot be in the future."
        elif not symptoms:
            err = "Please describe the symptoms or health observation."
        if err:
            flash(err, "error")
            return render_template("health_form.html", animal=animal, form=request.form)
        db = get_db()
        db.execute("""INSERT INTO health_records (animal_id, visit_date, symptoms, treatment, vet_name, vet_phone, notes)
                      VALUES (?,?,?,?,?,?,?)""",
                   (animal_id, visit, symptoms, clean("treatment", 1000), clean("vet_name", 100),
                    clean("vet_phone", 30), clean("notes", 1000)))
        db.commit()
        flash("Health record saved.", "ok")
        return redirect(url_for("animal_detail", animal_id=animal_id) + "#history")
    return render_template("health_form.html", animal=animal, form={})


@app.route("/animals/<int:animal_id>/health/<int:rec_id>/delete", methods=["POST"])
@login_required
def health_delete(animal_id, rec_id):
    get_animal_or_404(animal_id)
    db = get_db()
    db.execute("DELETE FROM health_records WHERE id=? AND animal_id=?", (rec_id, animal_id))
    db.commit()
    flash("Health record deleted.", "ok")
    return redirect(url_for("animal_detail", animal_id=animal_id) + "#history")


# ---------------------------------------------------------------- vaccinations
@app.route("/animals/<int:animal_id>/vaccination/new", methods=["GET", "POST"])
@login_required
def vacc_new(animal_id):
    animal = get_animal_or_404(animal_id)
    if request.method == "POST":
        vaccine, given = clean("vaccine_name", 100), clean("given_date", 10)
        due = clean("next_due_date", 10)
        err = None
        if not vaccine:
            err = "Please enter the vaccine name."
        elif not valid_date(given):
            err = "Please enter a valid vaccination date."
        elif given > date.today().isoformat():
            err = "Vaccination date cannot be in the future."
        elif due and not valid_date(due):
            err = "Next due date is not valid."
        elif due and due <= given:
            err = "Next due date must be after the vaccination date."
        if err:
            flash(err, "error")
            return render_template("vacc_form.html", animal=animal, form=request.form)
        db = get_db()
        db.execute("""INSERT INTO vaccinations (animal_id, vaccine_name, given_date, next_due_date, vet_name, vet_phone, notes)
                      VALUES (?,?,?,?,?,?,?)""",
                   (animal_id, vaccine, given, due or None, clean("vet_name", 100),
                    clean("vet_phone", 30), clean("notes", 1000)))
        db.commit()
        flash("Vaccination saved.", "ok")
        return redirect(url_for("animal_detail", animal_id=animal_id) + "#vaccinations")
    return render_template("vacc_form.html", animal=animal, form={})


@app.route("/animals/<int:animal_id>/vaccination/<int:rec_id>/delete", methods=["POST"])
@login_required
def vacc_delete(animal_id, rec_id):
    get_animal_or_404(animal_id)
    db = get_db()
    db.execute("DELETE FROM vaccinations WHERE id=? AND animal_id=?", (rec_id, animal_id))
    db.commit()
    flash("Vaccination record deleted.", "ok")
    return redirect(url_for("animal_detail", animal_id=animal_id) + "#vaccinations")


# ---------------------------------------------------------------- errors
@app.errorhandler(404)
def not_found(_e):
    return render_template("error.html", code=404, message="That page or record was not found."), 404


@app.errorhandler(400)
def bad_request(e):
    return render_template("error.html", code=400, message=getattr(e, "description", "Bad request.")), 400


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=False)
