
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

    setting_value = db.Column(db.Text, nullable=True)
    description = db.Column(db.String(255), nullable=True)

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

    approved_at = db.Column(db.DateTime, nullable=True)

    published_by_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=True
    )

    published_at = db.Column(db.DateTime, nullable=True)

    unpublished_by_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=True
    )

    unpublished_at = db.Column(db.DateTime, nullable=True)

    notes = db.Column(db.Text, nullable=True)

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

    actor_name = db.Column(db.String(120), nullable=True)
    actor_role = db.Column(db.String(30), nullable=True)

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

    entity_type = db.Column(db.String(100), nullable=True)
    entity_id = db.Column(db.String(100), nullable=True)

    description = db.Column(db.Text, nullable=False)
    previous_value = db.Column(db.Text, nullable=True)
    new_value = db.Column(db.Text, nullable=True)
    ip_address = db.Column(db.String(64), nullable=True)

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


# ==========================================
# AWARDS MANAGEMENT
# ==========================================

class Award(db.Model):
    __tablename__ = "award"

    id = db.Column(db.Integer, primary_key=True)

    name = db.Column(
        db.String(150),
        nullable=False,
        unique=True
    )

    category = db.Column(
        db.String(30),
        nullable=False
    )

    division = db.Column(
        db.String(20),
        nullable=False
    )

    determination_method = db.Column(
        db.String(30),
        nullable=False
    )

    # Required voter role for voting-based awards.
    # Supported values: event_head, judge, or NULL.
    voter_role = db.Column(
        db.String(20),
        nullable=True
    )

    source_component_id = db.Column(
        db.Integer,
        db.ForeignKey("competition_component.id"),
        nullable=True
    )

    source_activity_id = db.Column(
        db.Integer,
        db.ForeignKey("qualifying_activity.id"),
        nullable=True
    )

    description = db.Column(db.Text, nullable=True)

    is_active = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    created_by_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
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

    source_component = db.relationship(
        "CompetitionComponent",
        foreign_keys=[source_component_id]
    )

    source_activity = db.relationship(
        "QualifyingActivity",
        foreign_keys=[source_activity_id]
    )

    created_by = db.relationship(
        "User",
        foreign_keys=[created_by_id]
    )

    __table_args__ = (
        db.CheckConstraint(
            "category IN ('minor', 'major', 'title', 'sponsor')",
            name="ck_award_category"
        ),
        db.CheckConstraint(
            "division IN ('Ambassador', 'Ambassadress', 'Both')",
            name="ck_award_division"
        ),
        db.CheckConstraint(
            "determination_method IN "
            "('manual', 'component_score', 'activity_score', "
            "'final_ranking', 'sponsor_selection', 'voting')",
            name="ck_award_determination_method"
        ),
        db.CheckConstraint(
            "voter_role IS NULL OR voter_role IN ('event_head', 'judge')",
            name="ck_award_voter_role"
        ),
        db.CheckConstraint(
            "(determination_method = 'voting' AND voter_role IS NOT NULL) "
            "OR (determination_method != 'voting' AND voter_role IS NULL)",
            name="ck_award_voting_role_required"
        ),
    )

    
# ==========================================
# AWARD RESULTS
# ==========================================

class AwardResult(db.Model):
    __tablename__ = "award_result"

    id = db.Column(db.Integer, primary_key=True)

    award_id = db.Column(
        db.Integer,
        db.ForeignKey("award.id"),
        nullable=False,
        index=True
    )

    candidate_id = db.Column(
        db.Integer,
        db.ForeignKey("candidate.id"),
        nullable=False,
        index=True
    )

    score = db.Column(db.Numeric(10, 4), nullable=True)
    rank = db.Column(db.Integer, nullable=True)

    status = db.Column(
        db.String(20),
        default="provisional",
        nullable=False
    )

    calculation_details = db.Column(db.Text, nullable=True)

    calculated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    award = db.relationship("Award")
    candidate = db.relationship("Candidate")

    __table_args__ = (
        db.UniqueConstraint(
            "award_id",
            "candidate_id",
            name="uq_award_result_candidate"
        ),
        db.CheckConstraint(
            "status IN "
            "('provisional', 'tied', 'confirmed', 'rejected')",
            name="ck_award_result_status"
        ),
        db.CheckConstraint(
            "score IS NULL OR score >= 0",
            name="ck_award_result_score"
        ),
        db.CheckConstraint(
            "rank IS NULL OR rank > 0",
            name="ck_award_result_rank"
        ),
    )


