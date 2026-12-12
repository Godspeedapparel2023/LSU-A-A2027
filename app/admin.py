
import json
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
from werkzeug.security import generate_password_hash
from sqlalchemy.exc import IntegrityError

from app import db
from app.models import (
    User,
    JudgeAssignment,
    EventHeadWorkshopAssignment,
    CompetitionComponent,
    ScoringCriterion,
    Candidate,
    ScoreSubmission,
    QualifyingActivity,
    CandidateActivityScore,
    TopThreeTieDecision
)
from app.permissions import roles_required
from app.scoring import (
    calculate_all_results,
    calculate_one_judge_component_score,
    get_candidate_educational_unit,
    round_score
)

from app.admin_models import (
    Award,
    AwardResult,
    AwardSelection,
    AwardDecision,
    SystemAuditLog
)

admin_bp = Blueprint("admin", __name__)


# ==========================================
# SUPER ADMINISTRATOR DASHBOARD
# ==========================================

@admin_bp.route("/admin/dashboard")
@roles_required("superadmin")
def dashboard():

    stats = {
        "candidates": Candidate.query.filter_by(
            is_archived=False
        ).count(),

        "published_candidates": Candidate.query.filter_by(
            is_archived=False,
            is_published=True
        ).count(),

        "ambassadors": Candidate.query.filter_by(
            division="Ambassador",
            is_archived=False
        ).count(),

        "ambassadresses": Candidate.query.filter_by(
            division="Ambassadress",
            is_archived=False
        ).count(),

        "judges": User.query.filter_by(role="judge").count(),

        "active_judges": User.query.filter_by(
            role="judge",
            is_active=True
        ).count(),

        "event_heads": User.query.filter_by(
            role="event_head"
        ).count(),

        "active_event_heads": User.query.filter_by(
            role="event_head",
            is_active=True
        ).count(),

        "components": CompetitionComponent.query.filter_by(
            is_active=True
        ).count(),

        "assignments": JudgeAssignment.query.count(),

        "submissions": ScoreSubmission.query.filter_by(
            status="submitted"
        ).count()
    }

    return render_template(
        "admin_dashboard.html",
        stats=stats
    )


# ==========================================
# COMPETITION MANAGEMENT
# ==========================================

# Super Admin and Master Tabulator can VIEW components.
@admin_bp.route("/admin/competitions")
@roles_required("superadmin", "master")
def competitions():

    components = CompetitionComponent.query.order_by(
        CompetitionComponent.group_name,
        CompetitionComponent.name
    ).all()

    return render_template(
        "competition_management.html",
        components=components
    )


# Only Super Admin can modify components.
@admin_bp.route("/admin/competitions/add", methods=["POST"])
@roles_required("superadmin")
def add_competition():

    name = request.form.get("name", "").strip()
    group_name = request.form.get(
        "group_name", ""
    ).strip().lower()

    if not name:
        flash("Competition component name is required.", "danger")
        return redirect(url_for("admin.competitions"))

    if group_name not in {"mcc", "workshop", "final_night"}:
        flash("Select a valid competition category.", "danger")
        return redirect(url_for("admin.competitions"))

    db.session.add(
        CompetitionComponent(
            name=name,
            group_name=group_name,
            is_active=True
        )
    )

    try:
        db.session.commit()
        flash("Competition component added successfully.", "success")

    except IntegrityError:
        db.session.rollback()
        flash("A component with that name already exists.", "danger")

    return redirect(url_for("admin.competitions"))


@admin_bp.route(
    "/admin/competitions/<int:component_id>/edit",
    methods=["POST"]
)
@roles_required("superadmin")
def edit_competition(component_id):

    component = db.session.get(
        CompetitionComponent,
        component_id
    )

    if not component:
        flash("Competition component not found.", "danger")
        return redirect(url_for("admin.competitions"))

    name = request.form.get("name", component.name).strip()
    group_name = request.form.get(
        "group_name",
        component.group_name
    ).strip().lower()

    if not name or group_name not in {"mcc", "workshop", "final_night"}:
        flash("Enter a valid name and competition category.", "danger")
        return redirect(url_for("admin.competitions"))

    component.name = name
    component.group_name = group_name

    try:
        db.session.commit()
        flash("Competition component updated.", "success")

    except IntegrityError:
        db.session.rollback()
        flash("A component with that name already exists.", "danger")

    return redirect(url_for("admin.competitions"))


@admin_bp.route(
    "/admin/competitions/<int:component_id>/status",
    methods=["POST"]
)
@roles_required("superadmin")
def competition_status(component_id):

    component = db.session.get(
        CompetitionComponent,
        component_id
    )

    if not component:
        flash("Competition component not found.", "danger")
        return redirect(url_for("admin.competitions"))

    component.is_active = not component.is_active
    db.session.commit()

    flash("Competition component status updated.", "success")

    return redirect(url_for("admin.competitions"))


