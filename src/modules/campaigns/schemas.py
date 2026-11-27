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
    """Campaign creation response schema."""

    id: int = Field(gt=0, description="Created campaign identifier.")
    name: str = Field(description="Campaign name including its prefix.")
    alias: str | None = Field(default=None, description="Campaign alias.")


class ErrorResponseSchema(BaseModel):
    """HTTP error response schema."""

    detail: str = Field(description="Error description.")
