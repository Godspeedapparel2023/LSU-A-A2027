
from datetime import datetime

from flask_login import UserMixin
from werkzeug.security import check_password_hash

from app import db, login_manager


# ==========================================
# USER ACCOUNTS
# ==========================================

class User(UserMixin, db.Model):

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(180), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(30), nullable=False, index=True)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def get_id(self):
        return str(self.id)


# ==========================================
# COMPETITION COMPONENTS
# ==========================================

class CompetitionComponent(db.Model):

    __tablename__ = "competition_component"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(180), unique=True, nullable=False)
    group_name = db.Column(db.String(30), nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    criteria = db.relationship(
        "ScoringCriterion",
        back_populates="component",
        lazy=True
    )


# ==========================================
# COMPETITION COMPONENT WEIGHTS
# ==========================================

class ComponentWeight(db.Model):

    __tablename__ = "component_weight"

    id = db.Column(db.Integer, primary_key=True)

    component_id = db.Column(
        db.Integer,
        db.ForeignKey("competition_component.id"),
        nullable=False,
        unique=True
    )

    weight_percent = db.Column(
        db.Float,
        nullable=False,
        default=0.0
    )

    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )

    component = db.relationship("CompetitionComponent")


# ==========================================
# QUALIFYING GROUP WEIGHTS
# ==========================================

class QualifyingGroupWeight(db.Model):

    __tablename__ = "qualifying_group_weight"

    id = db.Column(db.Integer, primary_key=True)

    group_name = db.Column(
        db.String(40),
        unique=True,
        nullable=False
    )

    weight_percent = db.Column(
        db.Float,
        nullable=False,
        default=0.0
    )

    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )


# ==========================================
# QUALIFYING ACTIVITIES
# ==========================================

class QualifyingActivity(db.Model):

    __tablename__ = "qualifying_activity"

    id = db.Column(db.Integer, primary_key=True)

    group_name = db.Column(
        db.String(40),
        nullable=False,
        index=True
    )

    name = db.Column(
        db.String(180),
        nullable=False
    )

    weight_percent = db.Column(
        db.Float,
        nullable=False,
        default=0.0
    )

    activity_type = db.Column(
        db.String(30),
        nullable=False,
        default="single"
    )

    sort_order = db.Column(
        db.Integer,
        default=1,
        nullable=False
    )

    is_active = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    scores = db.relationship(
        "CandidateActivityScore",
        back_populates="activity",
        lazy=True
    )

    __table_args__ = (
        db.UniqueConstraint(
            "group_name",
            "name",
            name="uq_qualifying_activity_name"
        ),
    )


# ==========================================
# CANDIDATE ACTIVITY SCORES
# ==========================================

class CandidateActivityScore(db.Model):

    __tablename__ = "candidate_activity_score"

    id = db.Column(db.Integer, primary_key=True)

    candidate_id = db.Column(
        db.Integer,
        db.ForeignKey("candidate.id"),
        nullable=False,
        index=True
    )

    activity_id = db.Column(
        db.Integer,
        db.ForeignKey("qualifying_activity.id"),
        nullable=False,
        index=True
    )

    score = db.Column(db.Float, nullable=False)

    status = db.Column(
        db.String(20),
        nullable=False,
        default="draft",
        index=True
    )

    notes = db.Column(db.Text, nullable=True)

    entered_by_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    approved_by_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=True
    )

    entered_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    submitted_at = db.Column(db.DateTime, nullable=True)
    approved_at = db.Column(db.DateTime, nullable=True)

    updated_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )

    candidate = db.relationship(
        "Candidate",
        backref=db.backref("activity_scores", lazy=True)
    )

    activity = db.relationship(
        "QualifyingActivity",
        back_populates="scores"
    )

    entered_by = db.relationship(
        "User",
        foreign_keys=[entered_by_id]
    )

    approved_by = db.relationship(
        "User",
        foreign_keys=[approved_by_id]
    )

    __table_args__ = (
        db.UniqueConstraint(
            "candidate_id",
            "activity_id",
            name="uq_candidate_activity_score"
        ),
        db.CheckConstraint(
            "score >= 0 AND score <= 100",
            name="ck_activity_score_range"
        ),
    )


# ==========================================
# SCORING CRITERIA
# ==========================================

