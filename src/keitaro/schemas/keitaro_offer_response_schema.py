from typing import ClassVar

from pydantic import BaseModel, ConfigDict, Field, JsonValue


class KeitaroOfferResponseSchema(BaseModel):
    """Keitaro offer response schema."""

    __pydantic_extra__: dict[str, JsonValue] = Field(init=False)

    id: int = Field(gt=0, description="Offer identifier.")
    name: str = Field(description="Offer name.")
    group_id: int | None = Field(default=None)
    affiliate_network_id: int | None = Field(default=None)
    action_type: str | None = Field(default=None)
    action_payload: JsonValue = Field(default=None)
    action_options: dict[str, JsonValue] | None = Field(default=None)
    offer_type: str | None = Field(default=None)
    payout_value: float | None = Field(default=None)
    payout_currency: str | None = Field(default=None)
    payout_type: str | None = Field(default=None)
    payout_auto: bool | None = Field(default=None)
    payout_upsell: bool | None = Field(default=None)
    country: list[str] | None = Field(default=None)
    state: str | None = Field(default=None)
    conversion_cap_enabled: bool | None = Field(default=None)
    daily_cap: int | None = Field(default=None)
    conversion_timezone: str | None = Field(default=None)
    alternative_offer_id: int | None = Field(default=None)
    values: JsonValue = Field(default=None)
    payout_conversion_type_ids: JsonValue = Field(default=None)
    payout_statuses: list[JsonValue] | None = Field(default=None)
    notes: str | None = Field(default=None)
    created_at: str | None = Field(default=None)
    updated_at: str | None = Field(default=None)

    model_config: ClassVar[ConfigDict] = ConfigDict(extra="allow")
