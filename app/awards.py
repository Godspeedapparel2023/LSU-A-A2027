
import json
from datetime import datetime

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    abort
)
from flask_login import current_user

from app import db
from app.permissions import roles_required

from app.admin_models import (
    Award,
    AwardResult,
    AwardSelection,
    AwardDecision,
    AwardVote,
    SystemAuditLog
)

from app.models import (
    User,
    Candidate,
    JudgeAssignment
)


awards_bp = Blueprint("awards", __name__)


# ==========================================
# CONSTANTS
# ==========================================

VALID_DIVISIONS = [
    "Ambassador",
    "Ambassadress"
]

VALID_VOTER_ROLES = {
    "event_head",
    "judge"
}


# ==========================================
# AUDIT LOGGING
# ==========================================

def log_award_action(
    action,
    entity_type,
    entity_id,
    description,
    previous_value=None,
    new_value=None
):

    log = SystemAuditLog(
        actor_id=current_user.id,
        actor_name=current_user.name,
        actor_role=current_user.role,
        action=action,
        module="Awards Management",
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id is not None else None,
        description=description,
        previous_value=(
            json.dumps(previous_value, default=str)
            if previous_value is not None else None
        ),
        new_value=(
            json.dumps(new_value, default=str)
            if new_value is not None else None
        ),
        ip_address=request.remote_addr
    )

    db.session.add(log)


# ==========================================
# AWARD VOTER ROLE
# ==========================================

def get_required_voter_role(award):
    """
    Return the voter role configured by the
    Super Administrator.

    Voting permissions are based on the
    Eligible Voters setting, not the award name.
    """

    return award.voter_role


# ==========================================
# AWARDS DASHBOARD
# ==========================================

@awards_bp.route("/admin/awards")
@roles_required("superadmin", "master")
def management():

    awards = Award.query.order_by(
        Award.category,
        Award.name
    ).all()

    candidates = Candidate.query.filter_by(
        is_archived=False
    ).order_by(
        Candidate.division,
        Candidate.college,
        Candidate.full_name
    ).all()

    pending_selections = AwardSelection.query.filter_by(
        approval_status="pending"
    ).order_by(
        AwardSelection.selected_at.desc()
    ).all()

    return render_template(
        "awards_management.html",
        awards=awards,
        candidates=candidates,
        pending_selections=pending_selections
    )


# ==========================================
# VOTING DASHBOARD
# ==========================================

@awards_bp.route("/awards/voting")
@roles_required("event_head", "judge")
def voting_dashboard():

    required_role = current_user.role

    if required_role not in VALID_VOTER_ROLES:
        abort(403)

    awards = Award.query.filter_by(
        is_active=True,
        determination_method="voting"
    ).order_by(
        Award.name
    ).all()

    voting_awards = []

    for award in awards:

        if get_required_voter_role(award) != required_role:
            continue

        divisions = (
            VALID_DIVISIONS
            if award.division == "Both"
            else [award.division]
        )

        division_status = []

        for division in divisions:

            existing_vote = AwardVote.query.filter_by(
                award_id=award.id,
                voter_id=current_user.id,
                division=division
            ).first()

            division_status.append({
                "division": division,
                "submitted": existing_vote is not None,
                "vote": existing_vote
            })

        voting_awards.append({
            "award": award,
            "divisions": division_status
        })

    return render_template(
        "award_voting_dashboard.html",
        voting_awards=voting_awards
    )


# ==========================================
# CREATE AWARD
# ==========================================

