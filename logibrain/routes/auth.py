import functools
import re
import time

from flask import (Blueprint, flash, g, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

from db import get_db

bp = Blueprint("auth", __name__)

# Failed-login limiter (kept in memory: fine for a single-process prototype).
MAX_FAILS, WINDOW_SECONDS = 5, 300
_FAILS = {}


def _recent_fails(key):
    now = time.time()
    recent = [t for t in _FAILS.get(key, []) if now - t < WINDOW_SECONDS]
    _FAILS[key] = recent
    return recent

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\d{10}$")


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def password_problem(password):
    if len(password) < 8:
        return "Password must be at least 8 characters."
    if not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password):
        return "Password must contain at least one letter and one number."
    return None


def safe_next(target):
    """Only allow redirects to pages inside this site."""
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return url_for("main.dashboard")


@bp.route("/signup", methods=["GET", "POST"])
def signup():
    if g.user:
        return redirect(url_for("main.dashboard"))
    form = {}
    if request.method == "POST":
        form = {k: request.form.get(k, "").strip() for k in ("name", "email", "phone")}
        form["email"] = form["email"].lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm", "")
        error = None
        if len(form["name"]) < 2:
            error = "Enter your full name."
        elif not EMAIL_RE.match(form["email"]):
            error = "Enter a valid email address."
        elif not PHONE_RE.match(form["phone"]):
            error = "Phone number must be 10 digits."
        elif password_problem(password):
            error = password_problem(password)
        elif password != confirm:
            error = "Passwords do not match."
        else:
            db = get_db()
            if db.execute("SELECT 1 FROM users WHERE email = ?", (form["email"],)).fetchone():
                error = "An account with this email already exists. Log in instead."
            else:
                cur = db.execute(
                    "INSERT INTO users (name, email, password_hash, phone) VALUES (?, ?, ?, ?)",
                    (form["name"], form["email"], generate_password_hash(password), form["phone"]),
                )
                db.commit()
                session.clear()
                session["user_id"] = cur.lastrowid
                flash("Account created. Welcome to LOGIBRAIN!", "success")
                return redirect(url_for("main.dashboard"))
        flash(error, "danger")
    return render_template("signup.html", form=form)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("main.dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if len(_recent_fails(email)) >= MAX_FAILS:
            flash("Too many failed attempts. Please wait a few minutes and try again.", "danger")
            return render_template("login.html"), 429
        user = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            _FAILS.pop(email, None)
            session.clear()
            session["user_id"] = user["user_id"]
            return redirect(safe_next(request.args.get("next")))
        if len(_FAILS) < 10000:
            _FAILS.setdefault(email, []).append(time.time())
        flash("Incorrect email or password.", "danger")
    return render_template("login.html")


@bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("main.landing"))


@bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    """Prototype reset: verify email + registered phone, then set a new password.
    A real product would email a time-limited reset link instead."""
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        if password_problem(password):
            flash(password_problem(password), "danger")
            return render_template("forgot_password.html")
        db = get_db()
        user = db.execute("SELECT user_id FROM users WHERE email = ? AND phone = ?",
                          (email, phone)).fetchone()
        if user:
            db.execute("UPDATE users SET password_hash = ? WHERE user_id = ?",
                       (generate_password_hash(password), user["user_id"]))
            db.commit()
            flash("Password updated. You can log in now.", "success")
            return redirect(url_for("auth.login"))
        flash("Email and phone number do not match any account.", "danger")
    return render_template("forgot_password.html")
