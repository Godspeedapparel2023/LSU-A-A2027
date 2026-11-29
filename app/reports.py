
from flask import Blueprint, render_template

from app.permissions import roles_required
from app.models import (
    Candidate,
    WorkshopAttendance,
    ScoreSubmission,
)


reports_bp = Blueprint("reports", __name__)


@reports_bp.route("/admin/reports")
@roles_required("superadmin", "master")
def system_reports():

    # ==========================================
    # CANDIDATE REPORT
    # ==========================================

    active_candidates = Candidate.query.filter_by(
        is_archived=False
    ).all()

    candidate_report = {
        "total": len(active_candidates),
        "ambassador": sum(
            1 for candidate in active_candidates
            if candidate.division == "Ambassador"
        ),
        "ambassadress": sum(
            1 for candidate in active_candidates
            if candidate.division == "Ambassadress"
        ),
        "by_college": {}
    }

    for candidate in active_candidates:

        college = candidate.college or "Unspecified"

        candidate_report["by_college"][college] = (
            candidate_report["by_college"].get(college, 0) + 1
        )

    # ==========================================
    # WORKSHOP ATTENDANCE REPORT
    # ==========================================

    attendance_report = {
        "total": 0,
        "present": 0,
        "late": 0,
        "absent": 0,
        "excused": 0,
        "by_workshop": {}
    }

    attendance_records = WorkshopAttendance.query.filter_by(
        is_archived=False
    ).all()

    for record in attendance_records:

        attendance_report["total"] += 1

        if record.status in attendance_report:
            attendance_report[record.status] += 1

        workshop_key = f"Workshop {record.workshop_number}"

        if workshop_key not in attendance_report["by_workshop"]:
            attendance_report["by_workshop"][workshop_key] = {
                "present": 0,
                "late": 0,
                "absent": 0,
                "excused": 0,
                "total": 0
            }

        workshop = attendance_report["by_workshop"][workshop_key]

        workshop["total"] += 1

        if record.status in workshop:
            workshop[record.status] += 1

    # ==========================================
    # JUDGING SUBMISSION REPORT
    # ==========================================

    submission_report = {
        "total": ScoreSubmission.query.count(),
        "submitted": ScoreSubmission.query.filter_by(
            status="submitted"
        ).count(),
        "draft": ScoreSubmission.query.filter_by(
            status="draft"
        ).count(),
    }

    # ==========================================
    # RENDER REPORTS
    # ==========================================

    return render_template(
        "system_reports.html",
        candidate_report=candidate_report,
        attendance_report=attendance_report,
        submission_report=submission_report
    )
