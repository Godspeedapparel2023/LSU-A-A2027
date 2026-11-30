from sqlalchemy import create_engine, text
from dotenv import dotenv_values
from datetime import datetime
from pathlib import Path
import json
import sys

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

config = dotenv_values(".env")
database_url = config.get("DATABASE_URL")

if not database_url:
    raise SystemExit("ERROR: DATABASE_URL is missing.")

local_db_path = Path("instance/aa2027.db")
backup_path = Path("neon_backup_before_migration.json")

if not local_db_path.exists():
    raise SystemExit("ERROR: Local SQLite database not found.")

if not backup_path.exists():
    raise SystemExit("ERROR: Neon backup file not found.")

with backup_path.open("r", encoding="utf-8") as file:
    backup = json.load(file)

backup_count = sum(len(rows) for rows in backup.values())

if len(backup) != 18 or backup_count != 45:
    raise SystemExit("ERROR: Neon backup validation failed.")

# --------------------------------------------------
# DATABASE CONNECTIONS
# --------------------------------------------------

local_engine = create_engine("sqlite:///instance/aa2027.db")
neon_engine = create_engine(database_url)

def parse_datetime(value):
    if isinstance(value, datetime):
        return value
    if value is None:
        return None
    return datetime.fromisoformat(str(value))

judge_emails = {
    "br.emmanuel.gerardofsc@lsu.edu.ph",
    "deaneust'l.lopez@lsu.edu.ph",
    "jean.potestas@lsu.edu.ph",
}

inserted_users = []
inserted_assignments = []

