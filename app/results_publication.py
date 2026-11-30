
import json

from datetime import datetime

from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    flash,
)

from flask_login import current_user

from app import db
from app.permissions import roles_required
from app.admin_models import PageantSetting, ResultsPublication
from app.audit import record_audit
from app.scoring import calculate_all_results


results_publication_bp = Blueprint(
    "results_publication",
    __name__
)


DIVISIONS = [
    "Ambassador",
    "Ambassadress",
]


# =========================================================
# SNAPSHOT HELPERS
# =========================================================

def get_snapshot_setting_key(division):
    return f"results_snapshot_{division.lower()}"


def get_snapshot(division):

    setting = PageantSetting.query.filter_by(
        setting_key=get_snapshot_setting_key(division)
    ).first()

    if not setting or not setting.setting_value:
        return None

    try:
        return json.loads(setting.setting_value)

    except (ValueError, TypeError, json.JSONDecodeError):
        return None


def save_snapshot(division, snapshot):

    key = get_snapshot_setting_key(division)

    setting = PageantSetting.query.filter_by(
        setting_key=key
    ).first()

    serialized = json.dumps(
        snapshot,
        ensure_ascii=False,
        default=str
    )

    if setting:
        setting.setting_value = serialized
        setting.updated_by_id = current_user.id

    else:
        setting = PageantSetting(
            setting_key=key,
            setting_value=serialized,
            description=(
                f"Approved official results snapshot for {division}."
            ),
            updated_by_id=current_user.id
        )

        db.session.add(setting)


# =========================================================
# PUBLICATION RECORD HELPERS
# =========================================================

def get_publication_record(division):

    record = ResultsPublication.query.filter_by(
        division=division
    ).first()

    if not record:
        record = ResultsPublication(
            division=division,
            status="unpublished"
        )

        db.session.add(record)
        db.session.flush()

    return record


def serialize_division_results(result):

    candidates = []

    for item in result["candidates"]:

        candidate = item["candidate"]

        candidates.append({
            "candidate_id": candidate.id,
            "candidate_name": candidate.full_name,
            "college": candidate.college,
            "qualifying_complete": item["qualifying_complete"],
            "qualifying_score": item["qualifying_score"],
            "qualifying_reason": item["qualifying_reason"],
            "is_top_three": item["is_top_three"],
            "final_qa_complete": item["final_qa_complete"],
            "final_qa_score": item["final_qa_score"],
            "final_qa_reason": item["final_qa_reason"],
            "final_score": item["final_score"],
            "final_rank": item["final_rank"],
        })

    return {
        "division": result["division"],
        "generated_at": datetime.utcnow().isoformat(),
        "tie_pending": result["tie_pending"],
        "tie_resolved": result["tie_resolved"],
        "tie_message": result["tie_message"],
        "tie_candidates": [
            {
                "candidate_id": item["candidate"].id,
                "candidate_name": item["candidate"].full_name,
                "college": item["candidate"].college,
                "qualifying_score": item["qualifying_score"],
            }
            for item in result["tie_candidates"]
        ],
        "candidates": candidates,
        "final_rankings": [
            {
                "candidate_id": item["candidate"].id,
                "candidate_name": item["candidate"].full_name,
                "college": item["candidate"].college,
                "qualifying_score": item["qualifying_score"],
                "final_qa_score": item["final_qa_score"],
                "final_score": item["final_score"],
                "final_rank": item["final_rank"],
            }
            for item in result["final_rankings"]
        ],
    }


def validate_results_for_approval(result):

    if result["tie_pending"]:
        return False, (
            "An unresolved tie exists for the third qualifying position. "
            "The Organizing Committee must record its decision first."
        )

    candidates = result["candidates"]

    incomplete = [
        item for item in candidates
        if not item["qualifying_complete"]
    ]

    if incomplete:
        return False, (
            f"{len(incomplete)} candidate(s) have incomplete qualifying "
            "scores. Complete all required scores before approval."
        )

    if len(result["top_three"]) != 3:
        return False, (
            "The division does not have exactly three confirmed Top 3 candidates."
        )

    incomplete_final_qa = [
        item for item in result["top_three"]
        if not item["final_qa_complete"]
    ]

    if incomplete_final_qa:
        return False, (
            "One or more Top 3 candidates have incomplete Final Q&A scores."
        )

    if len(result["final_rankings"]) != 3:
        return False, (
            "Final rankings are incomplete. All three Top 3 candidates "
            "must have valid final scores."
        )

    return True, None


# =========================================================
# RESULTS AND PUBLICATION DASHBOARD
# =========================================================

@results_publication_bp.route("/admin/results-publication")
@roles_required("superadmin", "master")
def results_publication_dashboard():

    calculated_results = calculate_all_results()

    divisions = {}

    for division in DIVISIONS:

        result = calculated_results[division]

        publication = get_publication_record(division)

        snapshot = get_snapshot(division)

        if publication.status == "published":
            displayed_results = snapshot
        elif publication.status == "approved":
            displayed_results = snapshot
        else:
            displayed_results = serialize_division_results(result)

        valid, reason = validate_results_for_approval(result)

        divisions[division] = {
            "result": result,
            "publication": publication,
            "snapshot": snapshot,
            "displayed_results": displayed_results,
            "can_approve": valid,
            "approval_block_reason": reason,
        }

    db.session.commit()

    return render_template(
        "results_publication.html",
        divisions=divisions
    )


