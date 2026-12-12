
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

from flask_login import login_required, current_user

from app import db
from app.models import (
    User,
    Candidate,
    CompetitionComponent,
    JudgeAssignment,
    ScoringCriterion,
    ScoreSubmission,
    ScoreEntry
)
from app.permissions import roles_required


judge_bp = Blueprint("judge", __name__)


# ==========================================
# WORKSHOP HEU / BEU CONFIGURATION
# ==========================================

HEU_COLLEGES = {
    "College of Arts and Sciences",
    "College of Business and Accountancy",
    "College of Computer Science Engineering and Architecture",
    "College of Criminal Justice Education",
    "College of Nursing",
    "College of Teacher Education",
    "College of Tourism and Hospitality Management",
}

BEU_COLLEGES = {
    "Ben",
    "Jai",
    "Migz",
    "Myu",
    "Rafi",
    "Rech",
    "Scubi",
    "Sol",
}


def is_workshop_component(component):
    return bool(component and component.group_name == "workshop")


def get_candidate_scope(candidate):
    if candidate.college in HEU_COLLEGES:
        return "HEU"
    if candidate.college in BEU_COLLEGES:
        return "BEU"
    return None


# ==========================================
# JUDGE ASSIGNMENT HELPERS
# ==========================================

def get_assignment_and_component(component_id):

    assignments = JudgeAssignment.query.filter_by(
        judge_id=current_user.id,
        component_id=component_id
    ).all()

    if not assignments:
        abort(403)

    component = db.session.get(
        CompetitionComponent,
        component_id
    )

    if not component or not component.is_active:
        abort(404)

    if is_workshop_component(component):
        valid_scopes = {"HEU", "BEU", None}

        if any(
            assignment.division_scope not in valid_scopes
            for assignment in assignments
        ):
            abort(403)

    return assignments, component


def candidate_is_allowed(candidate, assignments, component):

    if not is_workshop_component(component):
        return True

    assigned_scopes = {
        assignment.division_scope
        for assignment in assignments
    }

    # Preserve access for existing legacy shared assignments.
    if None in assigned_scopes:
        return True

    candidate_scope = get_candidate_scope(candidate)

    return candidate_scope in assigned_scopes


def get_assigned_candidates(assignments, component):

    query = Candidate.query.filter_by(
        is_archived=False
    )

    if is_workshop_component(component):

        assigned_scopes = {
            assignment.division_scope
            for assignment in assignments
        }

        # Legacy shared assignments continue to see all candidates.
        if None not in assigned_scopes:

            if not assigned_scopes.issubset({"HEU", "BEU"}):
                abort(403)

            allowed_colleges = set()

            if "HEU" in assigned_scopes:
                allowed_colleges.update(HEU_COLLEGES)

            if "BEU" in assigned_scopes:
                allowed_colleges.update(BEU_COLLEGES)

            if not allowed_colleges:
                abort(403)

            query = query.filter(
                Candidate.college.in_(allowed_colleges)
            )

    return query.order_by(
        Candidate.division,
        Candidate.candidate_number,
        Candidate.full_name
    ).all()


# ==========================================
# JUDGE DASHBOARD
# ==========================================

@judge_bp.route("/judge/dashboard")
@login_required
@roles_required("judge")
def dashboard():

    assignments = JudgeAssignment.query.filter_by(
        judge_id=current_user.id
    ).all()

    # Dictionaries prevent duplicate component cards
    # when a judge has separate HEU and BEU assignments.
    mcc_assignments = {}
    workshop_assignments = {}
    final_assignments = {}

    for assignment in assignments:

        component = assignment.component

        if not component or not component.is_active:
            continue

        if component.group_name == "mcc":
            mcc_assignments[component.id] = component

        elif component.group_name == "workshop":
            workshop_assignments[component.id] = component

        elif component.group_name == "final_night":
            final_assignments[component.id] = component

    return render_template(
        "judge_dashboard.html",
        mcc_assignments=list(mcc_assignments.values()),
        workshop_assignments=list(workshop_assignments.values()),
        final_assignments=list(final_assignments.values())
    )


# ==========================================
# VIEW ASSIGNED CANDIDATES
# ==========================================


