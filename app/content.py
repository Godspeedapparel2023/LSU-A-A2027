import os, uuid
from flask import Blueprint, render_template, request, redirect, url_for, flash, current_app
from werkzeug.utils import secure_filename
from app import db
from app.models import Candidate
from app.permissions import roles_required

content_bp = Blueprint("content", __name__)
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

@content_bp.route("/candidates")
@roles_required("superadmin", "content_manager")
def candidates():
    candidates = Candidate.query.filter_by(is_archived=False).order_by(Candidate.division, Candidate.college, Candidate.full_name).all()
    return render_template("candidates.html", candidates=candidates)

@content_bp.route("/candidates/add", methods=["POST"])
@roles_required("superadmin", "content_manager")
def add_candidate():
    name = request.form.get("full_name", "").strip()
    college = request.form.get("college", "").strip()
    division = request.form.get("division", "")
    if not name or not college or division not in {"Ambassador", "Ambassadress"}:
        flash("Complete the candidate name, college, and division.", "danger")
        return redirect(url_for("content.candidates"))
    photo = request.files.get("photo")
    filename = None
    if photo and photo.filename:
        if not allowed_file(photo.filename):
            flash("Only PNG, JPG, JPEG, and WEBP photos are accepted.", "danger")
            return redirect(url_for("content.candidates"))
        ext = secure_filename(photo.filename).rsplit(".", 1)[1].lower()
        filename = f"{uuid.uuid4().hex}.{ext}"
        photo.save(os.path.join(current_app.static_folder, "uploads", "candidates", filename))
    candidate = Candidate(
        full_name=name, college=college, division=division,
        candidate_number=request.form.get("candidate_number", "").strip(),
        biography=request.form.get("biography", "").strip(),
        advocacy_title=request.form.get("advocacy_title", "").strip(),
        photo_filename=filename,
    )
    db.session.add(candidate)
    db.session.commit()
    flash("Candidate profile added.", "success")
    return redirect(url_for("content.candidates"))

@content_bp.route("/candidates/<int:candidate_id>/edit", methods=["POST"])
@roles_required("superadmin", "content_manager")
def edit_candidate(candidate_id):
    candidate = db.session.get(Candidate, candidate_id)
    if not candidate or candidate.is_archived:
        flash("Candidate not found.", "danger")
        return redirect(url_for("content.candidates"))
    candidate.full_name = request.form.get("full_name", candidate.full_name).strip()
    candidate.college = request.form.get("college", candidate.college).strip()
    candidate.division = request.form.get("division", candidate.division)
    candidate.candidate_number = request.form.get("candidate_number", "").strip()
    candidate.biography = request.form.get("biography", "").strip()
    candidate.advocacy_title = request.form.get("advocacy_title", "").strip()
    photo = request.files.get("photo")
    if photo and photo.filename:
        if not allowed_file(photo.filename):
            flash("Only PNG, JPG, JPEG, and WEBP photos are accepted.", "danger")
            return redirect(url_for("content.candidates"))
        ext = secure_filename(photo.filename).rsplit(".", 1)[1].lower()
        filename = f"{uuid.uuid4().hex}.{ext}"
        photo.save(os.path.join(current_app.static_folder, "uploads", "candidates", filename))
        candidate.photo_filename = filename
    db.session.commit()
    flash("Candidate profile updated.", "success")
    return redirect(url_for("content.candidates"))

@content_bp.route("/candidates/<int:candidate_id>/publish", methods=["POST"])
@roles_required("superadmin", "content_manager")
def publish_candidate(candidate_id):
    candidate = db.session.get(Candidate, candidate_id)
    if candidate:
        candidate.is_published = not candidate.is_published
        db.session.commit()
        flash("Candidate publication status updated.", "success")
    return redirect(url_for("content.candidates"))

@content_bp.route("/candidates/<int:candidate_id>/delete", methods=["POST"])
@roles_required("superadmin")
def delete_candidate(candidate_id):
    candidate = db.session.get(Candidate, candidate_id)
    if candidate:
        candidate.is_archived = True
        candidate.is_published = False
        db.session.commit()
        flash("Candidate archived. The profile can be retained for record integrity.", "success")
    return redirect(url_for("content.candidates"))