@awards_bp.route(
    "/admin/awards/add",
    methods=["POST"]
)
@roles_required("superadmin")
def add_award():

    name = request.form.get(
        "name", ""
    ).strip()

    category = request.form.get(
        "category", ""
    ).strip().lower()

    division = request.form.get(
        "division", ""
    ).strip()

    method = request.form.get(
        "determination_method", ""
    ).strip().lower()

    description = request.form.get(
        "description", ""
    ).strip()

    valid_categories = {
        "minor",
        "major",
        "title",
        "sponsor"
    }

    valid_divisions = {
        "Ambassador",
        "Ambassadress",
        "Both"
    }

    valid_methods = {
        "manual",
        "component_score",
        "activity_score",
        "final_ranking",
        "sponsor_selection",
        "voting"
    }

    voter_role = request.form.get(
        "voter_role",
        ""
    ).strip().lower()

    if method == "voting":

        if voter_role not in VALID_VOTER_ROLES:

            flash(
                "Select the eligible voter group for this voting award.",
                "danger"
            )

            return redirect(
                url_for("awards.management")
            )

    else:
        voter_role = None

    if (
        not name
        or category not in valid_categories
        or division not in valid_divisions
        or method not in valid_methods
    ):

        flash(
            "Please provide valid award details.",
            "danger"
        )

        return redirect(
            url_for("awards.management")
        )

    award = Award(
        name=name,
        category=category,
        division=division,
        determination_method=method,
        voter_role=voter_role,
        description=description,
        is_active=True,
        created_by_id=current_user.id
    )

    db.session.add(award)

    try:

        db.session.flush()

        log_award_action(
            action="award_created",
            entity_type="Award",
            entity_id=award.id,
            description=f"Created award: {award.name}",
            new_value={
                "name": name,
                "category": category,
                "division": division,
                "determination_method": method,
                "voter_role": voter_role
            }
        )

        db.session.commit()

        flash(
            "Award created successfully.",
            "success"
        )

    except Exception:

        db.session.rollback()

        flash(
            "Unable to create award. Check whether the award already exists.",
            "danger"
        )

    return redirect(
        url_for("awards.management")
    )


# ==========================================
# ACTIVATE / DEACTIVATE AWARD
# ==========================================

@awards_bp.route(
    "/admin/awards/<int:award_id>/status",
    methods=["POST"]
)
@roles_required("superadmin")
def toggle_award_status(award_id):

    award = db.session.get(
        Award,
        award_id
    )

    if not award:
        abort(404)

    previous = award.is_active

    award.is_active = not award.is_active

    log_award_action(
        action="award_status_changed",
        entity_type="Award",
        entity_id=award.id,
        description=f"Changed status of {award.name}",
        previous_value={
            "is_active": previous
        },
        new_value={
            "is_active": award.is_active
        }
    )

    db.session.commit()

    flash(
        "Award status updated.",
        "success"
    )

    return redirect(
        url_for("awards.management")
    )


# ==========================================
# MANUAL AWARD SELECTION
# ==========================================

@awards_bp.route(
    "/admin/awards/<int:award_id>/select",
    methods=["POST"]
)
@roles_required("superadmin", "master")
def select_winner(award_id):

    award = db.session.get(
        Award,
        award_id
    )

    if not award or not award.is_active:
        abort(404)

    if award.determination_method not in {
        "manual",
        "sponsor_selection"
    }:

        flash(
            "This award is not configured for manual selection.",
            "danger"
        )

        return redirect(
            url_for("awards.management")
        )

    candidate_id = request.form.get(
        "candidate_id",
        type=int
    )

    reason = request.form.get(
        "selection_reason",
        ""
    ).strip()

    candidate = db.session.get(
        Candidate,
        candidate_id
    )

    if not candidate or candidate.is_archived:

        flash(
            "Select a valid active candidate.",
            "danger"
        )

        return redirect(
            url_for("awards.management")
        )

    if (
        award.division != "Both"
        and candidate.division != award.division
    ):

        flash(
            "The selected candidate does not belong to this award division.",
            "danger"
        )

        return redirect(
            url_for("awards.management")
        )

    existing = AwardSelection.query.filter_by(
        award_id=award.id,
        approval_status="pending"
    ).first()

    if existing:

        flash(
            "A selection is already awaiting approval for this award.",
            "warning"
        )

        return redirect(
            url_for("awards.management")
        )

    selection = AwardSelection(
        award_id=award.id,
        candidate_id=candidate.id,
        selected_by_id=current_user.id,
        approval_status="pending",
        selection_reason=reason,
        selected_at=datetime.utcnow()
    )

    db.session.add(selection)

    log_award_action(
        action="manual_award_selected",
        entity_type="AwardSelection",
        entity_id=None,
        description=(
            f"{candidate.full_name} selected for {award.name}; "
            "awaiting approval."
        ),
        new_value={
            "award_id": award.id,
            "candidate_id": candidate.id,
            "reason": reason
        }
    )

    db.session.commit()

    flash(
        "Selection submitted and is awaiting approval.",
        "success"
    )

    return redirect(
        url_for("awards.management")
    )


# ==========================================
# REVIEW MANUAL SELECTION
# ==========================================

