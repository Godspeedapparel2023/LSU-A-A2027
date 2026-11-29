
import json

from flask import request, has_request_context
from flask_login import current_user

from app import db
from app.admin_models import SystemAuditLog


def record_audit(
    action,
    module,
    description,
    entity_type=None,
    entity_id=None,
    previous_value=None,
    new_value=None
):
    """
    Record an administrative or system action.

    This function adds an audit entry to the current
    database transaction. The calling route should
    commit the transaction after its own changes.
    """

    actor_id = None
    actor_name = "System"
    actor_role = "system"
    ip_address = None

    if has_request_context():

        if current_user.is_authenticated:
            actor_id = current_user.id
            actor_name = current_user.name
            actor_role = current_user.role

        ip_address = request.remote_addr

    log_entry = SystemAuditLog(
        actor_id=actor_id,
        actor_name=actor_name,
        actor_role=actor_role,
        action=str(action)[:100],
        module=str(module)[:100],
        entity_type=str(entity_type)[:100] if entity_type else None,
        entity_id=str(entity_id)[:100] if entity_id is not None else None,
        description=str(description),
        previous_value=_serialize_value(previous_value),
        new_value=_serialize_value(new_value),
        ip_address=ip_address
    )

    db.session.add(log_entry)

    return log_entry


def _serialize_value(value):
    """
    Convert values into safe, readable audit text.
    """

    if value is None:
        return None

    if isinstance(value, str):
        return value

    try:
        return json.dumps(
            value,
            ensure_ascii=False,
            default=str
        )

    except (TypeError, ValueError):
        return str(value)