class ScoringCriterion(db.Model):

    __tablename__ = "scoring_criterion"

    id = db.Column(db.Integer, primary_key=True)

    component_id = db.Column(
        db.Integer,
        db.ForeignKey("competition_component.id"),
        nullable=False,
        index=True
    )

    name = db.Column(db.String(180), nullable=False)
    description = db.Column(db.Text, nullable=True)

    weight_percent = db.Column(
        db.Float,
        nullable=False,
        default=100.0
    )

    max_score = db.Column(
        db.Float,
        nullable=False,
        default=100.0
    )

    sort_order = db.Column(
        db.Integer,
        default=1,
        nullable=False
    )

    is_active = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    component = db.relationship(
        "CompetitionComponent",
        back_populates="criteria"
    )

    __table_args__ = (
        db.UniqueConstraint(
            "component_id",
            "name",
            name="uq_component_criterion"
        ),
    )


# ==========================================
# JUDGE ASSIGNMENTS
# ==========================================

class JudgeAssignment(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    judge_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    component_id = db.Column(
        db.Integer,
        db.ForeignKey("competition_component.id"),
        nullable=False
    )

    # HEU or BEU scope for Workshop 1.
    # NULL for all other competition components.
    division_scope = db.Column(
        db.String(3),
        nullable=True
    )

    assigned_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    judge = db.relationship(
        "User",
        backref=db.backref(
            "assignments",
            cascade="all, delete-orphan"
        )
    )

    component = db.relationship("CompetitionComponent")

    __table_args__ = (
        # A judge may have only one shared (NULL scope) assignment
        # for a given component.
        db.Index(
            "uq_judge_assignment_shared",
            "judge_id",
            "component_id",
            unique=True,
            postgresql_where=db.text("division_scope IS NULL"),
            sqlite_where=db.text("division_scope IS NULL")
        ),

        # A judge may have one HEU and one BEU assignment
        # for the same component, but no duplicate within either scope.
        db.Index(
            "uq_judge_assignment_scoped",
            "judge_id",
            "component_id",
            "division_scope",
            unique=True,
            postgresql_where=db.text("division_scope IS NOT NULL"),
            sqlite_where=db.text("division_scope IS NOT NULL")
        ),

        db.CheckConstraint(
            "division_scope IS NULL OR division_scope IN ('HEU', 'BEU')",
            name="ck_judge_assignment_division_scope"
        ),
    )


# ==========================================
# EVENT HEAD WORKSHOP ASSIGNMENTS
# ==========================================

class EventHeadWorkshopAssignment(db.Model):

    __tablename__ = "event_head_workshop_assignment"

    id = db.Column(db.Integer, primary_key=True)

    event_head_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False,
        index=True
    )

    workshop_number = db.Column(
        db.Integer,
        nullable=False
    )

    assigned_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    assigned_by_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    is_active = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    event_head = db.relationship(
        "User",
        foreign_keys=[event_head_id],
        backref=db.backref(
            "workshop_assignments",
            lazy=True
        )
    )

    assigned_by = db.relationship(
        "User",
        foreign_keys=[assigned_by_id]
    )

    __table_args__ = (
        db.UniqueConstraint(
            "event_head_id",
            "workshop_number",
            name="uq_event_head_workshop"
        ),
        db.CheckConstraint(
            "workshop_number >= 1 AND workshop_number <= 4",
            name="ck_event_head_workshop_number"
        ),
    )


# ==========================================
# CANDIDATES
# ==========================================

class Candidate(db.Model):

    id = db.Column(db.Integer, primary_key=True)

    full_name = db.Column(db.String(160), nullable=False)
    college = db.Column(db.String(120), nullable=False)
    division = db.Column(db.String(20), nullable=False)

    candidate_number = db.Column(db.String(30), nullable=True)
    biography = db.Column(db.Text, nullable=True)
    advocacy_title = db.Column(db.String(180), nullable=True)
    photo_filename = db.Column(db.String(255), nullable=True)

    is_published = db.Column(db.Boolean, default=False, nullable=False)
    is_archived = db.Column(db.Boolean, default=False, nullable=False)

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )


# ==========================================
# JUDGE SCORE SHEETS
# ==========================================

class ScoreSubmission(db.Model):

    __tablename__ = "score_submission"

    id = db.Column(db.Integer, primary_key=True)

    judge_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False,
        index=True
    )

    candidate_id = db.Column(
        db.Integer,
        db.ForeignKey("candidate.id"),
        nullable=False,
        index=True
    )

    component_id = db.Column(
        db.Integer,
        db.ForeignKey("competition_component.id"),
        nullable=False,
        index=True
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="draft"
    )

    submitted_at = db.Column(db.DateTime, nullable=True)
    locked_at = db.Column(db.DateTime, nullable=True)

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

    judge = db.relationship("User")
    candidate = db.relationship("Candidate")
    component = db.relationship("CompetitionComponent")

    scores = db.relationship(
        "ScoreEntry",
        back_populates="submission",
        cascade="all, delete-orphan",
        lazy=True
    )

    __table_args__ = (
        db.UniqueConstraint(
            "judge_id",
            "candidate_id",
            "component_id",
            name="uq_judge_candidate_component"
        ),
    )


