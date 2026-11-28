from typing import Annotated, ClassVar, Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)


class CreateCampaignRequestSchema(BaseModel):
    """Campaign creation request schema."""

    campaign_name: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1),
    ] = Field(
        examples=["Offers"],
        description="Campaign name; the prefix is added if missing.",
    )
    geo_country: Annotated[
        str,
        StringConstraints(
            strip_whitespace=True,
            to_upper=True,
            pattern=r"^[A-Za-z]{2}$",
        ),
    ] = Field(
        examples=["GM"],
        description="Two-letter country code for the redirect stream.",
    )
    offer_id: int = Field(
        examples=[1], gt=0, description="Selected Keitaro offer ID."
    )

    model_config: ClassVar[ConfigDict] = ConfigDict(extra="forbid")


class CampaignResponseSchema(BaseModel):
    """Public campaign response schema."""

    id: int = Field(gt=0, description="Campaign identifier.")
    name: str = Field(description="Campaign name.")
    alias: str | None = Field(default=None, description="Campaign alias.")


class CampaignOfferResponseSchema(BaseModel):
    """Offer assigned to a campaign stream."""

    offer_id: int = Field(description="Offer identifier.")
    share: int = Field(ge=0, description="Offer traffic share.")
    state: str | None = Field(default=None, description="Offer state.")


class StreamOfferStateSchema(BaseModel):
    """Editor flags for a stream offer."""

    offer_id: int = Field(gt=0, description="Offer identifier.")
    pinned: bool = Field(default=False, description="Keep the current share.")
    removed: bool = Field(
        default=False, description="Keep a removed offer in history."
    )

    model_config: ClassVar[ConfigDict] = ConfigDict(
        extra="forbid", from_attributes=True
    )

    @model_validator(mode="after")
    def validate_removed_offer(self) -> Self:
        """Reject pinned offers that are excluded from distribution."""
        if self.removed and self.pinned:
            raise ValueError("A removed offer cannot be pinned.")
        return self


class CampaignStreamResponseSchema(BaseModel):
    """Campaign stream with its assigned offers."""

    id: int = Field(gt=0, description="Stream identifier.")
    name: str = Field(description="Stream name.")
    type: str | None = Field(default=None, description="Stream type.")
    state: str | None = Field(default=None, description="Stream state.")
    position: int | None = Field(default=None, description="Stream position.")
    schema_: str | None = Field(
        default=None, alias="schema", description="Stream routing schema."
    )
    offers: list[CampaignOfferResponseSchema] = Field(
        description="Offers in their configured order."
    )
    offer_states: list[StreamOfferStateSchema] = Field(
        default_factory=list,
        description="Saved editor flags and removed offers.",
    )

    model_config: ClassVar[ConfigDict] = ConfigDict(validate_by_name=True)


class CampaignDetailsResponseSchema(CampaignResponseSchema):
    """Campaign with its streams and assigned offers."""

    streams: list[CampaignStreamResponseSchema] = Field(
        description="Streams in their configured order."
    )


class UpdateStreamOfferRequestSchema(BaseModel):
    """Offer and traffic share to assign to a stream."""

    offer_id: int = Field(gt=0, description="Offer identifier.")
    share: int = Field(ge=0, description="Offer traffic share.")

    model_config: ClassVar[ConfigDict] = ConfigDict(extra="forbid")


class UpdateStreamOffersRequestSchema(BaseModel):
    """Replacement offers for a campaign stream."""

    offers: list[UpdateStreamOfferRequestSchema] = Field(
        description="Complete offer list; an empty list removes all offers."
    )
    offer_states: list[StreamOfferStateSchema] | None = Field(
        default=None,
        description="Editor flags; omitted flags retain their saved values.",
    )

    model_config: ClassVar[ConfigDict] = ConfigDict(extra="forbid")

    @model_validator(mode="after")
    def validate_unique_offers(self) -> Self:
        """Reject repeated offers in the replacement list."""
        offer_ids: list[int] = [offer.offer_id for offer in self.offers]
        if len(offer_ids) != len(set(offer_ids)):
            raise ValueError("Offer IDs must be unique.")
        if self.offer_states is not None:
            state_ids: list[int] = [
                state.offer_id for state in self.offer_states
            ]
            if len(state_ids) != len(set(state_ids)):
                raise ValueError("Offer state IDs must be unique.")
            assigned_ids: set[int] = set(offer_ids)
            for state in self.offer_states:
                if state.removed == (state.offer_id in assigned_ids):
                    raise ValueError(
                        "Offer state must match its stream assignment."
                    )
        return self
