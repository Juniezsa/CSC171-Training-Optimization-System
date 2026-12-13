import functools

from flask import Blueprint, abort, flash, g, redirect, render_template, request, session, url_for

from database import SavedPlan, User, db

auth_bp = Blueprint("auth", __name__)


@auth_bp.before_app_request
def load_user():
    user_id = session.get("user_id")
    g.user = db.session.get(User, user_id) if user_id else None


def login_required(view):
    @functools.wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            flash("Please log in first.", "warning")
            return redirect(url_for("auth.login", next=request.path))
        return view(*args, **kwargs)

    return wrapped


def admin_required(view):
    @functools.wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not g.user.is_admin:
            abort(403)
        return view(*args, **kwargs)

    return wrapped


def _safe_next(target: str) -> str:
    return target if target and target.startswith("/") and not target.startswith("//") else url_for("index")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        confirm = request.form.get("confirm") or ""

        error = None
        if not (3 <= len(username) <= 50):
            error = "Username must be 3-50 characters."
        elif len(password) < 6:
            error = "Password must be at least 6 characters."
        elif password != confirm:
            error = "Passwords do not match."
        elif User.query.filter(db.func.lower(User.username) == username.lower()).first():
            error = "That username is already taken."

        if error:
            flash(error, "error")
        else:
            user = User(username=username, is_admin=(User.query.count() == 0))  # first user = admin
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            session.clear()
            session["user_id"] = user.id
            flash("Account created. Welcome!", "success")
            return redirect(url_for("index"))
    return render_template("register.html")


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        user = User.query.filter(db.func.lower(User.username) == username.lower()).first()
        if user and user.check_password(password):
            session.clear()
            session["user_id"] = user.id
            return redirect(_safe_next(request.args.get("next", "")))
        flash("Invalid username or password.", "error")
    return render_template("login.html")


@auth_bp.route("/profile")
@login_required
def profile():
    plan_count = SavedPlan.query.filter_by(user_id=g.user.id).count()
    return render_template("profile.html", plan_count=plan_count)


@auth_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("Logged out.", "success")
    return redirect(url_for("index"))