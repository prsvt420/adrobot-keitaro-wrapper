from typing import ClassVar

from pydantic import BaseModel, ConfigDict, Field, JsonValue


class KeitaroStreamOfferSchema(BaseModel):
    """Keitaro stream offer schema."""

    __pydantic_extra__: dict[str, JsonValue] = Field(init=False)

    offer_id: int = Field(description="Offer identifier.")
    share: int = Field(ge=0, description="Offer traffic share.")
    state: str | None = Field(default=None)
    id: int | None = Field(default=None)
    stream_id: int | None = Field(default=None)
    created_at: str | None = Field(default=None)
    updated_at: str | None = Field(default=None)

    model_config: ClassVar[ConfigDict] = ConfigDict(extra="allow")
