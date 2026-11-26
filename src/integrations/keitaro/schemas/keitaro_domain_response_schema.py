from typing import ClassVar

from pydantic import BaseModel, ConfigDict, Field, JsonValue


class KeitaroDomainResponseSchema(BaseModel):
    """Keitaro domain response schema."""

    __pydantic_extra__: dict[str, JsonValue] = Field(init=False)

    id: int = Field(gt=0, description="Domain identifier.")
    name: str = Field(description="Domain name.")
    group_id: int | None = Field(default=None)
    default_campaign_id: int | None = Field(default=None)
    is_ssl: bool | None = Field(default=None)
    network_status: str | None = Field(default=None)
    state: str | None = Field(default=None)
    status: str | None = Field(default=None)
    catch_not_found: bool | None = Field(default=None)
    ssl_redirect: bool | None = Field(default=None)
    allow_indexing: bool | None = Field(default=None)
    notes: str | None = Field(default=None)
    created_at: str | None = Field(default=None)
    updated_at: str | None = Field(default=None)

    model_config: ClassVar[ConfigDict] = ConfigDict(extra="allow")