@awards_bp.route(
    "/admin/award-selections/<int:selection_id>/review",
    methods=["POST"]
)
@roles_required("superadmin")
def review_selection(selection_id):

    selection = db.session.get(
        AwardSelection,
        selection_id
    )

    if not selection:
        abort(404)

    if selection.approval_status != "pending":

        flash(
            "This selection has already been reviewed.",
            "warning"
        )

        return redirect(
            url_for("awards.management")
        )

    decision = request.form.get(
        "decision",
        ""
    ).strip().lower()

    if decision not in {"approve", "reject"}:

        flash(
            "Invalid approval decision.",
            "danger"
        )

        return redirect(
            url_for("awards.management")
        )

    selection.approval_status = (
        "approved"
        if decision == "approve"
        else "rejected"
    )

    selection.approved_by_id = current_user.id
    selection.approved_at = datetime.utcnow()

    log_award_action(
        action=f"manual_award_{decision}d",
        entity_type="AwardSelection",
        entity_id=selection.id,
        description=(
            f"{selection.award.name}: "
            f"{selection.candidate.full_name} - {decision}d."
        ),
        new_value={
            "approval_status": selection.approval_status
        }
    )

    db.session.commit()

    flash(
        f"Award selection {decision}d.",
        "success"
    )

    return redirect(
        url_for("awards.management")
    )


# ==========================================
# AWARD VOTING
# ==========================================

@awards_bp.route(
    "/awards/vote/<int:award_id>/<division>",
    methods=["GET", "POST"]
)
@roles_required("event_head", "judge")
def vote(award_id, division):

    award = db.session.get(
        Award,
        award_id
    )

    if not award or not award.is_active:
        abort(404)

    if division not in VALID_DIVISIONS:
        abort(404)

    if award.determination_method != "voting":
        abort(403)

    required_role = get_required_voter_role(award)

    if required_role not in VALID_VOTER_ROLES:
        abort(403)

    if current_user.role != required_role:
        abort(403)

    if (
        award.division != "Both"
        and award.division != division
    ):
        abort(403)

    # Check whether this voter already submitted
    # a ballot for this award and division.

    existing_vote = AwardVote.query.filter_by(
        award_id=award.id,
        voter_id=current_user.id,
        division=division
    ).first()

    if existing_vote:

        flash(
            f"You have already submitted your {division} vote for this award.",
            "warning"
        )

        return redirect(
            url_for("awards.voting_dashboard")
        )

    if request.method == "POST":

        candidate_id = request.form.get(
            "candidate_id",
            type=int
        )

        candidate = db.session.get(
            Candidate,
            candidate_id
        )

        if (
            not candidate
            or candidate.is_archived
            or not candidate.is_published
        ):

            flash(
                "Select a valid published candidate.",
                "danger"
            )

            return redirect(
                url_for(
                    "awards.vote",
                    award_id=award.id,
                    division=division
                )
            )

        if candidate.division != division:

            flash(
                "The candidate does not belong to this division.",
                "danger"
            )

            return redirect(
                url_for(
                    "awards.vote",
                    award_id=award.id,
                    division=division
                )
            )

        # Judges must have an existing judge assignment.

        if required_role == "judge":

            assigned_components = JudgeAssignment.query.filter_by(
                judge_id=current_user.id
            ).all()

            if not assigned_components:

                flash(
                    "Only assigned judges may vote for this award.",
                    "danger"
                )

                return redirect(
                    url_for("awards.voting_dashboard")
                )

        vote_record = AwardVote(
            award_id=award.id,
            voter_id=current_user.id,
            voter_role=current_user.role,
            division=division,
            candidate_id=candidate.id,
            submitted_at=datetime.utcnow()
        )

        db.session.add(vote_record)

        log_award_action(
            action="award_vote_submitted",
            entity_type="AwardVote",
            entity_id=None,
            description=(
                f"{current_user.name} submitted a {division} vote "
                f"for {award.name}."
            ),
            new_value={
                "award_id": award.id,
                "candidate_id": candidate.id,
                "division": division,
                "voter_role": current_user.role
            }
        )

        try:

            db.session.commit()

            flash(
                "Your vote has been recorded. You cannot change or resubmit it.",
                "success"
            )

        except Exception:

            db.session.rollback()

            flash(
                "Your vote could not be recorded. "
                "A ballot may already have been submitted.",
                "danger"
            )

        return redirect(
            url_for("awards.voting_dashboard")
        )

    # Only published, active candidates from the
    # selected division are displayed.

    candidates = Candidate.query.filter_by(
        division=division,
        is_archived=False,
        is_published=True
    ).order_by(
        Candidate.college,
        Candidate.full_name
    ).all()

    return render_template(
        "award_voting.html",
        award=award,
        candidates=candidates,
        division=division
    )
