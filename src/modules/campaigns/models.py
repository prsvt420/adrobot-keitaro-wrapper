from sqlalchemy import BigInteger, CheckConstraint, false
from sqlalchemy.orm import Mapped, mapped_column

from src.database.base import Base


class StreamOfferState(Base):
    """Store editor flags for an offer within a Keitaro campaign stream."""

    __tablename__: str = "stream_offer_states"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            sqltext="campaign_id > 0 AND stream_id > 0 AND offer_id > 0",
            name="ck_stream_offer_states_positive_ids",
        ),
        CheckConstraint(
            sqltext="NOT (removed AND pinned)",
            name="ck_stream_offer_states_removed_not_pinned",
        ),
    )

    campaign_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    stream_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    offer_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    pinned: Mapped[bool] = mapped_column(default=False, server_default=false())
    removed: Mapped[bool] = mapped_column(
        default=False, server_default=false()
    )