# =========================================================
# APPROVE RESULTS
# =========================================================

@results_publication_bp.route(
    "/admin/results-publication/<division>/approve",
    methods=["POST"]
)
@roles_required("superadmin")
def approve_results(division):

    if division not in DIVISIONS:
        flash("Invalid pageant division.", "danger")
        return redirect(
            url_for("results_publication.results_publication_dashboard")
        )

    result = calculate_all_results()[division]

    valid, reason = validate_results_for_approval(result)

    if not valid:
        flash(reason, "danger")

        return redirect(
            url_for("results_publication.results_publication_dashboard")
        )

    publication = get_publication_record(division)

    if publication.status == "published":
        flash(
            "Published results must be unpublished before a new approval.",
            "warning"
        )

        return redirect(
            url_for("results_publication.results_publication_dashboard")
        )

    snapshot = serialize_division_results(result)

    previous_status = publication.status

    save_snapshot(division, snapshot)

    publication.status = "approved"
    publication.approved_by_id = current_user.id
    publication.approved_at = datetime.utcnow()
    publication.notes = (
        f"Results approved for {division}."
    )

    record_audit(
        action="APPROVE",
        module="Results and Publication",
        entity_type="ResultsPublication",
        entity_id=division,
        description=(
            f"Super Administrator approved the official "
            f"{division} results."
        ),
        previous_value={
            "status": previous_status
        },
        new_value={
            "status": "approved",
            "snapshot_generated_at": snapshot["generated_at"]
        }
    )

    db.session.commit()

    flash(
        f"{division} results approved successfully. "
        "They are not yet publicly visible.",
        "success"
    )

    return redirect(
        url_for("results_publication.results_publication_dashboard")
    )


# =========================================================
# PUBLISH RESULTS
# =========================================================

@results_publication_bp.route(
    "/admin/results-publication/<division>/publish",
    methods=["POST"]
)
@roles_required("superadmin")
def publish_results(division):

    if division not in DIVISIONS:
        flash("Invalid pageant division.", "danger")
        return redirect(
            url_for("results_publication.results_publication_dashboard")
        )

    publication = get_publication_record(division)

    if publication.status != "approved":
        flash(
            "Only approved results can be published.",
            "danger"
        )

        return redirect(
            url_for("results_publication.results_publication_dashboard")
        )

    snapshot = get_snapshot(division)

    if not snapshot or len(snapshot.get("final_rankings", [])) != 3:
        flash(
            "The approved results snapshot is missing or incomplete.",
            "danger"
        )

        return redirect(
            url_for("results_publication.results_publication_dashboard")
        )

    previous_status = publication.status

    publication.status = "published"
    publication.published_by_id = current_user.id
    publication.published_at = datetime.utcnow()

    record_audit(
        action="PUBLISH",
        module="Results and Publication",
        entity_type="ResultsPublication",
        entity_id=division,
        description=(
            f"Official {division} results were published."
        ),
        previous_value={
            "status": previous_status
        },
        new_value={
            "status": "published",
            "published_at": publication.published_at.isoformat()
        }
    )

    db.session.commit()

    flash(
        f"Official {division} results have been published.",
        "success"
    )

    return redirect(
        url_for("results_publication.results_publication_dashboard")
    )


# =========================================================
# UNPUBLISH RESULTS
# =========================================================

@results_publication_bp.route(
    "/admin/results-publication/<division>/unpublish",
    methods=["POST"]
)
@roles_required("superadmin")
def unpublish_results(division):

    if division not in DIVISIONS:
        flash("Invalid pageant division.", "danger")
        return redirect(
            url_for("results_publication.results_publication_dashboard")
        )

    publication = get_publication_record(division)

    if publication.status != "published":
        flash(
            "This division does not currently have published results.",
            "warning"
        )

        return redirect(
            url_for("results_publication.results_publication_dashboard")
        )

    previous_status = publication.status

    publication.status = "approved"
    publication.unpublished_by_id = current_user.id
    publication.unpublished_at = datetime.utcnow()

    record_audit(
        action="UNPUBLISH",
        module="Results and Publication",
        entity_type="ResultsPublication",
        entity_id=division,
        description=(
            f"Official {division} results were unpublished."
        ),
        previous_value={
            "status": previous_status
        },
        new_value={
            "status": "approved",
            "unpublished_at": publication.unpublished_at.isoformat()
        }
    )

    db.session.commit()

    flash(
        f"{division} results are no longer publicly published. "
        "The approved snapshot has been retained.",
        "success"
    )

    return redirect(
        url_for("results_publication.results_publication_dashboard")
    )

# =========================================================
# PUBLIC OFFICIAL RESULTS
# =========================================================

@results_publication_bp.route("/results")
def public_results():

    published_divisions = {}

    for division in DIVISIONS:

        publication = ResultsPublication.query.filter_by(
            division=division
        ).first()

        if not publication or publication.status != "published":
            continue

        snapshot = get_snapshot(division)

        if not snapshot:
            continue

        published_divisions[division] = snapshot

    return render_template(
        "public_results.html",
        divisions=published_divisions
    )