# ==========================================
# SCORING CRITERIA MANAGEMENT
# ==========================================

@admin_bp.route(
    "/admin/competitions/<int:component_id>/criteria/add",
    methods=["POST"]
)
@roles_required("superadmin")
def add_criterion(component_id):

    component = db.session.get(
        CompetitionComponent,
        component_id
    )

    if not component:
        flash("Competition component not found.", "danger")
        return redirect(url_for("admin.competitions"))

    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()

    try:
        weight = float(request.form.get("weight_percent", 0))
        max_score = float(request.form.get("max_score", 100))
        sort_order = int(request.form.get("sort_order", 1))

    except (ValueError, TypeError):
        flash("Enter valid numeric scoring values.", "danger")
        return redirect(url_for("admin.competitions"))

    if not name or weight <= 0 or weight > 100:
        flash("Enter a valid criterion name and weight.", "danger")
        return redirect(url_for("admin.competitions"))

    if max_score <= 0 or sort_order < 1:
        flash("Maximum score and display order must be positive.", "danger")
        return redirect(url_for("admin.competitions"))

    current_weight = sum(
        item.weight_percent
        for item in component.criteria
        if item.is_active
    )

    if current_weight + weight > 100.0001:
        flash("Active criterion weights cannot exceed 100%.", "danger")
        return redirect(url_for("admin.competitions"))

    db.session.add(
        ScoringCriterion(
            component_id=component.id,
            name=name,
            description=description,
            weight_percent=weight,
            max_score=max_score,
            sort_order=sort_order,
            is_active=True
        )
    )

    try:
        db.session.commit()
        flash("Scoring criterion added.", "success")

    except IntegrityError:
        db.session.rollback()
        flash("That criterion already exists in this component.", "danger")

    return redirect(url_for("admin.competitions"))


@admin_bp.route(
    "/admin/criteria/<int:criterion_id>/edit",
    methods=["POST"]
)
@roles_required("superadmin")
def edit_criterion(criterion_id):

    criterion = db.session.get(
        ScoringCriterion,
        criterion_id
    )

    if not criterion:
        flash("Scoring criterion not found.", "danger")
        return redirect(url_for("admin.competitions"))

    name = request.form.get("name", criterion.name).strip()
    description = request.form.get(
        "description",
        criterion.description or ""
    ).strip()

    try:
        weight = float(request.form.get(
            "weight_percent",
            criterion.weight_percent
        ))

        max_score = float(request.form.get(
            "max_score",
            criterion.max_score
        ))

        sort_order = int(request.form.get(
            "sort_order",
            criterion.sort_order
        ))

    except (ValueError, TypeError):
        flash("Enter valid numeric values.", "danger")
        return redirect(url_for("admin.competitions"))

    if not name or weight <= 0 or weight > 100:
        flash("Enter a valid criterion name and weight.", "danger")
        return redirect(url_for("admin.competitions"))

    if max_score <= 0 or sort_order < 1:
        flash("Maximum score and display order must be positive.", "danger")
        return redirect(url_for("admin.competitions"))

    other_weight = sum(
        item.weight_percent
        for item in criterion.component.criteria
        if item.id != criterion.id and item.is_active
    )

    if criterion.is_active and other_weight + weight > 100.0001:
        flash("Active criterion weights cannot exceed 100%.", "danger")
        return redirect(url_for("admin.competitions"))

    criterion.name = name
    criterion.description = description
    criterion.weight_percent = weight
    criterion.max_score = max_score
    criterion.sort_order = sort_order

    try:
        db.session.commit()
        flash("Scoring criterion updated.", "success")

    except IntegrityError:
        db.session.rollback()
        flash("That criterion already exists.", "danger")

    return redirect(url_for("admin.competitions"))


@admin_bp.route(
    "/admin/criteria/<int:criterion_id>/status",
    methods=["POST"]
)
@roles_required("superadmin")
def criterion_status(criterion_id):

    criterion = db.session.get(
        ScoringCriterion,
        criterion_id
    )

    if not criterion:
        flash("Scoring criterion not found.", "danger")
        return redirect(url_for("admin.competitions"))

    if not criterion.is_active:

        active_weight = sum(
            item.weight_percent
            for item in criterion.component.criteria
            if item.is_active
        )

        if active_weight + criterion.weight_percent > 100.0001:
            flash(
                "Reactivating this criterion would exceed 100%.",
                "danger"
            )
            return redirect(url_for("admin.competitions"))

    criterion.is_active = not criterion.is_active
    db.session.commit()

    flash("Scoring criterion status updated.", "success")

    return redirect(url_for("admin.competitions"))




# ==========================================
# SCORE GRID — READ-ONLY TABULATION VIEW
# SUPERADMIN AND MASTER TABULATOR
# ==========================================


