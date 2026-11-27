from typing import Annotated, ClassVar

from pydantic import BaseModel, ConfigDict, Field, StringConstraints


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


class CampaignStreamResponseSchema(BaseModel):
    """Campaign stream with its assigned offers."""

    id: int = Field(gt=0, description="Stream identifier.")
    name: str = Field(description="Stream name.")
    type: str | None = Field(default=None, description="Stream type.")
    state: str | None = Field(default=None, description="Stream state.")
    position: int | None = Field(default=None, description="Stream position.")
    offers: list[CampaignOfferResponseSchema] = Field(
        description="Offers in their configured order."
    )


class CampaignDetailsResponseSchema(CampaignResponseSchema):
    """Campaign with its streams and assigned offers."""

    streams: list[CampaignStreamResponseSchema] = Field(
        description="Streams in their configured order."
    )
