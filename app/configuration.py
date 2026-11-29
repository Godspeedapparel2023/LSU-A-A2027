
from flask import Blueprint, render_template, request, redirect, url_for, flash

from app import db
from app.models import User
from app.admin_models import PageantSetting
from app.permissions import roles_required
from app.audit import record_audit


configuration_bp = Blueprint("configuration", __name__)


# ==========================================
# PAGEANT SETTINGS
# ==========================================

SETTING_FIELDS = {
    "pageant_title": {
        "label": "Pageant Title",
        "description": "Official pageant name.",
        "default": "Ambassador and Ambassadress 2027"
    },
    "academic_year": {
        "label": "Academic Year",
        "description": "Academic year of the pageant.",
        "default": "2026–2027"
    },
    "university_name": {
        "label": "University Name",
        "description": "Official university name.",
        "default": "La Salle University"
    },
    "organizer_name": {
        "label": "Organizing Committee",
        "description": "Name of the organizing body.",
        "default": "A&A 2027 Organizing Committee"
    },
    "event_date": {
        "label": "Event Date",
        "description": "Official date of the pageant.",
        "default": ""
    },
    "event_venue": {
        "label": "Event Venue",
        "description": "Official pageant venue.",
        "default": ""
    },
    "pageant_tagline": {
        "label": "Pageant Tagline",
        "description": "Official pageant tagline.",
        "default": ""
    },
    "event_description": {
        "label": "Event Description",
        "description": "Public description of the pageant.",
        "default": ""
    },
    "contact_email": {
        "label": "Contact Email",
        "description": "Official public contact email.",
        "default": ""
    },
    "contact_information": {
        "label": "Contact Information",
        "description": "Additional public contact details.",
        "default": ""
    },
    "website_footer": {
        "label": "Website Footer",
        "description": "Text displayed in the website footer.",
        "default": "La Salle University | A&A 2027"
    }
}


# ==========================================
# CONFIGURATION DASHBOARD
# ==========================================

@configuration_bp.route("/admin/configuration")
@roles_required("superadmin")
def pageant_configuration():

    settings = PageantSetting.query.all()

    setting_lookup = {
        setting.setting_key: setting
        for setting in settings
    }

    return render_template(
        "pageant_configuration.html",
        fields=SETTING_FIELDS,
        setting_lookup=setting_lookup
    )


# ==========================================
# SAVE PAGEANT CONFIGURATION
# ==========================================

@configuration_bp.route(
    "/admin/configuration/save",
    methods=["POST"]
)
@roles_required("superadmin")
def save_pageant_configuration():

    changes = []

    try:

        for key, field in SETTING_FIELDS.items():

            submitted_value = request.form.get(
                key,
                ""
            ).strip()

            setting = PageantSetting.query.filter_by(
                setting_key=key
            ).first()

            if setting:

                old_value = setting.setting_value or ""

                if old_value != submitted_value:

                    changes.append({
                        "key": key,
                        "old": old_value,
                        "new": submitted_value
                    })

                    setting.setting_value = submitted_value
                    setting.description = field["description"]
                    setting.updated_by_id = None

            else:

                setting = PageantSetting(
                    setting_key=key,
                    setting_value=submitted_value,
                    description=field["description"]
                )

                db.session.add(setting)

                changes.append({
                    "key": key,
                    "old": None,
                    "new": submitted_value
                })

        if changes:

            from flask_login import current_user

            for change in changes:

                record_audit(
                    action="UPDATE",
                    module="Pageant Configuration",
                    entity_type="PageantSetting",
                    entity_id=change["key"],
                    description=(
                        f"Updated pageant setting: "
                        f"{SETTING_FIELDS[change['key']]['label']}."
                    ),
                    previous_value=change["old"],
                    new_value=change["new"]
                )

                setting = PageantSetting.query.filter_by(
                    setting_key=change["key"]
                ).first()

                if setting:
                    setting.updated_by_id = current_user.id

        db.session.commit()

        if changes:
            flash(
                "Pageant configuration saved successfully.",
                "success"
            )
        else:
            flash(
                "No configuration changes were detected.",
                "info"
            )

    except Exception:

        db.session.rollback()

        flash(
            "Unable to save pageant configuration. No changes were saved.",
            "danger"
        )

    return redirect(
        url_for("configuration.pageant_configuration")
    )
