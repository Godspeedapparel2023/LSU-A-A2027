
from datetime import datetime

from app import db


# ==========================================
# PAGEANT CONFIGURATION
# ==========================================

class PageantSetting(db.Model):

    __tablename__ = "pageant_setting"

    id = db.Column(db.Integer, primary_key=True)

    setting_key = db.Column(
        db.String(100),
        unique=True,
        nullable=False,
        index=True
    )

    setting_value = db.Column(
        db.Text,
        nullable=True
    )

    description = db.Column(
        db.String(255),
        nullable=True
    )

    updated_by_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=True
    )

    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )

    updated_by = db.relationship(
        "User",
        foreign_keys=[updated_by_id]
    )


# ==========================================
# RESULTS APPROVAL AND PUBLICATION
# ==========================================

class ResultsPublication(db.Model):

    __tablename__ = "results_publication"

    id = db.Column(db.Integer, primary_key=True)

    division = db.Column(
        db.String(20),
        nullable=False,
        index=True
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="unpublished",
        index=True
    )

    approved_by_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=True
    )

    approved_at = db.Column(
        db.DateTime,
        nullable=True
    )

    published_by_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=True
    )

    published_at = db.Column(
        db.DateTime,
        nullable=True
    )

    unpublished_by_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=True
    )

    unpublished_at = db.Column(
        db.DateTime,
        nullable=True
    )

    notes = db.Column(
        db.Text,
        nullable=True
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )

    approved_by = db.relationship(
        "User",
        foreign_keys=[approved_by_id]
    )

    published_by = db.relationship(
        "User",
        foreign_keys=[published_by_id]
    )

    unpublished_by = db.relationship(
        "User",
        foreign_keys=[unpublished_by_id]
    )

    __table_args__ = (
        db.UniqueConstraint(
            "division",
            name="uq_results_publication_division"
        ),
        db.CheckConstraint(
            "division IN ('Ambassador', 'Ambassadress')",
            name="ck_results_publication_division"
        ),
        db.CheckConstraint(
            "status IN ('unpublished', 'approved', 'published')",
            name="ck_results_publication_status"
        ),
    )


# ==========================================
# SYSTEM AUDIT LOGS
# ==========================================

class SystemAuditLog(db.Model):

    __tablename__ = "system_audit_log"

    id = db.Column(db.Integer, primary_key=True)

    actor_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=True,
        index=True
    )

    actor_name = db.Column(
        db.String(120),
        nullable=True
    )

    actor_role = db.Column(
        db.String(30),
        nullable=True
    )

    action = db.Column(
        db.String(100),
        nullable=False,
        index=True
    )

    module = db.Column(
        db.String(100),
        nullable=False,
        index=True
    )

    entity_type = db.Column(
        db.String(100),
        nullable=True
    )

    entity_id = db.Column(
        db.String(100),
        nullable=True
    )

    description = db.Column(
        db.Text,
        nullable=False
    )

    previous_value = db.Column(
        db.Text,
        nullable=True
    )

    new_value = db.Column(
        db.Text,
        nullable=True
    )

    ip_address = db.Column(
        db.String(64),
        nullable=True
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False,
        index=True
    )

    actor = db.relationship(
        "User",
        foreign_keys=[actor_id]
    )