@admin_bp.route("/admin/score-grid")
@roles_required("superadmin", "master")
def score_grid():

    components = CompetitionComponent.query.filter_by(
        is_active=True
    ).order_by(CompetitionComponent.name).all()

    selected_component_id = request.args.get(
        "component_id", type=int
    )
    selected_unit = request.args.get("unit", "ALL").upper()
    selected_division = request.args.get("division", "ALL")
    selected_judge_id = request.args.get("judge_id", "ALL")

    if selected_unit not in ("ALL", "HEU", "BEU"):
        selected_unit = "ALL"

    if selected_division not in (
        "ALL", "Ambassador", "Ambassadress"
    ):
        selected_division = "ALL"

    component = next(
        (
            item for item in components
            if item.id == selected_component_id
        ),
        None
    )

    if component is None and components:
        component = components[0]

    criteria = []
    judge_columns = []
    grid_rows = []

    summary = {
        "candidates": 0,
        "complete": 0,
        "in_progress": 0,
        "unassigned": 0
    }

    if component:

        criteria = ScoringCriterion.query.filter_by(
            component_id=component.id,
            is_active=True
        ).order_by(
            ScoringCriterion.sort_order
        ).all()

        candidate_query = Candidate.query.filter_by(
            is_archived=False
        )

        if selected_division != "ALL":
            candidate_query = candidate_query.filter_by(
                division=selected_division
            )

        candidates = candidate_query.order_by(
            Candidate.division,
            Candidate.college,
            Candidate.full_name
        ).all()

        if component.group_name == "workshop":
            candidates = [
                c for c in candidates
                if (
                    selected_unit == "ALL"
                    or get_candidate_educational_unit(c)
                    == selected_unit
                )
            ]

        assignments = JudgeAssignment.query.filter_by(
            component_id=component.id
        ).all()

        assignments = [
            a for a in assignments
            if a.judge and a.judge.is_active
        ]

        candidate_assignments = {}

        for candidate in candidates:

            if component.group_name == "workshop":
                scope = get_candidate_educational_unit(candidate)

                applicable = [
                    a for a in assignments
                    if (
                        a.division_scope is None
                        or a.division_scope == scope
                    )
                ]
            else:
                applicable = assignments

            candidate_assignments[candidate.id] = applicable

        judge_map = {}

        for applicable in candidate_assignments.values():
            for assignment in applicable:
                judge_map[assignment.judge_id] = assignment.judge

        all_judges = sorted(
            judge_map.values(),
            key=lambda j: (j.name or "").lower()
        )

        # Filter visible judge columns without changing
        # the candidate's actual required judge count.
        if selected_judge_id != "ALL":
            try:
                selected_judge_id_int = int(selected_judge_id)
                judge_columns = [
                    j for j in all_judges
                    if j.id == selected_judge_id_int
                ]
            except (ValueError, TypeError):
                selected_judge_id = "ALL"
                judge_columns = all_judges
        else:
            judge_columns = all_judges

        submissions = ScoreSubmission.query.filter_by(
            component_id=component.id
        ).all()

        submission_map = {
            (s.candidate_id, s.judge_id): s
            for s in submissions
        }

        summary["candidates"] = len(candidates)

        for candidate in candidates:

            applicable = candidate_assignments[candidate.id]
            applicable_by_judge = {
                a.judge_id: a for a in applicable
            }

            cells = {}
            valid_scores = []
            submitted_count = 0
            invalid_count = 0
            required_count = len(applicable)

            for assignment in applicable:

                submission = submission_map.get(
                    (candidate.id, assignment.judge_id)
                )

                cell = {
                    "status": "pending",
                    "criterion_scores": {},
                    "total": None,
                    "label": "Pending"
                }

                if submission:

                    if submission.status != "submitted":
                        cell["status"] = "draft"
                        cell["label"] = "Draft"

                    else:
                        entries = {
                            entry.criterion_id: entry.score
                            for entry in submission.scores
                        }

                        for criterion in criteria:
                            value = entries.get(criterion.id)

                            cell["criterion_scores"][criterion.id] = (
                                value
                            )

                        total = calculate_one_judge_component_score(
                            submission
                        )

                        if total is None:
                            cell["status"] = "invalid"
                            cell["label"] = "Invalid"
                            invalid_count += 1

                        else:
                            cell["status"] = "submitted"
                            cell["total"] = total
                            cell["label"] = f"{total:.4f}"

                            valid_scores.append(total)
                            submitted_count += 1

                cells[assignment.judge_id] = cell

            # Add N/A cells for judges not assigned to this candidate.
            for judge in judge_columns:
                if judge.id not in cells:
                    cells[judge.id] = {
                        "status": "not_assigned",
                        "criterion_scores": {},
                        "total": None,
                        "label": "N/A"
                    }

            if required_count == 0:
                status = "unassigned"
                summary["unassigned"] += 1

            elif (
                submitted_count == required_count
                and invalid_count == 0
            ):
                status = "complete"
                summary["complete"] += 1

            else:
                status = "in_progress"
                summary["in_progress"] += 1

            average = (
                sum(valid_scores) / len(valid_scores)
                if valid_scores else None
            )

            grid_rows.append({
                "candidate": candidate,
                "cells": cells,
                "average": round_score(average)
                    if average is not None else None,
                "submitted": submitted_count,
                "required": required_count,
                "status": status
            })

    return render_template(
        "score_grid.html",
        components=components,
        component=component,
        criteria=criteria,
        all_judges=all_judges if component else [],
        judge_columns=judge_columns,
        selected_unit=selected_unit,
        selected_division=selected_division,
        selected_judge_id=selected_judge_id,
        grid_rows=grid_rows,
        summary=summary
    )