# ==========================================
# MANUAL AWARD SELECTIONS
# ==========================================

class AwardSelection(db.Model):
    __tablename__ = "award_selection"

    id = db.Column(db.Integer, primary_key=True)

    award_id = db.Column(
        db.Integer,
        db.ForeignKey("award.id"),
        nullable=False,
        index=True
    )

    candidate_id = db.Column(
        db.Integer,
        db.ForeignKey("candidate.id"),
        nullable=False,
        index=True
    )

    selected_by_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    approval_status = db.Column(
        db.String(20),
        default="pending",
        nullable=False
    )

    selection_reason = db.Column(db.Text, nullable=True)

    selected_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    approved_by_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=True
    )

    approved_at = db.Column(db.DateTime, nullable=True)

    award = db.relationship("Award")
    candidate = db.relationship("Candidate")

    selected_by = db.relationship(
        "User",
        foreign_keys=[selected_by_id]
    )

    approved_by = db.relationship(
        "User",
        foreign_keys=[approved_by_id]
    )

    __table_args__ = (
        db.CheckConstraint(
            "approval_status IN "
            "('pending', 'approved', 'rejected')",
            name="ck_award_selection_approval_status"
        ),
    )


# ==========================================
# AWARD COMMITTEE DECISIONS
# ==========================================

class AwardDecision(db.Model):
    __tablename__ = "award_decision"

    id = db.Column(db.Integer, primary_key=True)

    award_id = db.Column(
        db.Integer,
        db.ForeignKey("award.id"),
        nullable=False,
        index=True
    )

    decision_type = db.Column(
        db.String(30),
        nullable=False
    )

    decision_status = db.Column(
        db.String(20),
        nullable=False,
        default="pending"
    )

    affected_candidate_ids = db.Column(
        db.Text,
        nullable=True
    )

    selected_candidate_id = db.Column(
        db.Integer,
        db.ForeignKey("candidate.id"),
        nullable=True
    )

    decision_reason = db.Column(db.Text, nullable=True)

    decided_by_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=True
    )

    decided_at = db.Column(db.DateTime, nullable=True)

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    award = db.relationship("Award")

    selected_candidate = db.relationship(
        "Candidate",
        foreign_keys=[selected_candidate_id]
    )

    decided_by = db.relationship(
        "User",
        foreign_keys=[decided_by_id]
    )

    __table_args__ = (
        db.CheckConstraint(
            "decision_type IN "
            "('tie_resolution', 'manual_review', 'correction')",
            name="ck_award_decision_type"
        ),
        db.CheckConstraint(
            "decision_status IN ('pending', 'approved', 'rejected')",
            name="ck_award_decision_status"
        ),
    )


# ==========================================
# AWARD VOTING
# ==========================================

class AwardVote(db.Model):
    __tablename__ = "award_vote"

    id = db.Column(db.Integer, primary_key=True)

    award_id = db.Column(
        db.Integer,
        db.ForeignKey("award.id"),
        nullable=False,
        index=True
    )

    voter_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False,
        index=True
    )

    voter_role = db.Column(
        db.String(20),
        nullable=False
    )

    division = db.Column(
        db.String(20),
        nullable=False
    )

    candidate_id = db.Column(
        db.Integer,
        db.ForeignKey("candidate.id"),
        nullable=False,
        index=True
    )

    submitted_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    award = db.relationship("Award")
    voter = db.relationship("User")
    candidate = db.relationship("Candidate")

    __table_args__ = (
        db.UniqueConstraint(
            "award_id",
            "voter_id",
            "division",
            name="uq_award_vote_voter_division"
        ),
        db.CheckConstraint(
            "voter_role IN ('event_head', 'judge')",
            name="ck_award_vote_voter_role"
        ),
        db.CheckConstraint(
            "division IN ('Ambassador', 'Ambassadress')",
            name="ck_award_vote_division"
        ),
    )