@judge_bp.route(
    "/judge/component/<int:component_id>",
    methods=["GET", "POST"]
)
@login_required
@roles_required("judge")
def component_candidates(component_id):

    assignments, component = get_assignment_and_component(
        component_id
    )

    candidates = get_assigned_candidates(
        assignments,
        component
    )

    criteria = ScoringCriterion.query.filter_by(
        component_id=component.id,
        is_active=True
    ).order_by(
        ScoringCriterion.sort_order
    ).all()

    if not criteria:
        flash(
            "This component has no active scoring criteria. Contact the Super Administrator.",
            "warning"
        )
        return redirect(url_for("judge.dashboard"))

    candidate_ids = [candidate.id for candidate in candidates]

    existing_submissions = ScoreSubmission.query.filter_by(
        judge_id=current_user.id,
        component_id=component.id
    ).filter(
        ScoreSubmission.candidate_id.in_(candidate_ids)
    ).all() if candidate_ids else []

    submissions = {
        submission.candidate_id: submission
        for submission in existing_submissions
    }

    scores_by_candidate = {
        candidate.id: {}
        for candidate in candidates
    }

    for candidate in candidates:
        submission = submissions.get(candidate.id)

        if submission:
            scores_by_candidate[candidate.id] = {
                entry.criterion_id: entry.score
                for entry in submission.scores
            }

    if request.method == "POST":

        action = request.form.get("action")

        if action not in {"save_all", "submit_all"}:
            abort(400)

        pending_updates = []
        validation_errors = []

        for candidate in candidates:

            submission = submissions.get(candidate.id)

            # Submitted and locked sheets are never modified.
            if submission and (
                submission.status == "submitted"
                or submission.locked_at
            ):
                continue

            candidate_scores = {}

            for criterion in criteria:

                field_name = (
                    f"score_{candidate.id}_{criterion.id}"
                )

                raw_score = request.form.get(
                    field_name, ""
                ).strip()

                if raw_score == "":
                    if action == "submit_all":
                        validation_errors.append(
                            f"{candidate.full_name}: "
                            f"Missing {criterion.name}."
                        )
                    continue

                try:
                    score = float(raw_score)
                except (ValueError, TypeError):
                    validation_errors.append(
                        f"{candidate.full_name}: "
                        f"Invalid score for {criterion.name}."
                    )
                    continue

                if (
                    score < 0
                    or score > float(criterion.max_score)
                ):
                    validation_errors.append(
                        f"{candidate.full_name}: "
                        f"{criterion.name} must be between "
                        f"0 and {criterion.max_score}."
                    )
                    continue

                candidate_scores[criterion.id] = score

            pending_updates.append(
                (candidate, submission, candidate_scores)
            )

        if validation_errors:
            for error in validation_errors[:8]:
                flash(error, "danger")

            if len(validation_errors) > 8:
                flash(
                    f"And {len(validation_errors) - 8} more scoring errors. "
                    "Please review the grid.",
                    "warning"
                )

            return redirect(
                url_for(
                    "judge.component_candidates",
                    component_id=component.id
                )
            )

        try:
            updated_count = 0
            submitted_count = 0

            for candidate, submission, candidate_scores in pending_updates:

                # Do not create empty submissions when saving drafts.
                if not candidate_scores and submission is None:
                    continue

                if submission is None:
                    submission = ScoreSubmission(
                        judge_id=current_user.id,
                        candidate_id=candidate.id,
                        component_id=component.id,
                        status="draft"
                    )
                    db.session.add(submission)
                    db.session.flush()

                if (
                    submission.status != "draft"
                    or submission.locked_at
                ):
                    continue

                for criterion in criteria:

                    if criterion.id not in candidate_scores:
                        continue

                    entry = ScoreEntry.query.filter_by(
                        submission_id=submission.id,
                        criterion_id=criterion.id
                    ).first()

                    if entry:
                        entry.score = candidate_scores[criterion.id]
                    else:
                        db.session.add(
                            ScoreEntry(
                                submission_id=submission.id,
                                criterion_id=criterion.id,
                                score=candidate_scores[criterion.id]
                            )
                        )

                if action == "submit_all":
                    submission.status = "submitted"
                    submission.submitted_at = datetime.utcnow()
                    submitted_count += 1
                else:
                    submission.status = "draft"

                updated_count += 1

            db.session.commit()

            if action == "submit_all":
                flash(
                    f"Successfully submitted {submitted_count} candidate score sheet(s). "
                    "Submitted sheets are now locked from judge editing.",
                    "success"
                )
            else:
                flash(
                    f"Draft scores saved for {updated_count} candidate(s).",
                    "success"
                )

        except Exception:
            db.session.rollback()
            raise

        return redirect(
            url_for(
                "judge.component_candidates",
                component_id=component.id
            )
        )

    return render_template(
        "judge_score_grid.html",
        component=component,
        candidates=candidates,
        criteria=criteria,
        submissions=submissions,
        scores_by_candidate=scores_by_candidate
    )


