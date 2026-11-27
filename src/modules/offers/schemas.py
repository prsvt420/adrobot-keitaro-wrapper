from pydantic import BaseModel, Field


class OfferResponseSchema(BaseModel):
    """Offer available for campaign creation."""

    id: int = Field(gt=0, description="Offer identifier.")
    name: str = Field(description="Offer name.")