# SCORE SUBMISSION REVIEW
# ==========================================

# Super Admin and Master Tabulator can review submitted sheets.
@admin_bp.route("/admin/scoring")
@roles_required("superadmin", "master")
def scoring_review():

    submissions = ScoreSubmission.query.order_by(
        ScoreSubmission.created_at.desc()
    ).all()

    return render_template(
        "score_review.html",
        submissions=submissions
    )


# ==========================================
# LOCK SUBMITTED SCORE SHEET
# ==========================================

# Super Admin and Master Tabulator can lock submitted sheets.
@admin_bp.route(
    "/admin/scoring/<int:submission_id>/lock",
    methods=["POST"]
)
@roles_required("superadmin", "master")
def lock_score(submission_id):

    submission = db.session.get(
        ScoreSubmission,
        submission_id
    )

    if not submission:
        flash("Score submission not found.", "danger")
        return redirect(url_for("admin.scoring_review"))

    if submission.status != "submitted":
        flash(
            "Only submitted score sheets can be locked.",
            "warning"
        )
        return redirect(url_for("admin.scoring_review"))

    if submission.locked_at:
        flash("This score sheet is already locked.", "warning")
        return redirect(url_for("admin.scoring_review"))

    submission.locked_at = datetime.utcnow()
    db.session.commit()

    flash("Score sheet locked successfully.", "success")

    return redirect(url_for("admin.scoring_review"))


# ==========================================
# DELETE UNLOCKED SCORE SUBMISSION
# SUPER ADMIN ONLY
# ==========================================

@admin_bp.route(
    "/admin/scoring/<int:submission_id>/delete",
    methods=["POST"]
)
@roles_required("superadmin")
def delete_score_submission(submission_id):

    submission = db.session.get(ScoreSubmission, submission_id)

    if not submission:
        flash("Score submission not found.", "danger")
        return redirect(url_for("admin.scoring_review"))

    if submission.locked_at:
        flash("Locked score sheets cannot be deleted.", "danger")
        return redirect(url_for("admin.scoring_review"))

    if request.form.get("confirm_delete") != "yes":
        flash("Deletion was not confirmed.", "warning")
        return redirect(url_for("admin.scoring_review"))

    candidate_name = (
        submission.candidate.full_name
        if submission.candidate else "Unknown Candidate"
    )
    judge_name = (
        submission.judge.name
        if submission.judge else "Unknown Judge"
    )
    component_name = (
        submission.component.name
        if submission.component else "Unknown Component"
    )

    details = {
        "submission_id": submission.id,
        "candidate": candidate_name,
        "judge": judge_name,
        "component": component_name,
        "status": submission.status,
        "score_entries": len(submission.scores)
    }

    try:
        audit_log = SystemAuditLog(
            actor_id=current_user.id,
            actor_name=current_user.name or "Super Admin",
            actor_role=current_user.role,
            action="DELETE_SCORE_SUBMISSION",
            module="SCORING",
            entity_type="ScoreSubmission",
            entity_id=str(submission.id),
            description=(
                f"Deleted unlocked score submission for {candidate_name}, "
                f"entered by {judge_name}, under {component_name}."
            ),
            previous_value=json.dumps(details),
            new_value=None,
            ip_address=request.remote_addr
        )

        db.session.add(audit_log)
        db.session.delete(submission)
        db.session.commit()

        flash(
            "Score submission deleted successfully. The deletion was recorded in the audit log.",
            "success"
        )

    except Exception:
        db.session.rollback()
        flash(
            "Unable to delete the score submission. No changes were saved.",
            "danger"
        )

    return redirect(url_for("admin.scoring_review"))


# ==========================================
# JUDGE MANAGEMENT
# ==========================================

@admin_bp.route("/judges")
@roles_required("superadmin", "master")
def judges():

    judges = User.query.filter_by(
        role="judge"
    ).order_by(User.name).all()

    components = CompetitionComponent.query.order_by(
        CompetitionComponent.group_name,
        CompetitionComponent.name
    ).all()

    return render_template(
        "judges.html",
        judges=judges,
        components=components
    )


