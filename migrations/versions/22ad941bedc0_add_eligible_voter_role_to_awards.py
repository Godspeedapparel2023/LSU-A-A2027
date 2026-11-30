
"""Add eligible voter role to awards

Revision ID: 22ad941bedc0
Revises: b5552e499c05
Create Date: 2026-11-30 22:56:05.463179
"""

from alembic import op
import sqlalchemy as sa


# Revision identifiers, used by Alembic.
revision = "22ad941bedc0"
down_revision = "b5552e499c05"
branch_labels = None
depends_on = None


def upgrade():
    # Add the eligible voter role column.
    op.add_column(
        "award",
        sa.Column("voter_role", sa.String(length=20), nullable=True)
    )

    # Preserve existing voting awards by assigning their previous
    # name-based voter roles.
    op.execute(
        """
        UPDATE award
        SET voter_role = CASE
            WHEN LOWER(name) LIKE '%congeniality%' THEN 'event_head'
            WHEN LOWER(name) LIKE '%production attire%' THEN 'judge'
            ELSE NULL
        END
        WHERE determination_method = 'voting'
        """
    )

    # Stop safely if an existing voting award cannot be mapped.
    connection = op.get_bind()
    unresolved = connection.execute(
        sa.text(
            """
            SELECT name
            FROM award
            WHERE determination_method = 'voting'
              AND voter_role IS NULL
            """
        )
    ).fetchall()

    if unresolved:
        names = ", ".join(row[0] for row in unresolved)
        raise RuntimeError(
            "Some existing voting awards need an eligible voter role "
            "before this migration can continue: " + names
        )

    # Restrict voter roles to the two authorized groups.
    op.create_check_constraint(
        "ck_award_voter_role",
        "award",
        "voter_role IS NULL OR voter_role IN ('event_head', 'judge')"
    )

    # Require a voter role for voting awards and prohibit it for other awards.
    op.create_check_constraint(
        "ck_award_voting_role_required",
        "award",
        """
        (determination_method = 'voting' AND voter_role IS NOT NULL)
        OR
        (determination_method != 'voting' AND voter_role IS NULL)
        """
    )


def downgrade():
    op.drop_constraint(
        "ck_award_voting_role_required",
        "award",
        type_="check"
    )

    op.drop_constraint(
        "ck_award_voter_role",
        "award",
        type_="check"
    )

    op.drop_column("award", "voter_role")
