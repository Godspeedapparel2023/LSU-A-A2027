
"""Add HEU/BEU scope to judge assignments.

Revision ID: a4c91f7e2b60
Revises: 22ad941bedc0
"""

from alembic import op
import sqlalchemy as sa


revision = "a4c91f7e2b60"
down_revision = "22ad941bedc0"
branch_labels = None
depends_on = None


def upgrade():

    # Add the scope as nullable to preserve existing assignments.
    op.add_column(
        "judge_assignment",
        sa.Column(
            "division_scope",
            sa.String(length=3),
            nullable=True
        )
    )

    # Preserve the existing Workshop 1 judge as HEU.
    op.execute(
        """
        UPDATE judge_assignment
        SET division_scope = 'HEU'
        WHERE component_id = (
            SELECT id
            FROM competition_component
            WHERE name = 'Workshop Session 1: Faith Formation - Lasallian Spirituality'
        )
        """
    )

    # Permit only HEU, BEU, or NULL.
    op.create_check_constraint(
        "ck_judge_assignment_division_scope",
        "judge_assignment",
        "division_scope IS NULL OR division_scope IN ('HEU', 'BEU')"
    )


def downgrade():

    op.drop_constraint(
        "ck_judge_assignment_division_scope",
        "judge_assignment",
        type_="check"
    )

    op.drop_column(
        "judge_assignment",
        "division_scope"
    )