@admin_bp.route("/judges/add", methods=["POST"])
@roles_required("superadmin")
def add_judge():

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    if not name or not email or len(password) < 12:
        flash(
            "Name and email are required. Password must be at least 12 characters.",
            "danger"
        )
        return redirect(url_for("admin.judges"))

    db.session.add(
        User(
            name=name,
            email=email,
            password_hash=generate_password_hash(password),
            role="judge",
            is_active=True
        )
    )

    try:
        db.session.commit()
        flash("Judge account created successfully.", "success")

    except IntegrityError:
        db.session.rollback()
        flash("That email address is already registered.", "danger")

    return redirect(url_for("admin.judges"))


@admin_bp.route(
    "/judges/<int:judge_id>/edit",
    methods=["POST"]
)
@roles_required("superadmin")
def edit_judge(judge_id):

    judge = User.query.filter_by(
        id=judge_id,
        role="judge"
    ).first_or_404()

    name = request.form.get("name", judge.name).strip()
    email = request.form.get("email", judge.email).strip().lower()
    new_password = request.form.get("password", "")

    if not name or not email:
        flash("Name and email are required.", "danger")
        return redirect(url_for("admin.judges"))

    judge.name = name
    judge.email = email

    if new_password:
        if len(new_password) < 12:
            flash("New password must be at least 12 characters.", "danger")
            return redirect(url_for("admin.judges"))

        judge.password_hash = generate_password_hash(new_password)

    try:
        db.session.commit()
        flash("Judge details updated successfully.", "success")

    except IntegrityError:
        db.session.rollback()
        flash("That email address is already in use.", "danger")

    return redirect(url_for("admin.judges"))


@admin_bp.route(
    "/judges/<int:judge_id>/status",
    methods=["POST"]
)
@roles_required("superadmin")
def judge_status(judge_id):

    judge = User.query.filter_by(
        id=judge_id,
        role="judge"
    ).first_or_404()

    judge.is_active = not judge.is_active
    db.session.commit()

    flash("Judge account status updated.", "success")

    return redirect(url_for("admin.judges"))


@admin_bp.route(
    "/judges/<int:judge_id>/delete",
    methods=["POST"]
)
@roles_required("superadmin")
def delete_judge(judge_id):

    judge = User.query.filter_by(
        id=judge_id,
        role="judge"
    ).first_or_404()

    existing_scores = ScoreSubmission.query.filter_by(
        judge_id=judge.id
    ).first()

    if existing_scores:
        judge.is_active = False
        db.session.commit()

        flash(
            "This judge has existing score records. The account was deactivated instead of deleted.",
            "warning"
        )

        return redirect(url_for("admin.judges"))

    JudgeAssignment.query.filter_by(
        judge_id=judge.id
    ).delete()

    db.session.delete(judge)
    db.session.commit()

    flash("Judge account and its assignments deleted.", "success")

    return redirect(url_for("admin.judges"))


# ==========================================
# JUDGE ASSIGNMENTS
# ==========================================



@admin_bp.route("/assignments/add", methods=["POST"])
@roles_required("superadmin")
def add_assignment():
    judge_id = request.form.get("judge_id", type=int)
    component_id = request.form.get("component_id", type=int)

    judge = User.query.filter_by(
        id=judge_id,
        role="judge",
        is_active=True
    ).first()

    component = db.session.get(CompetitionComponent, component_id)

    if not judge or not component or not component.is_active:
        flash("Select an active judge and active component.", "danger")
        return redirect(url_for("admin.judges"))

    is_workshop = component.group_name == "workshop"

    if is_workshop:
        selected_scope = request.form.get(
            "division_scope", ""
        ).strip().upper()

        if selected_scope not in {"HEU", "BEU", "BOTH"}:
            flash(
                "Select HEU, BEU, or Both for the workshop assignment.",
                "danger"
            )
            return redirect(url_for("admin.judges"))

        requested_scopes = (
            ["HEU", "BEU"] if selected_scope == "BOTH"
            else [selected_scope]
        )
    else:
        selected_scope = None
        requested_scopes = [None]

    existing_assignments = JudgeAssignment.query.filter_by(
        judge_id=judge.id,
        component_id=component.id
    ).all()

    # Do not mix a legacy shared workshop assignment with scoped
    # assignments for the same judge and component.
    if is_workshop and any(
        assignment.division_scope is None
        for assignment in existing_assignments
    ):
        flash(
            "This judge already has a shared assignment for this workshop. "
            "Review or remove that assignment before adding a division-scoped "
            "assignment.",
            "warning"
        )
        return redirect(url_for("admin.judges"))

    existing_scopes = {
        assignment.division_scope
        for assignment in existing_assignments
    }

    scopes_to_add = [
        scope for scope in requested_scopes
        if scope not in existing_scopes
    ]

    if not scopes_to_add:
        flash(
            "This judge already has the selected assignment.",
            "warning"
        )
        return redirect(url_for("admin.judges"))

    try:
        for scope in scopes_to_add:
            db.session.add(
                JudgeAssignment(
                    judge_id=judge.id,
                    component_id=component.id,
                    division_scope=scope
                )
            )

        db.session.commit()

        if is_workshop:
            flash(
                f"Judge assigned to {selected_scope} for {component.name}.",
                "success"
            )
        else:
            flash("Judge assignment added successfully.", "success")

    except IntegrityError:
        db.session.rollback()
        flash(
            "Unable to add the assignment. Please check for duplicates.",
            "danger"
        )

    return redirect(url_for("admin.judges"))


