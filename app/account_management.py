from datetime import datetime

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash
)
from flask_login import current_user
from sqlalchemy.exc import IntegrityError
from werkzeug.security import generate_password_hash

from app import db
from app.models import User
from app.permissions import roles_required
from app.audit import record_audit


account_management_bp = Blueprint("account_management", __name__)


MANAGEABLE_ROLES = {
    "master": "Master Tabulator",
    "content_manager": "Candidate Content Manager",
    "judge": "Judge",
    "event_head": "Event Head",
}


def account_page():
    return redirect(url_for("account_management.accounts"))


@account_management_bp.route("/admin/accounts")
@roles_required("superadmin")
def accounts():

    selected_role = request.args.get("role", "").strip()

    query = User.query.filter(
        User.role.in_(MANAGEABLE_ROLES.keys())
    )

    if selected_role in MANAGEABLE_ROLES:
        query = query.filter_by(role=selected_role)

    users = query.order_by(
        User.role,
        User.name
    ).all()

    counts = {
        role: User.query.filter_by(role=role).count()
        for role in MANAGEABLE_ROLES
    }

    return render_template(
        "account_management.html",
        users=users,
        counts=counts,
        roles=MANAGEABLE_ROLES,
        selected_role=selected_role
    )


@account_management_bp.route(
    "/admin/accounts/add",
    methods=["POST"]
)
@roles_required("superadmin")
def add_account():

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")
    role = request.form.get("role", "").strip()

    if not name or not email or not password:
        flash("Complete all required account fields.", "danger")
        return account_page()

    if role not in MANAGEABLE_ROLES:
        flash("Select a valid account role.", "danger")
        return account_page()

    if len(password) < 12:
        flash(
            "Password must contain at least 12 characters.",
            "danger"
        )
        return account_page()

    account = User(
        name=name,
        email=email,
        password_hash=generate_password_hash(password),
        role=role,
        is_active=True
    )

    db.session.add(account)

    try:
        db.session.flush()

        record_audit(
            action="CREATE",
            module="Account Management",
            entity_type="User",
            entity_id=account.id,
            description=(
                f"Created {MANAGEABLE_ROLES[role]} account "
                f"for {name}."
            ),
            new_value={
                "name": name,
                "email": email,
                "role": role,
                "is_active": True
            }
        )

        db.session.commit()

        flash("Account created successfully.", "success")

    except IntegrityError:
        db.session.rollback()
        flash(
            "That email address is already registered.",
            "danger"
        )

    except Exception:
        db.session.rollback()
        raise

    return account_page()


@account_management_bp.route(
    "/admin/accounts/<int:user_id>/edit",
    methods=["POST"]
)
@roles_required("superadmin")
def edit_account(user_id):

    account = User.query.filter(
        User.id == user_id,
        User.role.in_(MANAGEABLE_ROLES.keys())
    ).first_or_404()

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    new_password = request.form.get("password", "")

    if not name or not email:
        flash("Name and email are required.", "danger")
        return account_page()

    if new_password and len(new_password) < 12:
        flash(
            "New password must contain at least 12 characters.",
            "danger"
        )
        return account_page()

    previous_value = {
        "name": account.name,
        "email": account.email,
        "role": account.role,
        "is_active": account.is_active
    }

    account.name = name
    account.email = email

    if new_password:
        account.password_hash = generate_password_hash(
            new_password
        )

    try:
        record_audit(
            action="UPDATE",
            module="Account Management",
            entity_type="User",
            entity_id=account.id,
            description=f"Updated account details for {name}.",
            previous_value=previous_value,
            new_value={
                "name": name,
                "email": email,
                "role": account.role,
                "is_active": account.is_active,
                "password_changed": bool(new_password)
            }
        )

        db.session.commit()

        flash("Account updated successfully.", "success")

    except IntegrityError:
        db.session.rollback()
        flash(
            "That email address is already assigned to another account.",
            "danger"
        )

    except Exception:
        db.session.rollback()
        raise

    return account_page()


@account_management_bp.route(
    "/admin/accounts/<int:user_id>/status",
    methods=["POST"]
)
@roles_required("superadmin")
def toggle_account_status(user_id):

    account = User.query.filter(
        User.id == user_id,
        User.role.in_(MANAGEABLE_ROLES.keys())
    ).first_or_404()

    previous_status = account.is_active
    account.is_active = not account.is_active

    record_audit(
        action="ACTIVATE" if account.is_active else "DEACTIVATE",
        module="Account Management",
        entity_type="User",
        entity_id=account.id,
        description=(
            f"{'Activated' if account.is_active else 'Deactivated'} "
            f"the account of {account.name}."
        ),
        previous_value={
            "is_active": previous_status
        },
        new_value={
            "is_active": account.is_active
        }
    )

    db.session.commit()

    flash(
        f"{account.name}'s account has been "
        f"{'activated' if account.is_active else 'deactivated'}.",
        "success"
    )

    return account_page()