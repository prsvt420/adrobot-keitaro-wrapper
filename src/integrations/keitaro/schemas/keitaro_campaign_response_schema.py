from typing import ClassVar

from pydantic import BaseModel, ConfigDict, Field, JsonValue


class KeitaroCampaignResponseSchema(BaseModel):
    """Keitaro campaign response schema."""

    __pydantic_extra__: dict[str, JsonValue] = Field(init=False)

    id: int = Field(gt=0, description="Campaign identifier.")
    name: str = Field(description="Campaign name.")
    alias: str | None = Field(default=None)
    domain_id: int | None = Field(default=None)
    group_id: int | None = Field(default=None)
    traffic_source_id: int | None = Field(default=None)
    state: str | None = Field(default=None)
    type: str | None = Field(default=None)
    cost_type: str | None = Field(default=None)
    cost_value: float | None = Field(default=None)
    cost_currency: str | None = Field(default=None)
    cost_auto: bool | None = Field(default=None)
    position: int | None = Field(default=None)
    notes: str | None = Field(default=None)
    created_at: str | None = Field(default=None)
    updated_at: str | None = Field(default=None)

    model_config: ClassVar[ConfigDict] = ConfigDict(extra="allow")
