
"""Allow voting award determination method

Revision ID: b5552e499c05
Revises: 37d8f2810db4
"""

from alembic import op


revision = "b5552e499c05"
down_revision = "37d8f2810db4"
branch_labels = None
depends_on = None


def upgrade():
    op.drop_constraint(
        "ck_award_determination_method",
        "award",
        type_="check"
    )

    op.create_check_constraint(
        "ck_award_determination_method",
        "award",
        """
        determination_method IN (
            'manual',
            'component_score',
            'activity_score',
            'final_ranking',
            'sponsor_selection',
            'voting'
        )
        """
    )


def downgrade():
    op.execute(
        """
        UPDATE award
        SET determination_method = 'manual'
        WHERE determination_method = 'voting'
        """
    )

    op.drop_constraint(
        "ck_award_determination_method",
        "award",
        type_="check"
    )

    op.create_check_constraint(
        "ck_award_determination_method",
        "award",
        """
        determination_method IN (
            'manual',
            'component_score',
            'activity_score',
            'final_ranking',
            'sponsor_selection'
        )
        """
    )
