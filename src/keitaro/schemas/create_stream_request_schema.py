from typing import ClassVar

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from src.keitaro.schemas.stream_filter_schema import StreamFilterSchema
from src.keitaro.schemas.stream_offer_schema import StreamOfferSchema


class CreateStreamRequestSchema(BaseModel):
    """Create Keitaro stream request schema."""

    __pydantic_extra__: dict[str, JsonValue] = Field(init=False)

    campaign_id: int = Field(gt=0, description="Campaign identifier.")
    name: str = Field(min_length=1, description="Stream name.")
    type: str | None = Field(default=None)
    state: str | None = Field(default=None)
    schema_: str | None = Field(default=None, alias="schema")
    action_type: str | None = Field(default=None)
    action_payload: JsonValue = Field(default=None)
    action_options: dict[str, JsonValue] | None = Field(default=None)
    filter_or: bool | None = Field(default=None)
    collect_clicks: bool | None = Field(default=None)
    position: int | None = Field(default=None)
    weight: float | None = Field(default=None)
    filters: list[StreamFilterSchema] | None = Field(default=None)
    offers: list[StreamOfferSchema] | None = Field(default=None)

    model_config: ClassVar[ConfigDict] = ConfigDict(
        extra="allow", validate_by_name=True
    )
