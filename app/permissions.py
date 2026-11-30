
from functools import wraps

from flask import abort
from flask_login import current_user, login_required


# =========================================================
# CANONICAL ROLE NAMES AND ALIASES
# =========================================================

ROLE_ALIASES = {
    "superadmin": {
        "superadmin",
        "super_admin",
        "super_administrator",
        "super administrator",
    },

    "master": {
        "master",
        "master_tabulator",
        "master tabulator",
        "tabulator",
    },

    "content_manager": {
        "content_manager",
        "content manager",
        "contentmanager",
    },

    "judge": {
        "judge",
        "judges",
    },

    "event_head": {
        "event_head",
        "event head",
        "eventhead",
    },
}


def normalize_role(role):
    """
    Converts role labels into a consistent format.
    """

    if not role:
        return ""

    normalized = str(role).strip().lower()
    normalized = normalized.replace("-", "_")
    normalized = " ".join(normalized.split())

    for canonical_role, aliases in ROLE_ALIASES.items():

        normalized_aliases = {
            alias.replace("-", "_").strip().lower()
            for alias in aliases
        }

        if normalized in normalized_aliases:
            return canonical_role

    return normalized.replace(" ", "_")


def roles_required(*roles):
    """
    Restricts access to users with the specified roles.

    Example:
        @roles_required("superadmin", "master")
    """

    allowed_roles = {
        normalize_role(role)
        for role in roles
    }

    def decorator(view):

        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):

            user_role = normalize_role(
                current_user.role
            )

            if user_role not in allowed_roles:
                abort(403)

            return view(*args, **kwargs)

        return wrapped

    return decorator


def role_required(role):
    """
    Convenience decorator for one authorized role.
    """

    return roles_required(role)


def has_role(*roles):
    """
    Checks whether the currently logged-in user
    has one of the specified roles.
    """

    if not current_user.is_authenticated:
        return False

    user_role = normalize_role(current_user.role)

    allowed_roles = {
        normalize_role(role)
        for role in roles
    }

    return user_role in allowed_roles
