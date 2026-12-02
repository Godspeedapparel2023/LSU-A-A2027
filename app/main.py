
from datetime import datetime, date

from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    abort,
    request,
    flash
)

from flask_login import login_required, current_user

from app import db
from app.permissions import normalize_role
from app.models import (
    Candidate,
    WorkshopAttendance,
    WorkshopAttendanceLog,
    EventHeadWorkshopAssignment
)


main_bp = Blueprint("main", __name__)


# ==========================================
# HEU / BEU CONFIGURATION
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


# ==========================================
# ROLE HELPERS
# ==========================================

def get_current_role():
    return normalize_role(current_user.role)


def is_admin_or_master():
    return get_current_role() in ("superadmin", "master")


def get_event_head_workshops():

    assignments = EventHeadWorkshopAssignment.query.filter_by(
        event_head_id=current_user.id,
        is_active=True
    ).all()

    return sorted({
        assignment.workshop_number
        for assignment in assignments
    })


# ==========================================
# PUBLIC HOMEPAGE
# ==========================================

@main_bp.route("/")
def home():

    candidates = Candidate.query.filter_by(
        is_published=True,
        is_archived=False
    ).order_by(
        Candidate.division,
        Candidate.full_name
    ).all()

    # Separate candidates by educational division.
    heu_candidates = [
        candidate for candidate in candidates
        if candidate.college in HEU_COLLEGES
    ]

    beu_candidates = [
        candidate for candidate in candidates
        if candidate.college in BEU_COLLEGES
    ]

    # Separate candidates by gender category.
    heu_ambassadors = [
        candidate for candidate in heu_candidates
        if candidate.division == "Ambassador"
    ]

    heu_ambassadresses = [
        candidate for candidate in heu_candidates
        if candidate.division == "Ambassadress"
    ]

    beu_ambassadors = [
        candidate for candidate in beu_candidates
        if candidate.division == "Ambassador"
    ]

    beu_ambassadresses = [
        candidate for candidate in beu_candidates
        if candidate.division == "Ambassadress"
    ]

    return render_template(
        "home.html",
        candidates=candidates,

        heu_candidates=heu_candidates,
        beu_candidates=beu_candidates,

        heu_ambassadors=heu_ambassadors,
        heu_ambassadresses=heu_ambassadresses,

        beu_ambassadors=beu_ambassadors,
        beu_ambassadresses=beu_ambassadresses,

        total_candidates=len(candidates),
        total_heu=len(heu_candidates),
        total_beu=len(beu_candidates)
    )


# ==========================================
# CANDIDATE PROFILE
# ==========================================

@main_bp.route("/candidate/<int:candidate_id>")
def candidate_profile(candidate_id):

    candidate = Candidate.query.filter_by(
        id=candidate_id,
        is_published=True,
        is_archived=False
    ).first()

    if not candidate:
        abort(404)

    return render_template(
        "candidate_profile.html",
        candidate=candidate
    )


# ==========================================
# USER DASHBOARD REDIRECTION
# ==========================================

@main_bp.route("/dashboard")
@login_required
def dashboard():

    role = get_current_role()

    if role == "superadmin":
        return redirect(url_for("admin.dashboard"))

    if role == "master":
        return redirect(url_for("main.master_dashboard"))

    if role == "content_manager":
        return redirect(url_for("content.candidates"))

    if role == "judge":
        return redirect(url_for("judge.dashboard"))

    if role == "event_head":

        assigned_workshops = get_event_head_workshops()

        if not assigned_workshops:
            flash(
                "Your Event Head account is active, but no workshop has been assigned yet. Please contact the Super Administrator.",
                "warning"
            )

            return redirect(url_for("main.home"))

        return redirect(
            url_for(
                "main.workshop_attendance",
                workshop=assigned_workshops[0]
            )
        )

    abort(403)


# ==========================================
# MASTER TABULATOR DASHBOARD
# ==========================================

@main_bp.route("/master/dashboard")
@login_required
def master_dashboard():

    if not is_admin_or_master():
        abort(403)

    from app.models import (
        JudgeAssignment,
        CompetitionComponent,
        ScoreSubmission,
        User
    )

    total_judges = User.query.filter_by(
        role="judge",
        is_active=True
    ).count()

    total_components = CompetitionComponent.query.filter_by(
        is_active=True
    ).count()

    total_assignments = JudgeAssignment.query.count()

    total_submissions = ScoreSubmission.query.filter_by(
        status="submitted"
    ).count()

    total_drafts = ScoreSubmission.query.filter_by(
        status="draft"
    ).count()

    locked_submissions = ScoreSubmission.query.filter(
        ScoreSubmission.locked_at.isnot(None)
    ).count()

    workshop_components = CompetitionComponent.query.filter_by(
        group_name="workshop",
        is_active=True
    ).order_by(
        CompetitionComponent.id
    ).all()

    final_components = CompetitionComponent.query.filter_by(
        group_name="final_night",
        is_active=True
    ).order_by(
        CompetitionComponent.id
    ).all()

    return render_template(
        "master_dashboard.html",
        total_judges=total_judges,
        total_components=total_components,
        total_assignments=total_assignments,
        total_submissions=total_submissions,
        total_drafts=total_drafts,
        locked_submissions=locked_submissions,
        workshop_components=workshop_components,
        final_components=final_components
    )


# ==========================================
# WORKSHOP ATTENDANCE MANAGEMENT
# ==========================================

