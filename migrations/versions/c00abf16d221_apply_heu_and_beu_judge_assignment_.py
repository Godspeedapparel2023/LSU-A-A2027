
"""Apply HEU and BEU judge assignment indexes

Revision ID: c00abf16d221
Revises: 55aa771aa144
"""

from alembic import op
import sqlalchemy as sa


revision = "c00abf16d221"
down_revision = "55aa771aa144"
branch_labels = None
depends_on = None


def upgrade():

    # Remove the old restriction that prevented a judge
    # from having separate HEU and BEU assignments.
    op.drop_constraint(
        "uq_judge_component",
        "judge_assignment",
        type_="unique"
    )

    # Permit one shared assignment per judge and component.
    op.create_index(
        "uq_judge_assignment_shared",
        "judge_assignment",
        ["judge_id", "component_id"],
        unique=True,
        postgresql_where=sa.text("division_scope IS NULL")
    )

    # Permit separate HEU and BEU assignments.
    op.create_index(
        "uq_judge_assignment_scoped",
        "judge_assignment",
        ["judge_id", "component_id", "division_scope"],
        unique=True,
        postgresql_where=sa.text("division_scope IS NOT NULL")
    )


def downgrade():

    op.drop_index(
        "uq_judge_assignment_scoped",
        table_name="judge_assignment"
    )

    op.drop_index(
        "uq_judge_assignment_shared",
        table_name="judge_assignment"
    )

    op.create_unique_constraint(
        "uq_judge_component",
        "judge_assignment",
        ["judge_id", "component_id"]
    )
