from __future__ import annotations

from types import ModuleType
from typing import TYPE_CHECKING

import pytest
from pydantic import BaseModel, JsonValue, ValidationError
from pydantic_core import ErrorDetails

if TYPE_CHECKING:
    from src.integrations.keitaro.schemas import (
        KeitaroCreateStreamRequestSchema,
    )


def test_create_stream_requires_only_campaign_and_name(
    keitaro_schemas_module: ModuleType,
) -> None:
    """Leave optional stream settings to the Keitaro defaults."""
    stream: BaseModel = (
        keitaro_schemas_module.KeitaroCreateStreamRequestSchema(
            campaign_id=12, name="Default"
        )
    )

    assert stream.model_dump(mode="json", exclude_unset=True) == {
        "campaign_id": 12,
        "name": "Default",
    }


@pytest.mark.parametrize(
    argnames=("schema_name", "json"),
    argvalues=[
        (
            "KeitaroCreateStreamRequestSchema",
            {"campaign_id": 12, "name": "Default"},
        ),
        ("KeitaroUpdateStreamRequestSchema", {}),
        (
            "KeitaroStreamResponseSchema",
            {"id": 31, "campaign_id": 12, "name": "Default"},
        ),
    ],
)
@pytest.mark.parametrize(
    argnames="field_name", argvalues=["schema", "schema_"]
)
def test_stream_schema_alias_round_trip(
    keitaro_schemas_module: ModuleType,
    schema_name: str,
    json: dict[str, JsonValue],
    field_name: str,
) -> None:
    """Accept the Python field and API alias while emitting the API key."""
    schema_class: type[BaseModel] = getattr(
        keitaro_schemas_module, schema_name
    )
    stream: BaseModel = schema_class.model_validate(
        obj={**json, field_name: "redirect"}
    )

    assert stream.model_dump(
        mode="json", by_alias=True, exclude_unset=True
    ) == {**json, "schema": "redirect"}


def test_create_stream_serializes_nested_filters_and_offers(
    keitaro_schemas_module: ModuleType,
) -> None:
    """Preserve typed nested stream data without adding unset defaults."""
    json: dict[str, JsonValue] = {
        "campaign_id": 12,
        "name": "Country stream",
        "schema": "landings",
        "weight": 12.5,
        "filters": [
            {
                "name": "country",
                "mode": "accept",
                "payload": ["RU", "KZ"],
                "oid": "filter-country",
            }
        ],
        "offers": [{"offer_id": 42, "share": 100}],
    }
    stream: KeitaroCreateStreamRequestSchema = (
        keitaro_schemas_module.KeitaroCreateStreamRequestSchema.model_validate(
            obj=json
        )
    )

    assert stream.filters is not None
    assert stream.offers is not None
    assert isinstance(
        stream.filters[0],
        keitaro_schemas_module.KeitaroStreamFilterSchema,
    )
    assert isinstance(
        stream.offers[0],
        keitaro_schemas_module.KeitaroStreamOfferSchema,
    )
    assert (
        stream.model_dump(mode="json", by_alias=True, exclude_unset=True)
        == json
    )


@pytest.mark.parametrize(
    argnames="json",
    argvalues=[
        {},
        {"offers": []},
        {"filters": []},
        {"offers": [], "filters": []},
        {"action_payload": None},
        {"offers": None},
    ],
)
def test_update_stream_preserves_explicit_replacements(
    keitaro_schemas_module: ModuleType,
    json: dict[str, JsonValue],
) -> None:
    """Keep empty arrays and null values while omitting untouched fields."""
    update: BaseModel = (
        keitaro_schemas_module.KeitaroUpdateStreamRequestSchema.model_validate(
            obj=json
        )
    )

    assert (
        update.model_dump(mode="json", by_alias=True, exclude_unset=True)
        == json
    )


@pytest.mark.parametrize(
    argnames=("schema_name", "json", "location", "error_type"),
    argvalues=[
        (
            "KeitaroCreateStreamRequestSchema",
            {"name": "Default"},
            ("campaign_id",),
            "missing",
        ),
        (
            "KeitaroCreateStreamRequestSchema",
            {"campaign_id": 12},
            ("name",),
            "missing",
        ),
        (
            "KeitaroCreateStreamRequestSchema",
            {"campaign_id": 0, "name": "Default"},
            ("campaign_id",),
            "greater_than",
        ),
        (
            "KeitaroCreateStreamRequestSchema",
            {"campaign_id": 12, "name": ""},
            ("name",),
            "string_too_short",
        ),
        (
            "KeitaroUpdateStreamRequestSchema",
            {"campaign_id": -1},
            ("campaign_id",),
            "greater_than",
        ),
        (
            "KeitaroUpdateStreamRequestSchema",
            {"name": ""},
            ("name",),
            "string_too_short",
        ),
        (
            "KeitaroUpdateStreamRequestSchema",
            {"offers": [{"offer_id": 42, "share": -1}]},
            ("offers", 0, "share"),
            "greater_than_equal",
        ),
    ],
)
def test_stream_schemas_reject_invalid_values(
    keitaro_schemas_module: ModuleType,
    schema_name: str,
    json: dict[str, JsonValue],
    location: tuple[str | int, ...],
    error_type: str,
) -> None:
    """Reject invalid stream identity, names and negative nested shares."""
    schema_class: type[BaseModel] = getattr(
        keitaro_schemas_module, schema_name
    )

    with pytest.raises(expected_exception=ValidationError) as exception_info:
        schema_class.model_validate(obj=json)

    errors: list[ErrorDetails] = exception_info.value.errors()
    assert len(errors) == 1
    assert errors[0]["loc"] == location
    assert errors[0]["type"] == error_type


@pytest.mark.parametrize(argnames="share", argvalues=[0, 100, 150])
def test_stream_offer_accepts_nonnegative_shares(
    keitaro_schemas_module: ModuleType, share: int
) -> None:
    """Accept zero shares without inventing an upstream maximum."""
    offer: BaseModel = keitaro_schemas_module.KeitaroStreamOfferSchema(
        offer_id=42, share=share
    )

    assert offer.model_dump(mode="json", exclude_unset=True) == {
        "offer_id": 42,
        "share": share,
    }
