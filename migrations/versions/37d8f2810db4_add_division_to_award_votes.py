
"""Add division to award votes

Revision ID: 37d8f2810db4
Revises: 928ab9f7e0ec
Create Date: 2026-11-30
"""

from alembic import op
import sqlalchemy as sa


revision = "37d8f2810db4"
down_revision = "928ab9f7e0ec"
branch_labels = None
depends_on = None


def upgrade():

    # 1. Add division temporarily as nullable.
    with op.batch_alter_table("award_vote") as batch_op:
        batch_op.add_column(
            sa.Column(
                "division",
                sa.String(length=20),
                nullable=True
            )
        )

    # 2. Recover each existing vote's division from its candidate.
    op.execute(
        sa.text("""
            UPDATE award_vote
            SET division = (
                SELECT candidate.division
                FROM candidate
                WHERE candidate.id = award_vote.candidate_id
            )
        """)
    )

    # 3. Make division mandatory and update the unique constraint.
    with op.batch_alter_table("award_vote") as batch_op:

        batch_op.alter_column(
            "division",
            existing_type=sa.String(length=20),
            nullable=False
        )

        batch_op.drop_constraint(
            "uq_award_vote_voter",
            type_="unique"
        )

        batch_op.create_unique_constraint(
            "uq_award_vote_voter_division",
            ["award_id", "voter_id", "division"]
        )

        batch_op.create_check_constraint(
            "ck_award_vote_division",
            "division IN ('Ambassador', 'Ambassadress')"
        )


def downgrade():

    with op.batch_alter_table("award_vote") as batch_op:

        batch_op.drop_constraint(
            "ck_award_vote_division",
            type_="check"
        )

        batch_op.drop_constraint(
            "uq_award_vote_voter_division",
            type_="unique"
        )

        batch_op.create_unique_constraint(
            "uq_award_vote_voter",
            ["award_id", "voter_id"]
        )

        batch_op.drop_column("division")
