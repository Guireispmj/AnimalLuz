"""add species table and species_id on animais

Revision ID: 20260115_species
Revises: 
Create Date: 2026-01-15 17:33:00.000000
"""

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "20260115_species"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "species",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("nome", sa.String(length=50), nullable=False, unique=True),
        sa.Column("ativo", sa.Boolean(), server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
    )
    op.add_column("animais", sa.Column("species_id", sa.Integer(), nullable=True))
    op.create_index("ix_animais_species_id", "animais", ["species_id"])
    op.create_foreign_key(
        "fk_animais_species",
        "animais",
        "species",
        ["species_id"],
        ["id"],
    )


def downgrade():
    op.drop_constraint("fk_animais_species", "animais", type_="foreignkey")
    op.drop_index("ix_animais_species_id", table_name="animais")
    op.drop_column("animais", "species_id")
    op.drop_table("species")
