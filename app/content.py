
import os
import uuid

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    current_app,
)
from werkzeug.utils import secure_filename

from app import db
from app.models import Candidate
from app.permissions import roles_required


content_bp = Blueprint("content", __name__)

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

HEU_COLLEGES = [
    "College of Arts and Sciences",
    "College of Business and Accountancy",
    "College of Computer Science Engineering and Architecture",
    "College of Criminal Justice Education",
    "College of Nursing",
    "College of Teacher Education",
    "College of Tourism and Hospitality Management",
]

BEU_COLLEGES = [
    "Ben",
    "Jai",
    "Migz",
    "Myu",
    "Rafi",
    "Rech",
    "Scubi",
    "Sol",
]

COLLEGES_BY_UNIT = {
    "HEU": HEU_COLLEGES,
    "BEU": BEU_COLLEGES,
}


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def get_candidate_unit(college):
    if college in HEU_COLLEGES:
        return "HEU"

    if college in BEU_COLLEGES:
        return "BEU"

    return None


def save_candidate_photo(photo):
    if not photo or not photo.filename:
        return None

    if not allowed_file(photo.filename):
        raise ValueError(
            "Only PNG, JPG, JPEG, and WEBP photos are accepted."
        )

    extension = secure_filename(photo.filename).rsplit(".", 1)[1].lower()
    filename = f"{uuid.uuid4().hex}.{extension}"

    upload_folder = os.path.join(
        current_app.static_folder,
        "uploads",
        "candidates",
    )

    os.makedirs(upload_folder, exist_ok=True)

    photo.save(os.path.join(upload_folder, filename))

    return filename


def valid_candidate_details(name, college, division, educational_unit):
    if not name:
        return False, "Candidate name is required."

    if division not in {"Ambassador", "Ambassadress"}:
        return False, "Please select a valid candidate category."

    if educational_unit not in COLLEGES_BY_UNIT:
        return False, "Please select a valid educational unit."

    if college not in COLLEGES_BY_UNIT[educational_unit]:
        return False, (
            "The selected college does not belong to the selected "
            "educational unit."
        )

    return True, None


@content_bp.route("/candidates")
@roles_required("superadmin", "content_manager")
def candidates():
    selected_unit = request.args.get("unit", "ALL").upper()
    selected_division = request.args.get("division", "ALL")

    if selected_unit not in {"ALL", "HEU", "BEU"}:
        selected_unit = "ALL"

    if selected_division not in {
        "ALL",
        "Ambassador",
        "Ambassadress",
    }:
        selected_division = "ALL"

    candidate_query = Candidate.query.filter_by(is_archived=False)

    if selected_unit == "HEU":
        candidate_query = candidate_query.filter(
            Candidate.college.in_(HEU_COLLEGES)
        )
    elif selected_unit == "BEU":
        candidate_query = candidate_query.filter(
            Candidate.college.in_(BEU_COLLEGES)
        )

    if selected_division != "ALL":
        candidate_query = candidate_query.filter_by(
            division=selected_division
        )

    candidate_list = candidate_query.order_by(
        Candidate.division,
        Candidate.college,
        Candidate.full_name,
    ).all()

    candidate_unit_by_id = {
        candidate.id: get_candidate_unit(candidate.college)
        for candidate in candidate_list
    }

    return render_template(
        "candidates.html",
        candidates=candidate_list,
        candidate_unit_by_id=candidate_unit_by_id,
        selected_unit=selected_unit,
        selected_division=selected_division,
        heu_colleges=HEU_COLLEGES,
        beu_colleges=BEU_COLLEGES,
    )


@content_bp.route("/candidates/add", methods=["POST"])
@roles_required("superadmin", "content_manager")
def add_candidate():
    name = request.form.get("full_name", "").strip()
    college = request.form.get("college", "").strip()
    division = request.form.get("division", "").strip()
    educational_unit = request.form.get(
        "educational_unit", ""
    ).strip().upper()

    is_valid, error_message = valid_candidate_details(
        name,
        college,
        division,
        educational_unit,
    )

    if not is_valid:
        flash(error_message, "danger")
        return redirect(url_for("content.candidates"))

    try:
        filename = save_candidate_photo(request.files.get("photo"))
    except ValueError as error:
        flash(str(error), "danger")
        return redirect(url_for("content.candidates"))

    candidate = Candidate(
        full_name=name,
        college=college,
        division=division,
        candidate_number=request.form.get(
            "candidate_number", ""
        ).strip(),
        biography=request.form.get("biography", "").strip(),
        advocacy_title=request.form.get(
            "advocacy_title", ""
        ).strip(),
        photo_filename=filename,
    )

    db.session.add(candidate)
    db.session.commit()

    flash(
        f"{educational_unit} candidate profile added successfully.",
        "success",
    )

    return redirect(
        url_for("content.candidates", unit=educational_unit)
    )


@content_bp.route(
    "/candidates/<int:candidate_id>/edit",
    methods=["POST"],
)
@roles_required("superadmin", "content_manager")
def edit_candidate(candidate_id):
    candidate = db.session.get(Candidate, candidate_id)

    if not candidate or candidate.is_archived:
        flash("Candidate not found.", "danger")
        return redirect(url_for("content.candidates"))

    name = request.form.get(
        "full_name", candidate.full_name
    ).strip()

    college = request.form.get(
        "college", candidate.college
    ).strip()

    division = request.form.get(
        "division", candidate.division
    ).strip()

    educational_unit = request.form.get(
        "educational_unit",
        get_candidate_unit(candidate.college) or "",
    ).strip().upper()

    is_valid, error_message = valid_candidate_details(
        name,
        college,
        division,
        educational_unit,
    )

    if not is_valid:
        flash(error_message, "danger")
        return redirect(
            url_for(
                "content.candidates",
                unit=educational_unit
                if educational_unit in COLLEGES_BY_UNIT
                else "ALL",
            )
        )

    try:
        new_filename = save_candidate_photo(request.files.get("photo"))
    except ValueError as error:
        flash(str(error), "danger")
        return redirect(
            url_for(
                "content.candidates",
                unit=educational_unit,
            )
        )

    candidate.full_name = name
    candidate.college = college
    candidate.division = division
    candidate.candidate_number = request.form.get(
        "candidate_number", ""
    ).strip()
    candidate.biography = request.form.get(
        "biography", ""
    ).strip()
    candidate.advocacy_title = request.form.get(
        "advocacy_title", ""
    ).strip()

    if new_filename:
        candidate.photo_filename = new_filename

    db.session.commit()

    flash("Candidate profile updated successfully.", "success")

    return redirect(
        url_for("content.candidates", unit=educational_unit)
    )


@content_bp.route(
    "/candidates/<int:candidate_id>/publish",
    methods=["POST"],
)
@roles_required("superadmin", "content_manager")
def publish_candidate(candidate_id):
    candidate = db.session.get(Candidate, candidate_id)

    if candidate and not candidate.is_archived:
        candidate.is_published = not candidate.is_published
        db.session.commit()

        flash(
            "Candidate publication status updated.",
            "success",
        )

    return redirect(url_for("content.candidates"))


@content_bp.route(
    "/candidates/<int:candidate_id>/delete",
    methods=["POST"],
)
@roles_required("superadmin")
def delete_candidate(candidate_id):
    candidate = db.session.get(Candidate, candidate_id)

    if candidate:
        candidate.is_archived = True
        candidate.is_published = False

        db.session.commit()

        flash(
            "Candidate archived. The profile can be retained for record integrity.",
            "success",
        )

    return redirect(url_for("content.candidates"))
