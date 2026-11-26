from typing import ClassVar

from pydantic import BaseModel, ConfigDict, Field, JsonValue


class KeitaroTrafficSourceResponseSchema(BaseModel):
    """Keitaro traffic source response schema."""

    __pydantic_extra__: dict[str, JsonValue] = Field(init=False)

    id: int = Field(gt=0, description="Traffic source identifier.")
    name: str = Field(description="Traffic source name.")
    postback_url: str | None = Field(default=None)
    postback_statuses: list[str] | None = Field(default=None)
    template_name: str | None = Field(default=None)
    accept_parameters: bool | None = Field(default=None)
    parameters: dict[str, JsonValue] | None = Field(default=None)
    state: str | None = Field(default=None)
    traffic_loss: float | None = Field(default=None)
    notes: str | None = Field(default=None)
    created_at: str | None = Field(default=None)
    updated_at: str | None = Field(default=None)

    model_config: ClassVar[ConfigDict] = ConfigDict(extra="allow")
