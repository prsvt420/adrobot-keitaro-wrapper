from types import ModuleType

import pytest
from pydantic import BaseModel, JsonValue


@pytest.mark.parametrize(
    argnames=("schema_name", "json"),
    argvalues=[
        ("CampaignGroupResponseSchema", {"id": 1, "name": "Campaigns"}),
        ("CampaignResponseSchema", {"id": 12, "name": "Campaign"}),
        ("CreateCampaignRequestSchema", {"name": "Campaign"}),
        (
            "CreateStreamRequestSchema",
            {"campaign_id": 12, "name": "Default"},
        ),
        ("DomainResponseSchema", {"id": 1, "name": "example.com"}),
        ("OfferResponseSchema", {"id": 42, "name": "Offer"}),
        ("StreamFilterSchema", {"name": "country", "mode": "accept"}),
        ("StreamOfferSchema", {"offer_id": 42, "share": 100}),
        (
            "StreamResponseSchema",
            {"id": 31, "campaign_id": 12, "name": "Default"},
        ),
        ("TrafficSourceResponseSchema", {"id": 1, "name": "Source"}),
        ("UpdateCampaignRequestSchema", {}),
        ("UpdateStreamRequestSchema", {}),
    ],
)
def test_schemas_preserve_unknown_json_fields(
    keitaro_schemas_module: ModuleType,
    schema_name: str,
    json: dict[str, JsonValue],
) -> None:
    """Round-trip upstream fields that are not yet explicitly declared."""
    schema_class: type[BaseModel] = getattr(
        keitaro_schemas_module, schema_name
    )
    extra: dict[str, JsonValue] = {
        "new_upstream_field": {"enabled": True, "values": [1, None, "value"]}
    }
    schema: BaseModel = schema_class.model_validate(obj={**json, **extra})

    assert schema.model_extra == extra
    assert schema.model_dump(
        mode="json", by_alias=True, exclude_unset=True
    ) == {**json, **extra}


@pytest.mark.parametrize(
    argnames="values",
    argvalues=["", "upstream-value", [], ["value"], None],
)
def test_offer_accepts_upstream_values_formats(
    keitaro_schemas_module: ModuleType, values: JsonValue
) -> None:
    """Accept both emulator strings and documented array values."""
    offer: BaseModel = (
        keitaro_schemas_module.OfferResponseSchema.model_validate(
            obj={"id": 42, "name": "Offer", "values": values}
        )
    )

    assert offer.model_dump(mode="json", exclude_unset=True) == {
        "id": 42,
        "name": "Offer",
        "values": values,
    }


@pytest.mark.parametrize(
    argnames=("schema_name", "json"),
    argvalues=[
        (
            "StreamResponseSchema",
            {
                "id": 31,
                "campaign_id": 12,
                "name": "Default",
                "weight": 12.5,
                "filters": [
                    {
                        "name": "country",
                        "mode": "accept",
                        "payload": ["RU"],
                        "oid": "country-filter",
                    }
                ],
                "offers": [{"offer_id": 42, "share": 100}],
            },
        ),
        ("UpdateStreamRequestSchema", {"weight": 12.5}),
        (
            "TrafficSourceResponseSchema",
            {"id": 1, "name": "Source", "traffic_loss": 0.25},
        ),
    ],
)
def test_schemas_preserve_upstream_fractional_and_nested_values(
    keitaro_schemas_module: ModuleType,
    schema_name: str,
    json: dict[str, JsonValue],
) -> None:
    """Keep fractional weights, traffic loss and nested filter identifiers."""
    schema_class: type[BaseModel] = getattr(
        keitaro_schemas_module, schema_name
    )
    schema: BaseModel = schema_class.model_validate(obj=json)

    assert (
        schema.model_dump(mode="json", by_alias=True, exclude_unset=True)
        == json
    )
