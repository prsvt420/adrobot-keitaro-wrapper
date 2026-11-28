from __future__ import annotations

from importlib import import_module
from types import ModuleType
from typing import TYPE_CHECKING

import pytest
from pydantic import JsonValue, ValidationError
from pydantic_core import ErrorDetails

if TYPE_CHECKING:
    from src.core.settings import Settings
    from src.modules.campaigns.schemas import (
        CampaignResponseSchema,
        CreateCampaignRequestSchema,
    )


@pytest.fixture
def campaign_schemas_module(settings_class: type[Settings]) -> ModuleType:
    """Import campaign schemas after isolating application settings."""
    return import_module(name="src.modules.campaigns.schemas")


@pytest.mark.parametrize(
    argnames=("name", "country", "expected_name", "expected_country"),
    argvalues=[
        ("  Campaign  ", " ru ", "Campaign", "RU"),
        ("  Кампания  ", "uS", "Кампания", "US"),
    ],
)
def test_campaign_request_normalizes_name_and_country(
    campaign_schemas_module: ModuleType,
    name: str,
    country: str,
    expected_name: str,
    expected_country: str,
) -> None:
    """Normalize user input before passing it to the campaign service."""
    schema: CreateCampaignRequestSchema = (
        campaign_schemas_module.CreateCampaignRequestSchema(
            campaign_name=name, geo_country=country, offer_id=902
        )
    )

    assert schema.model_dump() == {
        "campaign_name": expected_name,
        "geo_country": expected_country,
        "offer_id": 902,
    }


@pytest.mark.parametrize(
    argnames=("field_name", "value", "error_type"),
    argvalues=[
        ("campaign_name", " \t", "string_too_short"),
        ("geo_country", "РФ", "string_pattern_mismatch"),
        ("geo_country", "RUS", "string_pattern_mismatch"),
        ("offer_id", 0, "greater_than"),
        ("unexpected_field", True, "extra_forbidden"),
    ],
)
def test_campaign_request_rejects_invalid_values_and_unknown_fields(
    campaign_schemas_module: ModuleType,
    field_name: str,
    value: JsonValue,
    error_type: str,
) -> None:
    """Reject invalid campaign data and misspelled or unsupported fields."""
    json: dict[str, JsonValue] = {
        "campaign_name": "Campaign",
        "geo_country": "RU",
        "offer_id": 902,
    }
    json[field_name] = value

    with pytest.raises(expected_exception=ValidationError) as exception_info:
        campaign_schemas_module.CreateCampaignRequestSchema.model_validate(
            obj=json
        )

    errors: list[ErrorDetails] = exception_info.value.errors()
    assert len(errors) == 1
    assert errors[0]["loc"] == (field_name,)
    assert errors[0]["type"] == error_type


def test_campaign_request_requires_all_scenario_fields(
    campaign_schemas_module: ModuleType,
) -> None:
    """Require a name, country and offer for campaign creation."""
    with pytest.raises(expected_exception=ValidationError) as exception_info:
        campaign_schemas_module.CreateCampaignRequestSchema.model_validate(
            obj={}
        )

    assert {error["loc"] for error in exception_info.value.errors()} == {
        ("campaign_name",),
        ("geo_country",),
        ("offer_id",),
    }


@pytest.mark.parametrize(argnames="alias", argvalues=[None, "campaign-alias"])
def test_campaign_response_exposes_only_public_campaign_fields(
    campaign_schemas_module: ModuleType, alias: str | None
) -> None:
    """Expose the public response shape without forwarding upstream extras."""
    schema: CampaignResponseSchema = (
        campaign_schemas_module.CampaignResponseSchema.model_validate(
            obj={
                "id": 401,
                "name": "test_service_campaign_Campaign",
                "alias": alias,
                "upstream_field": "internal value",
            }
        )
    )

    assert schema.model_dump() == {
        "id": 401,
        "name": "test_service_campaign_Campaign",
        "alias": alias,
    }


def test_campaign_response_accepts_an_omitted_alias(
    campaign_schemas_module: ModuleType,
) -> None:
    """Represent a campaign even when Keitaro does not provide an alias."""
    schema: CampaignResponseSchema = (
        campaign_schemas_module.CampaignResponseSchema(
            id=401, name="test_service_campaign_Campaign"
        )
    )

    assert schema.alias is None


def test_campaign_response_requires_a_positive_identifier(
    campaign_schemas_module: ModuleType,
) -> None:
    """Reject a campaign response without a valid created campaign ID."""
    with pytest.raises(expected_exception=ValidationError) as exception_info:
        campaign_schemas_module.CampaignResponseSchema.model_validate(
            obj={"id": 0, "name": "Campaign"}
        )

    errors: list[ErrorDetails] = exception_info.value.errors()
    assert len(errors) == 1
    assert errors[0]["loc"] == ("id",)
    assert errors[0]["type"] == "greater_than"