# ==========================================
# INDIVIDUAL CRITERION SCORES
# ==========================================

class ScoreEntry(db.Model):

    __tablename__ = "score_entry"

    id = db.Column(db.Integer, primary_key=True)

    submission_id = db.Column(
        db.Integer,
        db.ForeignKey("score_submission.id"),
        nullable=False,
        index=True
    )

    criterion_id = db.Column(
        db.Integer,
        db.ForeignKey("scoring_criterion.id"),
        nullable=False,
        index=True
    )

    score = db.Column(db.Float, nullable=False)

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

    submission = db.relationship(
        "ScoreSubmission",
        back_populates="scores"
    )

    criterion = db.relationship("ScoringCriterion")

    __table_args__ = (
        db.UniqueConstraint(
            "submission_id",
            "criterion_id",
            name="uq_submission_criterion"
        ),
    )


# ==========================================
# TOP THREE TIE-BREAKING DECISIONS
# ==========================================

class TopThreeTieDecision(db.Model):

    __tablename__ = "top_three_tie_decision"

    id = db.Column(db.Integer, primary_key=True)

    division = db.Column(
        db.String(20),
        nullable=False,
        index=True
    )

    qualifying_score = db.Column(db.Float, nullable=False)
    tied_candidate_ids = db.Column(db.Text, nullable=False)

    selected_candidate_id = db.Column(
        db.Integer,
        db.ForeignKey("candidate.id"),
        nullable=True,
        index=True
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="pending",
        index=True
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
            "status IN ('pending', 'resolved')",
            name="ck_top_three_tie_decision_status"
        ),
        db.CheckConstraint(
            "division IN ('Ambassador', 'Ambassadress')",
            name="ck_top_three_tie_decision_division"
        ),
    )


# ==========================================
# WORKSHOP ATTENDANCE
# ==========================================

class WorkshopAttendance(db.Model):

    __tablename__ = "workshop_attendance"

    id = db.Column(db.Integer, primary_key=True)

    candidate_id = db.Column(
        db.Integer,
        db.ForeignKey("candidate.id"),
        nullable=False,
        index=True
    )

    workshop_number = db.Column(db.Integer, nullable=False)

    status = db.Column(
        db.String(20),
        nullable=False,
        default="absent"
    )

    attendance_date = db.Column(db.Date, nullable=True)
    time_in = db.Column(db.Time, nullable=True)
    notes = db.Column(db.Text, nullable=True)

    recorded_by_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    is_archived = db.Column(
        db.Boolean,
        default=False,
        nullable=False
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

    candidate = db.relationship("Candidate")

    recorded_by = db.relationship(
        "User",
        foreign_keys=[recorded_by_id]
    )

    audit_logs = db.relationship(
        "WorkshopAttendanceLog",
        back_populates="attendance",
        cascade="all, delete-orphan",
        order_by="WorkshopAttendanceLog.created_at"
    )

    __table_args__ = (
        db.UniqueConstraint(
            "candidate_id",
            "workshop_number",
            name="uq_candidate_workshop_attendance"
        ),
        db.CheckConstraint(
            "workshop_number >= 1 AND workshop_number <= 4",
            name="ck_workshop_attendance_number"
        ),
        db.CheckConstraint(
            "status IN ('present', 'late', 'absent', 'excused')",
            name="ck_workshop_attendance_status"
        ),
    )


# ==========================================
# WORKSHOP ATTENDANCE AUDIT LOG
# ==========================================

class WorkshopAttendanceLog(db.Model):

    __tablename__ = "workshop_attendance_log"

    id = db.Column(db.Integer, primary_key=True)

    attendance_id = db.Column(
        db.Integer,
        db.ForeignKey("workshop_attendance.id"),
        nullable=False,
        index=True
    )

    previous_status = db.Column(db.String(20), nullable=True)
    new_status = db.Column(db.String(20), nullable=False)
    change_reason = db.Column(db.Text, nullable=True)

    changed_by_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=datetime.utcnow,
        nullable=False
    )

    attendance = db.relationship(
        "WorkshopAttendance",
        back_populates="audit_logs"
    )

    changed_by = db.relationship(
        "User",
        foreign_keys=[changed_by_id]
    )


# ==========================================
# LOGIN USER LOADER
# ==========================================

@login_manager.user_loader
def load_user(user_id):

    try:
        return db.session.get(User, int(user_id))

    except (TypeError, ValueError):
        return None
