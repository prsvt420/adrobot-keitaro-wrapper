"""Create stream offer states.

Revision ID: 9e42c4f86378
Revises:
Create Date: 2026-11-28 16:39:42.027434

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "9e42c4f86378"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table(
        "stream_offer_states",
        sa.Column("campaign_id", sa.BigInteger(), nullable=False),
        sa.Column("stream_id", sa.BigInteger(), nullable=False),
        sa.Column("offer_id", sa.BigInteger(), nullable=False),
        sa.Column(
            "pinned",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "removed",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "NOT (removed AND pinned)",
            name="ck_stream_offer_states_removed_not_pinned",
        ),
        sa.CheckConstraint(
            "campaign_id > 0 AND stream_id > 0 AND offer_id > 0",
            name="ck_stream_offer_states_positive_ids",
        ),
        sa.PrimaryKeyConstraint(
            "campaign_id",
            "stream_id",
            "offer_id",
            name=op.f("pk_stream_offer_states"),
        ),
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_table("stream_offer_states")
