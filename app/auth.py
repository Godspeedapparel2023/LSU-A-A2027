
from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash
)

from flask_login import (
    login_user,
    logout_user,
    current_user
)

from app.models import User

auth_bp = Blueprint("auth", __name__)


# ==========================================
# STAFF LOGIN
# ==========================================

@auth_bp.route("/login", methods=["GET", "POST"])
@auth_bp.route("/staff/login", methods=["GET", "POST"])
def login():

    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))

    if request.method == "POST":

        email = request.form.get(
            "email", ""
        ).strip().lower()

        password = request.form.get(
            "password", ""
        )

        user = User.query.filter_by(
            email=email
        ).first()

        if (
            user
            and user.is_active
            and user.check_password(password)
        ):

            login_user(user)

            flash(
                f"Welcome, {user.name}.",
                "success"
            )

            return redirect(
                url_for("main.dashboard")
            )

        flash(
            "Invalid credentials or inactive account.",
            "danger"
        )

    return render_template("login.html")


# ==========================================
# STAFF LOGOUT
# ==========================================

@auth_bp.route("/logout", methods=["GET", "POST"])
def logout():

    if current_user.is_authenticated:
        logout_user()

    flash(
        "You have been logged out.",
        "success"
    )

    return redirect(
        url_for("auth.login")
    )
