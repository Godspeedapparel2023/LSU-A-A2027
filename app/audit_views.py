
from flask import Blueprint, render_template, request

from app.admin_models import SystemAuditLog
from app.permissions import roles_required


audit_views_bp = Blueprint("audit_views", __name__)


@audit_views_bp.route("/admin/audit-logs")
@roles_required("superadmin", "master")
def audit_logs():

    page = request.args.get("page", 1, type=int)
    search = request.args.get("search", "").strip()
    module = request.args.get("module", "").strip()
    action = request.args.get("action", "").strip()
    role = request.args.get("role", "").strip()

    query = SystemAuditLog.query

    if search:
        query = query.filter(
            db_or_search(search)
        )

    if module:
        query = query.filter(
            SystemAuditLog.module == module
        )

    if action:
        query = query.filter(
            SystemAuditLog.action == action
        )

    if role:
        query = query.filter(
            SystemAuditLog.actor_role == role
        )

    pagination = (
        query
        .order_by(SystemAuditLog.created_at.desc())
        .paginate(page=page, per_page=25, error_out=False)
    )

    modules = [
        value[0]
        for value in (
            SystemAuditLog.query
            .with_entities(SystemAuditLog.module)
            .distinct()
            .order_by(SystemAuditLog.module)
            .all()
        )
        if value[0]
    ]

    actions = [
        value[0]
        for value in (
            SystemAuditLog.query
            .with_entities(SystemAuditLog.action)
            .distinct()
            .order_by(SystemAuditLog.action)
            .all()
        )
        if value[0]
    ]

    roles = [
        value[0]
        for value in (
            SystemAuditLog.query
            .with_entities(SystemAuditLog.actor_role)
            .distinct()
            .order_by(SystemAuditLog.actor_role)
            .all()
        )
        if value[0]
    ]

    return render_template(
        "audit_logs.html",
        logs=pagination.items,
        pagination=pagination,
        search=search,
        selected_module=module,
        selected_action=action,
        selected_role=role,
        modules=modules,
        actions=actions,
        roles=roles
    )


def db_or_search(search):
    from sqlalchemy import or_

    pattern = f"%{search}%"

    return or_(
        SystemAuditLog.actor_name.ilike(pattern),
        SystemAuditLog.description.ilike(pattern),
        SystemAuditLog.entity_type.ilike(pattern),
        SystemAuditLog.entity_id.ilike(pattern),
        SystemAuditLog.module.ilike(pattern),
        SystemAuditLog.action.ilike(pattern)
    )