@admin_bp.route(
    "/assignments/<int:assignment_id>/delete",
    methods=["POST"]
)
@roles_required("superadmin")
def delete_assignment(assignment_id):

    assignment = db.session.get(
        JudgeAssignment,
        assignment_id
    )

    if not assignment:
        flash(
            "Judge assignment not found.",
            "danger"
        )
        return redirect(url_for("admin.judges"))

    try:
        db.session.delete(assignment)
        db.session.commit()

        flash(
            "Judge assignment removed successfully.",
            "success"
        )

    except Exception:
        db.session.rollback()

        flash(
            "Unable to remove the judge assignment.",
            "danger"
        )

    return redirect(url_for("admin.judges"))

# ==========================================
# EVENT HEAD MANAGEMENT
# ==========================================

@admin_bp.route("/event-heads")
@roles_required("superadmin", "master")
def event_heads():

    event_heads = User.query.filter_by(
        role="event_head"
    ).order_by(User.name).all()

    assignments = EventHeadWorkshopAssignment.query.order_by(
        EventHeadWorkshopAssignment.workshop_number
    ).all()

    assignment_lookup = {
        (assignment.event_head_id, assignment.workshop_number): assignment
        for assignment in assignments
    }

    return render_template(
        "event_heads.html",
        event_heads=event_heads,
        assignments=assignments,
        assignment_lookup=assignment_lookup,
        workshops=range(1, 5)
    )


@admin_bp.route("/event-heads/add", methods=["POST"])
@roles_required("superadmin")
def add_event_head():

    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    password = request.form.get("password", "")

    if not name or not email or len(password) < 12:
        flash(
            "Name and email are required. Password must be at least 12 characters.",
            "danger"
        )
        return redirect(url_for("admin.event_heads"))

    event_head = User(
        name=name,
        email=email,
        password_hash=generate_password_hash(password),
        role="event_head",
        is_active=True
    )

    db.session.add(event_head)

    try:
        db.session.commit()
        flash("Event Head account created successfully.", "success")

    except IntegrityError:
        db.session.rollback()
        flash("That email address is already registered.", "danger")

    return redirect(url_for("admin.event_heads"))


@admin_bp.route(
    "/event-heads/<int:event_head_id>/edit",
    methods=["POST"]
)
@roles_required("superadmin")
def edit_event_head(event_head_id):

    event_head = User.query.filter_by(
        id=event_head_id,
        role="event_head"
    ).first_or_404()

    name = request.form.get("name", event_head.name).strip()
    email = request.form.get(
        "email",
        event_head.email
    ).strip().lower()

    new_password = request.form.get("password", "")

    if not name or not email:
        flash("Name and email are required.", "danger")
        return redirect(url_for("admin.event_heads"))

    if new_password and len(new_password) < 12:
        flash("New password must be at least 12 characters.", "danger")
        return redirect(url_for("admin.event_heads"))

    event_head.name = name
    event_head.email = email

    if new_password:
        event_head.password_hash = generate_password_hash(new_password)

    try:
        db.session.commit()
        flash("Event Head details updated successfully.", "success")

    except IntegrityError:
        db.session.rollback()
        flash("That email address is already registered.", "danger")

    return redirect(url_for("admin.event_heads"))


@admin_bp.route(
    "/event-heads/<int:event_head_id>/status",
    methods=["POST"]
)
@roles_required("superadmin")
def event_head_status(event_head_id):

    event_head = User.query.filter_by(
        id=event_head_id,
        role="event_head"
    ).first_or_404()

    event_head.is_active = not event_head.is_active

    db.session.commit()

    flash("Event Head account status updated.", "success")

    return redirect(url_for("admin.event_heads"))


# ==========================================
# EVENT HEAD WORKSHOP ASSIGNMENTS
# ==========================================

