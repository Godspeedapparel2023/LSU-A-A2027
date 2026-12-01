
import os

from flask import Flask, redirect, url_for, flash
from flask_login import LoginManager
from flask_mail import Mail
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy

from config import Config


# ==========================================
# EXTENSIONS
# ==========================================

db = SQLAlchemy()
login_manager = LoginManager()
mail = Mail()
migrate = Migrate()


# ==========================================
# APPLICATION FACTORY
# ==========================================

def create_app():

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)

    # Make role normalization available to every Jinja template.
    from app.permissions import normalize_role
    app.jinja_env.globals["normalize_role"] = normalize_role

    os.makedirs(app.instance_path, exist_ok=True)

    os.makedirs(
        os.path.join(app.static_folder, "uploads", "candidates"),
        exist_ok=True
    )

    db.init_app(app)

    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Please sign in to access this page."
    login_manager.login_message_category = "warning"

    mail.init_app(app)
    migrate.init_app(app, db)

    # ==========================================
    # IMPORT BLUEPRINTS
    # ==========================================

    from app.auth import auth_bp
    from app.admin import admin_bp
    from app.content import content_bp
    from app.main import main_bp
    from app.judge import judge_bp

    from app.configuration import configuration_bp
    from app.audit_views import audit_views_bp
    from app.results_publication import results_publication_bp
    from app.reports import reports_bp
    from app.account_management import account_management_bp
    from app.awards import awards_bp

    # Register administrative database models.
    from app import admin_models

    # ==========================================
    # REGISTER BLUEPRINTS
    # ==========================================

    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(content_bp, url_prefix="/content")
    app.register_blueprint(main_bp)
    app.register_blueprint(judge_bp)

    app.register_blueprint(configuration_bp)
    app.register_blueprint(audit_views_bp)
    app.register_blueprint(results_publication_bp)  
    app.register_blueprint(reports_bp)
    app.register_blueprint(account_management_bp)
    app.register_blueprint(awards_bp)

    # ==========================================
    # ERROR HANDLERS
    # ==========================================

    @app.errorhandler(413)
    def too_large(_error):
        flash(
            "Upload is too large. Please use an image within the configured size limit.",
            "danger"
        )
        return redirect(url_for("content.candidates"))

    # ==========================================
    # DATABASE INITIALIZATION
    # ==========================================

    with app.app_context():
        db.create_all()
        seed_initial_data()
        seed_scoring_configuration()

    return app


# ==========================================
# INITIAL ACCOUNTS AND COMPONENTS
# ==========================================

def seed_initial_data():

    from app.models import User, CompetitionComponent
    from werkzeug.security import generate_password_hash

    accounts = [
        ("SUPERADMIN_NAME", "SUPERADMIN_EMAIL", "SUPERADMIN_PASSWORD", "superadmin"),
        ("MASTER_NAME", "MASTER_EMAIL", "MASTER_PASSWORD", "master"),
        ("CONTENT_NAME", "CONTENT_EMAIL", "CONTENT_PASSWORD", "content_manager"),
    ]

    for name_key, email_key, password_key, role in accounts:

        email = os.getenv(email_key, "").strip().lower()
        password = os.getenv(password_key, "")

        if not email or not password:
            continue

        existing_user = User.query.filter_by(email=email).first()

        if not existing_user:
            db.session.add(
                User(
                    name=os.getenv(
                        name_key,
                        role.replace("_", " ").title()
                    ),
                    email=email,
                    password_hash=generate_password_hash(password),
                    role=role,
                    is_active=True
                )
            )

    components = [
        ("Workshop Session 1: Faith Formation - Lasallian Spirituality", "workshop"),
        ("Workshop Session 2: Leadership and Personal Development", "workshop"),
        ("Workshop Session 3: Culture, Community, and Environmental Stewardship", "workshop"),
        ("Workshop Session 4: Communication and Representation", "workshop"),
        ("Production Number", "final_night"),
        ("Professional Attire", "final_night"),
        ("Evening Gown and Suit", "final_night"),
        ("Preliminary Q&A", "final_night"),
        ("Final Q&A", "final_night"),
    ]

    component_aliases = {
        "Workshop 1 – Faith Formation":
            "Workshop Session 1: Faith Formation - Lasallian Spirituality",

        "Workshop 2 – Leadership and Personal Development":
            "Workshop Session 2: Leadership and Personal Development",

        "Workshop 3 – Culture, Community, and Environmental Stewardship":
            "Workshop Session 3: Culture, Community, and Environmental Stewardship",

        "Workshop 4 – Communication and Representation":
            "Workshop Session 4: Communication and Representation",
    }

    for old_name, new_name in component_aliases.items():

        old_component = CompetitionComponent.query.filter_by(
            name=old_name
        ).first()

        new_component = CompetitionComponent.query.filter_by(
            name=new_name
        ).first()

        if old_component and not new_component:
            old_component.name = new_name

    for name, group in components:

        existing = CompetitionComponent.query.filter_by(
            name=name
        ).first()

        if not existing:
            db.session.add(
                CompetitionComponent(
                    name=name,
                    group_name=group,
                    is_active=True
                )
            )
        # Existing components are intentionally left unchanged.
        # This preserves Super Admin edits and archived status.

    db.session.commit()


