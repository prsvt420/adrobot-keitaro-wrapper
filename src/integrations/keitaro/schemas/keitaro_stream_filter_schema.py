from typing import ClassVar

from pydantic import BaseModel, ConfigDict, Field, JsonValue


class KeitaroStreamFilterSchema(BaseModel):
    """Keitaro stream filter schema."""

    __pydantic_extra__: dict[str, JsonValue] = Field(init=False)

    name: str = Field(description="Filter name.")
    mode: str = Field(description="Filter matching mode.")
    payload: JsonValue = Field(default=None)
    id: int | None = Field(default=None)
    stream_id: int | None = Field(default=None)
    oid: str | None | int = Field(default=None)

    model_config: ClassVar[ConfigDict] = ConfigDict(extra="allow")