@admin_bp.route(
    "/event-heads/<int:event_head_id>/assign",
    methods=["POST"]
)
@roles_required("superadmin")
def assign_event_head_workshop(event_head_id):

    event_head = User.query.filter_by(
        id=event_head_id,
        role="event_head",
        is_active=True
    ).first()

    if not event_head:
        flash("Active Event Head account not found.", "danger")
        return redirect(url_for("admin.event_heads"))

    workshop_number = request.form.get(
        "workshop_number",
        type=int
    )

    if workshop_number not in {1, 2, 3, 4}:
        flash("Select a valid workshop.", "danger")
        return redirect(url_for("admin.event_heads"))

    assignment = EventHeadWorkshopAssignment.query.filter_by(
        event_head_id=event_head.id,
        workshop_number=workshop_number
    ).first()

    if assignment:

        if assignment.is_active:
            flash(
                "This Event Head is already assigned to that workshop.",
                "warning"
            )
        else:
            assignment.is_active = True
            assignment.assigned_by_id = current_user.id
            assignment.assigned_at = datetime.utcnow()

            db.session.commit()

            flash("Workshop assignment reactivated.", "success")

        return redirect(url_for("admin.event_heads"))

    assignment = EventHeadWorkshopAssignment(
        event_head_id=event_head.id,
        workshop_number=workshop_number,
        assigned_by_id=current_user.id,
        is_active=True
    )

    db.session.add(assignment)

    try:
        db.session.commit()
        flash("Workshop assignment added successfully.", "success")

    except IntegrityError:
        db.session.rollback()
        flash("Unable to save this workshop assignment.", "danger")

    return redirect(url_for("admin.event_heads"))


@admin_bp.route(
    "/event-head-assignments/<int:assignment_id>/status",
    methods=["POST"]
)
@roles_required("superadmin")
def event_head_assignment_status(assignment_id):

    assignment = db.session.get(
        EventHeadWorkshopAssignment,
        assignment_id
    )

    if not assignment:
        flash("Workshop assignment not found.", "danger")
        return redirect(url_for("admin.event_heads"))

    assignment.is_active = not assignment.is_active

    db.session.commit()

    flash("Workshop assignment status updated.", "success")

    return redirect(url_for("admin.event_heads"))


# ==========================================
# MASTER TABULATOR - ACTIVITY SCORE MANAGEMENT
# ==========================================

@admin_bp.route("/master/activity-scores")
@roles_required("master", "superadmin")
def activity_scores():

    activities = QualifyingActivity.query.filter_by(
        is_active=True
    ).order_by(
        QualifyingActivity.group_name,
        QualifyingActivity.sort_order,
        QualifyingActivity.name
    ).all()

    candidates = Candidate.query.filter_by(
        is_archived=False
    ).order_by(
        Candidate.division,
        Candidate.college,
        Candidate.full_name
    ).all()

    scores = CandidateActivityScore.query.order_by(
        CandidateActivityScore.updated_at.desc()
    ).all()

    score_lookup = {
        (score.candidate_id, score.activity_id): score
        for score in scores
    }

    return render_template(
        "master_activity_scores.html",
        activities=activities,
        candidates=candidates,
        score_lookup=score_lookup
    )


@admin_bp.route(
    "/master/activity-scores/<int:activity_id>/<int:candidate_id>",
    methods=["POST"]
)
@roles_required("master", "superadmin")
def save_activity_score(activity_id, candidate_id):

    activity = db.session.get(
        QualifyingActivity,
        activity_id
    )

    candidate = db.session.get(
        Candidate,
        candidate_id
    )

    if not activity or not activity.is_active:
        flash("Activity not found or inactive.", "danger")
        return redirect(url_for("admin.activity_scores"))

    if not candidate or candidate.is_archived:
        flash("Candidate not found or archived.", "danger")
        return redirect(url_for("admin.activity_scores"))

    try:
        score_value = float(request.form.get("score", ""))

    except (ValueError, TypeError):
        flash("Enter a valid numerical score.", "danger")
        return redirect(url_for("admin.activity_scores"))

    if not 0 <= score_value <= 100:
        flash("Activity scores must be between 0 and 100.", "danger")
        return redirect(url_for("admin.activity_scores"))

    action = request.form.get("action", "draft").strip().lower()

    if action not in {"draft", "submit"}:
        flash("Invalid score action.", "danger")
        return redirect(url_for("admin.activity_scores"))

    existing = CandidateActivityScore.query.filter_by(
        candidate_id=candidate.id,
        activity_id=activity.id
    ).first()

    if existing and existing.status == "approved":
        flash(
            "This activity score is already approved. It cannot be edited through this form.",
            "warning"
        )
        return redirect(url_for("admin.activity_scores"))

    if existing and existing.status == "submitted":
        flash(
            "This score has already been submitted. It must be returned for revision before editing.",
            "warning"
        )
        return redirect(url_for("admin.activity_scores"))

    if existing:

        existing.score = score_value
        existing.status = (
            "submitted" if action == "submit" else "draft"
        )
        existing.submitted_at = (
            datetime.utcnow() if action == "submit" else None
        )

    else:

        new_score = CandidateActivityScore(
            candidate_id=candidate.id,
            activity_id=activity.id,
            score=score_value,
            status="submitted" if action == "submit" else "draft",
            entered_by_id=current_user.id,
            submitted_at=(
                datetime.utcnow() if action == "submit" else None
            )
        )

        db.session.add(new_score)

    try:
        db.session.commit()

        if action == "submit":
            flash("Activity score submitted for approval.", "success")
        else:
            flash("Activity score saved as draft.", "success")

    except IntegrityError:
        db.session.rollback()
        flash("Unable to save this activity score.", "danger")

    return redirect(url_for("admin.activity_scores"))