# ==========================================
# SCORING CONFIGURATION
# Based on the A&A 2026–2027 PDF
# ==========================================

def seed_scoring_configuration():

    from app.models import (
        CompetitionComponent,
        ComponentWeight,
        QualifyingGroupWeight,
        QualifyingActivity,
        ScoringCriterion
    )

    # ==========================================
    # TOP 3 QUALIFYING GROUP WEIGHTS
    # Create defaults only; preserve admin edits.
    # ==========================================

    group_weights = {
        "mcc": 30.0,
        "main": 30.0,
        "final_night": 40.0,
    }

    for group_name, weight in group_weights.items():
        existing = QualifyingGroupWeight.query.filter_by(
            group_name=group_name
        ).first()

        if not existing:
            db.session.add(
                QualifyingGroupWeight(
                    group_name=group_name,
                    weight_percent=weight
                )
            )

    # ==========================================
    # MCC-COLLABORATED ACTIVITIES
    # ==========================================

    mcc_activities = [
        ("mcc", "Project Aspire", 35.0, "single", 1),
        ("mcc", "Lakbay: Career and Guidance Caravan", 35.0, "single", 2),
        ("mcc", "College Promotional Video", 30.0, "single", 3),
    ]

    # ==========================================
    # MCC MAIN ACTIVITIES
    # ==========================================

    main_activities = [
        ("main", "Workshop 1 – Faith Formation", 10.0, "session", 1),
        ("main", "Workshop 2 – Leadership and Personal Development", 10.0, "session", 2),
        ("main", "Workshop 3 – Culture, Community, and Environmental Stewardship", 10.0, "session", 3),
        ("main", "Workshop 4 – Communication and Representation", 10.0, "session", 4),
        ("main", "Talent Night", 15.0, "single", 5),
        ("main", "Advocacy Campaign", 45.0, "single", 6),
    ]

    # ==========================================
    # RENAME TALENT EXPOSURE
    # Preserve the existing activity record and
    # its linked scores.
    # ==========================================

    old_talent = QualifyingActivity.query.filter_by(
        group_name="main",
        name="Talent Exposure"
    ).first()

    new_talent = QualifyingActivity.query.filter_by(
        group_name="main",
        name="Talent Night"
    ).first()

    if old_talent and not new_talent:
        old_talent.name = "Talent Night"
    elif old_talent and new_talent:
        print(
            "WARNING: Both Talent Exposure and Talent Night exist. "
            "Neither record was automatically deactivated or deleted."
        )

    # ==========================================
    # CREATE MISSING ACTIVITIES ONLY
    # Preserve existing weights, types, order,
    # and activation status.
    # ==========================================

    activities = mcc_activities + main_activities

    for group_name, name, weight, activity_type, order in activities:
        existing = QualifyingActivity.query.filter_by(
            group_name=group_name,
            name=name
        ).first()

        if not existing:
            db.session.add(
                QualifyingActivity(
                    group_name=group_name,
                    name=name,
                    weight_percent=weight,
                    activity_type=activity_type,
                    sort_order=order,
                    is_active=True
                )
            )

    # ==========================================
    # FINAL NIGHT COMPONENT WEIGHTS
    # Create defaults only.
    # ==========================================

    final_night_weights = {
        "Production Number": 15.0,
        "Professional Attire": 15.0,
        "Evening Gown and Suit": 25.0,
        "Preliminary Q&A": 45.0,
    }

    for component_name, weight in final_night_weights.items():
        component = CompetitionComponent.query.filter_by(
            name=component_name
        ).first()

        if not component:
            continue

        existing = ComponentWeight.query.filter_by(
            component_id=component.id
        ).first()

        if not existing:
            db.session.add(
                ComponentWeight(
                    component_id=component.id,
                    weight_percent=weight
                )
            )

    # ==========================================
    # WORKSHOP JUDGING CRITERIA
    # Create missing criteria only.
    # ==========================================

    workshop_rubrics = {
        "Workshop Session 1: Faith Formation - Lasallian Spirituality": [
            (
                "Engagement and Reflection",
                "Demonstrates sincerity and depth in reflecting on personal faith, relationship with God, and the application of spiritual values in daily life.",
                35
            ),
            (
                "Understanding and Application of Lasallian Values",
                "Shows understanding of the life and works of St. John Baptist de La Salle and the Lasallian values of Faith, Service, and Communion in Mission.",
                25
            ),
            (
                "Punctuality",
                "Evaluates punctuality during spiritual formation sessions or activities.",
                15
            ),
            (
                "Faith in Action & Service Commitment",
                "Presents meaningful and realistic ways to live out Lasallian values through volunteerism, community involvement, and service to others.",
                25
            ),
        ],
        "Workshop Session 2: Leadership and Personal Development": [
            (
                "Self-Awareness and Personal Development",
                "Assesses the candidate’s understanding of personal strengths, weaknesses, values, and areas of growth.",
                35
            ),
            (
                "Leadership, Integrity, and Accountability",
                "Evaluates responsible leadership, ethical decision-making, honesty, and accountability.",
                25
            ),
            (
                "Advocacy Relevance and Feasibility",
                "Assesses the realistic, meaningful, practicality, and alignment of the proposed advocacy with the event’s purpose.",
                30
            ),
            (
                "Participation and Engagement",
                "Active engagement during presentations and activities.",
                10
            ),
        ],
        "Workshop Session 3: Culture, Community, and Environmental Stewardship": [
            (
                "Participation, Collaboration, and Reflection",
                "Evaluates active participation, teamwork, respect for others, and personal reflection.",
                40
            ),
            (
                "Cultural Appreciation and Sensitivity",
                "Evaluates appreciation of cultural heritage, respect for diversity, and cultural awareness.",
                20
            ),
            (
                "Environmental Awareness and Stewardship",
                "Demonstrates awareness of environmental issues, understands individual and collective responsibility in protecting the environment, and proposes realistic and sustainable environmental actions during sessions.",
                25
            ),
            (
                "Professionalism & Lasallian Conduct",
                "Reflects the candidate’s respect, discipline, preparedness, attitude, and embodiment of Lasallian values during the workshop.",
                15
            ),
        ],
        "Workshop Session 4: Communication and Representation": [
            (
                "Attendance & Punctuality",
                "Evaluates the candidate’s consistency in attending all pasarela, modeling, and Q&A sessions on time and completing required workshop days.",
                20
            ),
            (
                "Pasarela Performance & Modeling Skills",
                "Assesses posture, walk clarity, pacing, confidence, turns, stance, and overall runway presence developed throughout the workshop.",
                25
            ),
            (
                "Q&A Skill Development",
                "Measures improvement in communication, clarity of thought, confidence when answering, ability to organize ideas, and responsiveness under pressure.",
                25
            ),
            (
                "Engagement & Responsiveness to Coaching",
                "Examines how actively the candidate participates, follows instructions, applies feedback, and collaborates during drills and activities.",
                20
            ),
            (
                "Professionalism & Lasallian Conduct",
                "Reflects the candidate’s respect, discipline, preparedness, attitude, and embodiment of Lasallian values during the workshop.",
                10
            ),
        ],
    }

    for component_name, criteria_list in workshop_rubrics.items():
        component = CompetitionComponent.query.filter_by(
            name=component_name
        ).first()

        if not component:
            continue

        for order, (criterion_name, description, points) in enumerate(
            criteria_list,
            start=1
        ):
            criterion = ScoringCriterion.query.filter_by(
                component_id=component.id,
                name=criterion_name
            ).first()

            if not criterion:
                db.session.add(
                    ScoringCriterion(
                        component_id=component.id,
                        name=criterion_name,
                        description=description,
                        weight_percent=float(points),
                        max_score=float(points),
                        sort_order=order,
                        is_active=True
                    )
                )


    # ==========================================
    # FINAL NIGHT JUDGING RUBRICS
    # Create missing criteria only.
    # ==========================================

    final_night_rubrics = {
        "Production Number": [
            ("Energy and Enthusiasm", 10),
            ("Performance and Stage Presence", 40),
            ("Confidence and Poise", 30),
            ("Overall Impact", 20),
        ],
        "Professional Attire": [
            ("Adherence to Dress Code", 10),
            ("Presentation and Grooming", 30),
            ("Confidence and Poise", 40),
            ("Overall Impact", 20),
        ],
        "Evening Gown and Suit": [
            ("Elegance and Sophistication", 40),
            ("Incorporation of College Identity", 20),
            ("Creativity and Originality", 30),
            ("Overall Impact", 10),
        ],
        "Preliminary Q&A": [
            ("Content of Answer", 40),
            ("Clarity and Coherence", 30),
            ("Confidence and Presence", 20),
            ("Time Management", 10),
        ],
        "Final Q&A": [
            ("Depth and Substance of Answer", 40),
            ("Impact and Delivery", 30),
            ("Ambassadorship Quality", 30),
        ],
    }

    for component_name, criteria_list in final_night_rubrics.items():
        component = CompetitionComponent.query.filter_by(
            name=component_name
        ).first()

        if not component:
            continue

        for order, (criterion_name, points) in enumerate(
            criteria_list, start=1
        ):
            criterion = ScoringCriterion.query.filter_by(
                component_id=component.id,
                name=criterion_name
            ).first()

            if not criterion:
                db.session.add(
                    ScoringCriterion(
                        component_id=component.id,
                        name=criterion_name,
                        description=criterion_name,
                        weight_percent=float(points),
                        max_score=float(points),
                        sort_order=order,
                        is_active=True
                    )
                )


    # ==========================================
    # FINAL Q&A
    # Configured separately.
    # ==========================================

    db.session.commit()