@main_bp.route(
    "/master/attendance",
    methods=["GET", "POST"]
)
@login_required
def workshop_attendance():

    role = get_current_role()

    if role not in ("superadmin", "master", "event_head"):
        abort(403)

    workshop_number = request.args.get(
        "workshop",
        default=1,
        type=int
    )

    if request.method == "POST":
        workshop_number = request.form.get(
            "workshop_number",
            default=1,
            type=int
        )

    if workshop_number not in (1, 2, 3, 4):
        abort(404)

    # Event Heads can access only workshops assigned to them.
    if role == "event_head":

        assigned_workshops = get_event_head_workshops()

        if workshop_number not in assigned_workshops:
            abort(403)

    can_edit = role in ("superadmin", "master", "event_head")

    candidates = Candidate.query.filter_by(
        is_archived=False
    ).order_by(
        Candidate.division,
        Candidate.college,
        Candidate.full_name
    ).all()

    if request.method == "POST":

        if not can_edit:
            abort(403)

        attendance_date_value = request.form.get(
            "attendance_date",
            ""
        ).strip()

        try:
            attendance_date = (
                datetime.strptime(
                    attendance_date_value,
                    "%Y-%m-%d"
                ).date()
                if attendance_date_value
                else date.today()
            )

        except ValueError:

            flash("Invalid attendance date.", "danger")

            return redirect(
                url_for(
                    "main.workshop_attendance",
                    workshop=workshop_number
                )
            )

        try:

            for candidate in candidates:

                candidate_id = candidate.id

                status = request.form.get(
                    f"status_{candidate_id}",
                    "absent"
                ).strip().lower()

                if status not in (
                    "present",
                    "late",
                    "absent",
                    "excused"
                ):
                    raise ValueError(
                        f"Invalid attendance status for "
                        f"{candidate.full_name}."
                    )

                time_value = request.form.get(
                    f"time_in_{candidate_id}",
                    ""
                ).strip()

                try:
                    time_in = (
                        datetime.strptime(
                            time_value,
                            "%H:%M"
                        ).time()
                        if time_value
                        else None
                    )

                except ValueError:
                    raise ValueError(
                        f"Invalid time-in entry for "
                        f"{candidate.full_name}."
                    )

                notes = request.form.get(
                    f"notes_{candidate_id}",
                    ""
                ).strip()

                reason = request.form.get(
                    f"reason_{candidate_id}",
                    ""
                ).strip()

                attendance = WorkshopAttendance.query.filter_by(
                    candidate_id=candidate_id,
                    workshop_number=workshop_number
                ).first()

                if attendance and attendance.is_archived:
                    continue

                previous_status = (
                    attendance.status
                    if attendance
                    else None
                )

                if attendance is None:

                    attendance = WorkshopAttendance(
                        candidate_id=candidate_id,
                        workshop_number=workshop_number,
                        status=status,
                        attendance_date=attendance_date,
                        time_in=time_in,
                        notes=notes,
                        recorded_by_id=current_user.id
                    )

                    db.session.add(attendance)
                    db.session.flush()

                    db.session.add(
                        WorkshopAttendanceLog(
                            attendance_id=attendance.id,
                            previous_status=None,
                            new_status=status,
                            change_reason=(
                                reason
                                or "Initial attendance record."
                            ),
                            changed_by_id=current_user.id
                        )
                    )

                else:

                    if previous_status != status:

                        if previous_status is not None and not reason:
                            raise ValueError(
                                f"Please provide a reason for changing "
                                f"{candidate.full_name}'s attendance status."
                            )

                        db.session.add(
                            WorkshopAttendanceLog(
                                attendance_id=attendance.id,
                                previous_status=previous_status,
                                new_status=status,
                                change_reason=(
                                    reason
                                    or "Attendance status recorded."
                                ),
                                changed_by_id=current_user.id
                            )
                        )

                    attendance.status = status
                    attendance.attendance_date = attendance_date
                    attendance.time_in = time_in
                    attendance.notes = notes
                    attendance.recorded_by_id = current_user.id
                    attendance.updated_at = datetime.utcnow()

            db.session.commit()

            flash(
                f"Workshop {workshop_number} attendance saved successfully.",
                "success"
            )

        except ValueError as error:

            db.session.rollback()
            flash(str(error), "danger")

        except Exception:

            db.session.rollback()

            flash(
                "An error occurred while saving attendance. "
                "No changes were saved.",
                "danger"
            )

        return redirect(
            url_for(
                "main.workshop_attendance",
                workshop=workshop_number
            )
        )

    attendance_records = WorkshopAttendance.query.filter_by(
        workshop_number=workshop_number,
        is_archived=False
    ).all()

    attendance_by_candidate = {
        record.candidate_id: record
        for record in attendance_records
    }

    attendance_counts = {
        "present": sum(
            1 for record in attendance_records
            if record.status == "present"
        ),
        "late": sum(
            1 for record in attendance_records
            if record.status == "late"
        ),
        "absent": sum(
            1 for record in attendance_records
            if record.status == "absent"
        ),
        "excused": sum(
            1 for record in attendance_records
            if record.status == "excused"
        )
    }

    return render_template(
        "master_attendance.html",
        candidates=candidates,
        workshop_number=workshop_number,
        attendance_by_candidate=attendance_by_candidate,
        attendance_counts=attendance_counts,
        today=date.today(),
        can_edit=can_edit,
        assigned_workshops=(
            get_event_head_workshops()
            if role == "event_head"
            else [1, 2, 3, 4]
        )
    )


# ==========================================
# INTERNAL RESULTS DASHBOARD
# ==========================================

@main_bp.route("/master/results")
@login_required
def master_results():

    if not is_admin_or_master():
        abort(403)

    from app.scoring import calculate_all_results

    results = calculate_all_results()

    return render_template(
        "master_results.html",
        results=results
    )