# ==========================================
# APPROVE OR REJECT ACTIVITY SCORES
# ==========================================

@admin_bp.route(
    "/master/activity-scores/<int:score_id>/review",
    methods=["POST"]
)
@roles_required("master", "superadmin")
def review_activity_score(score_id):

    activity_score = db.session.get(
        CandidateActivityScore,
        score_id
    )

    if not activity_score:
        flash("Activity score record not found.", "danger")
        return redirect(url_for("admin.activity_scores"))

    if activity_score.status != "submitted":
        flash(
            "Only submitted activity scores can be reviewed.",
            "warning"
        )
        return redirect(url_for("admin.activity_scores"))

    decision = request.form.get("decision", "").strip().lower()
    notes = request.form.get("notes", "").strip()

    if decision not in {"approve", "reject"}:
        flash("Select a valid review decision.", "danger")
        return redirect(url_for("admin.activity_scores"))

    activity_score.notes = notes

    if decision == "approve":

        activity_score.status = "approved"
        activity_score.approved_by_id = current_user.id
        activity_score.approved_at = datetime.utcnow()

        flash("Activity score approved successfully.", "success")

    else:

        activity_score.status = "rejected"
        activity_score.approved_by_id = None
        activity_score.approved_at = None

        flash(
            "Activity score rejected. It can be revised and resubmitted.",
            "warning"
        )

    db.session.commit()

    return redirect(url_for("admin.activity_scores"))


# ==========================================
# TOP 3 TIE-BREAKING
# ==========================================

@admin_bp.route("/master/tie-breaks")
@roles_required("master", "superadmin")
def tie_breaking():

    results = calculate_all_results()

    return render_template(
        "tie_breaking.html",
        results=results
    )


@admin_bp.route(
    "/master/tie-breaks/<division>/resolve",
    methods=["POST"]
)
@roles_required("master", "superadmin")
def resolve_top_three_tie(division):

    valid_divisions = {
        "Ambassador",
        "Ambassadress"
    }

    if division not in valid_divisions:
        flash("Invalid candidate division.", "danger")
        return redirect(url_for("admin.tie_breaking"))

    results = calculate_all_results()
    division_data = results.get(division)

    if not division_data or not division_data.get("tie_pending"):
        flash(
            "There is no unresolved third-place tie for this division.",
            "warning"
        )
        return redirect(url_for("admin.tie_breaking"))

    tie_candidates = division_data.get("tie_candidates", [])

    if len(tie_candidates) < 2:
        flash(
            "The tie could not be verified. No decision was recorded.",
            "danger"
        )
        return redirect(url_for("admin.tie_breaking"))

    tied_candidate_ids = sorted(
        item["candidate"].id
        for item in tie_candidates
    )

    qualifying_score = float(
        tie_candidates[0]["qualifying_score"]
    )

    selected_candidate_id = request.form.get(
        "selected_candidate_id",
        type=int
    )

    decision_reason = request.form.get(
        "decision_reason",
        ""
    ).strip()

    if selected_candidate_id not in tied_candidate_ids:
        flash(
            "Select only one of the candidates tied for third place.",
            "danger"
        )
        return redirect(url_for("admin.tie_breaking"))

    if len(decision_reason) < 10:
        flash(
            "A committee decision justification of at least 10 characters is required.",
            "danger"
        )
        return redirect(url_for("admin.tie_breaking"))

    tied_ids_json = json.dumps(tied_candidate_ids)

    existing_decision = TopThreeTieDecision.query.filter_by(
        division=division,
        qualifying_score=qualifying_score,
        tied_candidate_ids=tied_ids_json
    ).first()

    if existing_decision and existing_decision.status == "resolved":
        flash(
            "A decision has already been recorded for this tie.",
            "warning"
        )
        return redirect(url_for("admin.tie_breaking"))

    if existing_decision:
        tie_decision = existing_decision

    else:
        tie_decision = TopThreeTieDecision(
            division=division,
            qualifying_score=qualifying_score,
            tied_candidate_ids=tied_ids_json,
            status="pending"
        )

        db.session.add(tie_decision)

    tie_decision.selected_candidate_id = selected_candidate_id
    tie_decision.status = "resolved"
    tie_decision.decision_reason = decision_reason
    tie_decision.decided_by_id = current_user.id
    tie_decision.decided_at = datetime.utcnow()

    try:
        db.session.commit()

    except IntegrityError:
        db.session.rollback()
        flash(
            "The tie-breaking decision could not be saved. Please try again.",
            "danger"
        )
        return redirect(url_for("admin.tie_breaking"))

    flash(
        "The tie-breaking decision has been recorded successfully.",
        "success"
    )

    return redirect(url_for("admin.tie_breaking"))
