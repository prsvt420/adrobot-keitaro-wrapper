from typing import ClassVar

from pydantic import BaseModel, ConfigDict, Field, JsonValue


class KeitaroCreateCampaignRequestSchema(BaseModel):
    """Create Keitaro campaign request schema."""

    __pydantic_extra__: dict[str, JsonValue] = Field(init=False)

    name: str = Field(min_length=1, description="Campaign name.")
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

    model_config: ClassVar[ConfigDict] = ConfigDict(extra="allow")
