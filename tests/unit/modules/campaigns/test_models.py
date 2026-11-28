from __future__ import annotations

from collections.abc import Iterator, Sequence
from typing import TYPE_CHECKING

import pytest
from sqlalchemy import Engine, create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

if TYPE_CHECKING:
    from src.core.settings import Settings
    from src.modules.campaigns.models import StreamOfferState


@pytest.fixture
def offer_state_model(
    settings_class: type[Settings],
) -> type[StreamOfferState]:
    """Load the model after isolating application settings."""
    from src.modules.campaigns.models import StreamOfferState

    return StreamOfferState


@pytest.fixture
def database_engine(
    offer_state_model: type[StreamOfferState],
) -> Iterator[Engine]:
    """Create an isolated database for editor state constraints."""
    engine: Engine = create_engine(url="sqlite://")
    offer_state_model.metadata.create_all(bind=engine)
    try:
        yield engine
    finally:
        engine.dispose()


def test_offer_state_defaults_and_stream_isolation(
    database_engine: Engine,
    offer_state_model: type[StreamOfferState],
) -> None:
    """Keep flags independent for the same offer in different streams."""
    with Session(bind=database_engine) as session:
        session.add_all(
            instances=[
                offer_state_model(campaign_id=1, stream_id=2, offer_id=3),
                offer_state_model(
                    campaign_id=1, stream_id=4, offer_id=3, pinned=True
                ),
                offer_state_model(
                    campaign_id=5, stream_id=2, offer_id=3, removed=True
                ),
            ]
        )
        session.commit()

    with Session(bind=database_engine) as session:
        states: Sequence[StreamOfferState] = session.scalars(
            statement=select(offer_state_model).order_by(
                offer_state_model.campaign_id, offer_state_model.stream_id
            )
        ).all()
        assert [(state.pinned, state.removed) for state in states] == [
            (False, False),
            (True, False),
            (False, True),
        ]


def test_offer_state_rejects_duplicates(
    database_engine: Engine, offer_state_model: type[StreamOfferState]
) -> None:
    """Store only one state per campaign, stream and offer."""
    with Session(bind=database_engine) as session:
        session.add_all(
            instances=[
                offer_state_model(campaign_id=1, stream_id=2, offer_id=3),
                offer_state_model(campaign_id=1, stream_id=2, offer_id=3),
            ]
        )
        with pytest.raises(expected_exception=IntegrityError):
            session.commit()


@pytest.mark.parametrize(
    argnames="field_name", argvalues=["campaign_id", "stream_id", "offer_id"]
)
@pytest.mark.parametrize(argnames="invalid_id", argvalues=[0, -1])
def test_offer_state_rejects_invalid_ids(
    database_engine: Engine,
    offer_state_model: type[StreamOfferState],
    field_name: str,
    invalid_id: int,
) -> None:
    """Reject non-positive external identifiers in persisted state."""
    values: dict[str, int] = {"campaign_id": 1, "stream_id": 2, "offer_id": 3}
    values[field_name] = invalid_id
    with Session(bind=database_engine) as session:
        session.add(instance=offer_state_model(**values))
        with pytest.raises(expected_exception=IntegrityError):
            session.commit()


def test_removed_offer_cannot_be_pinned(
    database_engine: Engine, offer_state_model: type[StreamOfferState]
) -> None:
    """Reject flags that pin an offer excluded from distribution."""
    with Session(bind=database_engine) as session:
        session.add(
            instance=offer_state_model(
                campaign_id=1,
                stream_id=2,
                offer_id=3,
                removed=True,
                pinned=True,
            )
        )
        with pytest.raises(expected_exception=IntegrityError):
            session.commit()