# ==========================================
# OPEN SCORE SHEET
# ==========================================

@judge_bp.route(
    "/judge/component/<int:component_id>/candidate/<int:candidate_id>",
    methods=["GET", "POST"]
)
@login_required
@roles_required("judge")
def score_candidate(component_id, candidate_id):

    assignments, component = get_assignment_and_component(
        component_id
    )

    candidate = Candidate.query.filter_by(
        id=candidate_id,
        is_archived=False
    ).first_or_404()

    # Enforce assignment scope even if a judge manually
    # enters another candidate's score-sheet URL.
    if not candidate_is_allowed(
        candidate,
        assignments,
        component
    ):
        abort(403)

    criteria = ScoringCriterion.query.filter_by(
        component_id=component.id,
        is_active=True
    ).order_by(
        ScoringCriterion.sort_order
    ).all()

    if not criteria:
        flash(
            "This component has no active scoring criteria. Contact the Super Administrator.",
            "warning"
        )
        return redirect(
            url_for(
                "judge.component_candidates",
                component_id=component.id
            )
        )

    submission = ScoreSubmission.query.filter_by(
        judge_id=current_user.id,
        candidate_id=candidate.id,
        component_id=component.id
    ).first()

    if submission and (
        submission.status == "submitted"
        or submission.locked_at
    ):
        flash(
            "This score sheet has already been submitted or locked.",
            "warning"
        )
        return redirect(
            url_for(
                "judge.component_candidates",
                component_id=component.id
            )
        )

    if request.method == "POST":

        action = request.form.get("action", "save")

        if action not in {"save", "submit"}:
            abort(400)

        scores = {}

        for criterion in criteria:

            raw_score = request.form.get(
                f"criterion_{criterion.id}",
                ""
            ).strip()

            try:
                score = float(raw_score)

            except (ValueError, TypeError):
                flash(
                    f"Enter a valid score for {criterion.name}.",
                    "danger"
                )
                return redirect(
                    url_for(
                        "judge.score_candidate",
                        component_id=component.id,
                        candidate_id=candidate.id
                    )
                )

            if score < 0 or score > criterion.max_score:
                flash(
                    f"The score for {criterion.name} must be between 0 and {criterion.max_score}.",
                    "danger"
                )
                return redirect(
                    url_for(
                        "judge.score_candidate",
                        component_id=component.id,
                        candidate_id=candidate.id
                    )
                )

            scores[criterion.id] = score

        if submission is None:

            submission = ScoreSubmission(
                judge_id=current_user.id,
                candidate_id=candidate.id,
                component_id=component.id,
                status="draft"
            )

            db.session.add(submission)
            db.session.flush()

        if submission.status != "draft" or submission.locked_at:
            abort(403)

        for criterion in criteria:

            existing_entry = ScoreEntry.query.filter_by(
                submission_id=submission.id,
                criterion_id=criterion.id
            ).first()

            if existing_entry:
                existing_entry.score = scores[criterion.id]

            else:
                db.session.add(
                    ScoreEntry(
                        submission_id=submission.id,
                        criterion_id=criterion.id,
                        score=scores[criterion.id]
                    )
                )

        if action == "submit":

            submission.status = "submitted"
            submission.submitted_at = datetime.utcnow()

            flash(
                "Your score sheet has been submitted successfully.",
                "success"
            )

        else:

            submission.status = "draft"

            flash(
                "Your draft score sheet has been saved.",
                "success"
            )

        db.session.commit()

        return redirect(
            url_for(
                "judge.component_candidates",
                component_id=component.id
            )
        )

    existing_scores = {}

    if submission:

        existing_scores = {
            entry.criterion_id: entry.score
            for entry in submission.scores
        }

    return render_template(
        "judge_score_sheet.html",
        component=component,
        candidate=candidate,
        criteria=criteria,
        existing_scores=existing_scores
    )
