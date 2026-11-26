from typing import ClassVar

from pydantic import BaseModel, ConfigDict, Field, JsonValue


class KeitaroCampaignGroupResponseSchema(BaseModel):
    """Keitaro campaign group response schema."""

    __pydantic_extra__: dict[str, JsonValue] = Field(init=False)

    id: int = Field(gt=0, description="Campaign group identifier.")
    name: str = Field(description="Campaign group name.")
    position: int | None = Field(default=None)
    type: str | None = Field(default=None)

    model_config: ClassVar[ConfigDict] = ConfigDict(extra="allow")
