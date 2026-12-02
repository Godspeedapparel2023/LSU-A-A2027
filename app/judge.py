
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
# WORKSHOP 1 HEU / BEU CONFIGURATION
# ==========================================

WORKSHOP_ONE_NAME = (
    "Workshop Session 1: Faith Formation - Lasallian Spirituality"
)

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


# ==========================================
# JUDGE ASSIGNMENT HELPERS
# ==========================================

def get_assignment_and_component(component_id):

    assignment = JudgeAssignment.query.filter_by(
        judge_id=current_user.id,
        component_id=component_id
    ).first()

    if not assignment:
        abort(403)

    component = db.session.get(
        CompetitionComponent,
        component_id
    )

    if not component or not component.is_active:
        abort(404)

    # Workshop 1 must have an explicit division scope.
    if (
        component.name == WORKSHOP_ONE_NAME
        and assignment.division_scope not in ("HEU", "BEU")
    ):
        abort(403)

    return assignment, component


def candidate_is_allowed(candidate, assignment, component):

    # Other components retain their existing candidate access.
    if component.name != WORKSHOP_ONE_NAME:
        return True

    if assignment.division_scope == "HEU":
        return candidate.college in HEU_COLLEGES

    if assignment.division_scope == "BEU":
        return candidate.college in BEU_COLLEGES

    return False


def get_assigned_candidates(assignment, component):

    query = Candidate.query.filter_by(
        is_archived=False
    )

    if component.name == WORKSHOP_ONE_NAME:

        if assignment.division_scope == "HEU":
            query = query.filter(
                Candidate.college.in_(HEU_COLLEGES)
            )

        elif assignment.division_scope == "BEU":
            query = query.filter(
                Candidate.college.in_(BEU_COLLEGES)
            )

        else:
            abort(403)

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

    mcc_assignments = []
    workshop_assignments = []
    final_assignments = []

    for assignment in assignments:

        component = assignment.component

        if not component or not component.is_active:
            continue

        if component.group_name == "mcc":
            mcc_assignments.append(component)

        elif component.group_name == "workshop":
            workshop_assignments.append(component)

        elif component.group_name == "final_night":
            final_assignments.append(component)

    return render_template(
        "judge_dashboard.html",
        mcc_assignments=mcc_assignments,
        workshop_assignments=workshop_assignments,
        final_assignments=final_assignments
    )


# ==========================================
# VIEW ASSIGNED CANDIDATES
# ==========================================

@judge_bp.route("/judge/component/<int:component_id>")
@login_required
@roles_required("judge")
def component_candidates(component_id):

    assignment, component = get_assignment_and_component(
        component_id
    )

    candidates = get_assigned_candidates(
        assignment,
        component
    )

    submissions = {
        submission.candidate_id: submission
        for submission in ScoreSubmission.query.filter_by(
            judge_id=current_user.id,
            component_id=component.id
        ).all()
    }

    return render_template(
        "judge_candidates.html",
        component=component,
        candidates=candidates,
        submissions=submissions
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

    assignment, component = get_assignment_and_component(
        component_id
    )

    candidate = Candidate.query.filter_by(
        id=candidate_id,
        is_archived=False
    ).first_or_404()

    # Enforce division access even if a judge manually enters
    # another candidate's score-sheet URL.
    if not candidate_is_allowed(
        candidate,
        assignment,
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