try:
    # --------------------------------------------------
    # READ LOCAL DATA
    # --------------------------------------------------

    with local_engine.connect() as local:
        local_users = local.execute(text("""
            SELECT id, name, email, password_hash,
                   role, is_active, created_at
            FROM "user"
            WHERE role = 'judge'
            ORDER BY id
        """)).mappings().all()

        if len(local_users) != 3:
            raise RuntimeError(
                f"Expected 3 local judges, found {len(local_users)}."
            )

        source_by_email = {
            row["email"].strip().lower(): row
            for row in local_users
        }

        if set(source_by_email) != judge_emails:
            raise RuntimeError(
                "Local judge accounts do not match the approved list."
            )

        local_assignments = local.execute(text("""
            SELECT
                ja.id,
                u.email,
                cc.name AS component_name,
                ja.assigned_at
            FROM judge_assignment ja
            JOIN "user" u ON u.id = ja.judge_id
            JOIN competition_component cc
                ON cc.id = ja.component_id
            WHERE u.role = 'judge'
            ORDER BY ja.id
        """)).mappings().all()

        if len(local_assignments) != 3:
            raise RuntimeError(
                "Expected exactly 3 local judge assignments."
            )

        for assignment in local_assignments:
            if assignment["email"].strip().lower() not in judge_emails:
                raise RuntimeError("Unexpected assignment account.")

    # --------------------------------------------------
    # ONE TRANSACTION FOR ALL NEON CHANGES
    # --------------------------------------------------

    with neon_engine.begin() as neon:

        print("Checking existing Neon accounts...")

        neon_users = neon.execute(text("""
            SELECT id, email, role
            FROM "user"
        """)).mappings().all()

        neon_by_email = {
            row["email"].strip().lower(): row
            for row in neon_users
        }

        # Verify the three existing accounts are present.
        required_existing = {
            "jurielyn.amistad@lsu.edu.ph",
            "jurielynr.amistad@lsu.edu.ph",
            "denisejullianne.ebarle@lsu.edu.ph",
        }

        missing_existing = required_existing - set(neon_by_email)

        if missing_existing:
            raise RuntimeError(
                "An expected existing Neon account is missing."
            )

        # Do not overwrite or duplicate any judge account.
        conflicts = judge_emails.intersection(neon_by_email)

        if conflicts:
            raise RuntimeError(
                "One or more judge accounts already exist in Neon. "
                "No changes made."
            )

        # Verify destination components by exact name.
        neon_components = neon.execute(text("""
            SELECT id, name
            FROM competition_component
        """)).mappings().all()

        component_map = {
            row["name"]: row["id"]
            for row in neon_components
        }

        # Add judges without specifying IDs.
        # PostgreSQL generates new IDs automatically.
        user_id_map = {}

        print("Adding the three judge accounts...")

        for user in local_users:
            email = user["email"].strip().lower()

            result = neon.execute(text("""
                INSERT INTO "user" (
                    name,
                    email,
                    password_hash,
                    role,
                    is_active,
                    created_at
                )
                VALUES (
                    :name,
                    :email,
                    :password_hash,
                    :role,
                    :is_active,
                    :created_at
                )
                RETURNING id
            """), {
                "name": user["name"],
                "email": email,
                "password_hash": user["password_hash"],
                "role": user["role"],
                "is_active": bool(user["is_active"]),
                "created_at": parse_datetime(user["created_at"]),
            })

            new_id = result.scalar_one()
            user_id_map[user["id"]] = new_id

            inserted_users.append(email)

            print(f"  Added judge: {email} (Neon ID {new_id})")

        # Transfer assignments using new user IDs.
        print("Transferring judge assignments...")

        for assignment in local_assignments:
            email = assignment["email"].strip().lower()
            component_name = assignment["component_name"]

            if component_name not in component_map:
                raise RuntimeError(
                    f"Neon component not found: {component_name}"
                )

            source_user = source_by_email[email]
            new_judge_id = user_id_map[source_user["id"]]
            new_component_id = component_map[component_name]

            existing_assignment = neon.execute(text("""
                SELECT id
                FROM judge_assignment
                WHERE judge_id = :judge_id
                  AND component_id = :component_id
            """), {
                "judge_id": new_judge_id,
                "component_id": new_component_id,
            }).first()

            if existing_assignment:
                raise RuntimeError(
                    f"Duplicate assignment detected for {email}."
                )

            neon.execute(text("""
                INSERT INTO judge_assignment (
                    judge_id,
                    component_id,
                    assigned_at
                )
                VALUES (
                    :judge_id,
                    :component_id,
                    :assigned_at
                )
            """), {
                "judge_id": new_judge_id,
                "component_id": new_component_id,
                "assigned_at": parse_datetime(assignment["assigned_at"]),
            })

            inserted_assignments.append(email)

            print(
                f"  Assigned: {email} -> {component_name}"
            )

        # --------------------------------------------------
        # VALIDATE BEFORE COMMIT
        # --------------------------------------------------

        print("Validating changes before commit...")

        for email in judge_emails:
            count = neon.execute(text("""
                SELECT COUNT(*)
                FROM "user"
                WHERE LOWER(email) = :email
                  AND role = 'judge'
            """), {"email": email}).scalar_one()

            if count != 1:
                raise RuntimeError(
                    f"Judge account validation failed: {email}"
                )

        assignment_count = neon.execute(text("""
            SELECT COUNT(*)
            FROM judge_assignment ja
            JOIN "user" u ON u.id = ja.judge_id
            WHERE u.email IN (
                'br.emmanuel.gerardofsc@lsu.edu.ph',
                'deaneust''l.lopez@lsu.edu.ph',
                'jean.potestas@lsu.edu.ph'
            )
        """)).scalar_one()

        if assignment_count != 3:
            raise RuntimeError(
                f"Expected 3 assignments, found {assignment_count}."
            )

        user_count = neon.execute(text("""
            SELECT COUNT(*) FROM "user"
        """)).scalar_one()

        total_assignments = neon.execute(text("""
            SELECT COUNT(*) FROM judge_assignment
        """)).scalar_one()

        print("\nVALIDATION PASSED")
        print("Neon users:", user_count)
        print("Neon judge assignments:", total_assignments)
        print("New judges:", len(inserted_users))
        print("New assignments:", len(inserted_assignments))

    # The transaction commits automatically here.
    print("\nMIGRATION SUCCESSFUL")
    print("All three judge accounts and assignments were transferred.")

except Exception as error:
    print("\nMIGRATION FAILED")
    print("Reason:", str(error))
    print("The Neon transaction was rolled back if not committed.")
    sys.exit(1)

finally:
    local_engine.dispose()
    neon_engine.dispose()
