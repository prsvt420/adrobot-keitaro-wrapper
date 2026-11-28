from types import ModuleType

import pytest
from pydantic import BaseModel, JsonValue, ValidationError
from pydantic_core import ErrorDetails


def test_create_campaign_requires_only_name(
    keitaro_schemas_module: ModuleType,
) -> None:
    """Let Keitaro generate an alias and apply omitted optional values."""
    campaign: BaseModel = (
        keitaro_schemas_module.KeitaroCreateCampaignRequestSchema(
            name="test_tokarev_campaign_example"
        )
    )

    assert campaign.model_dump(mode="json", exclude_unset=True) == {
        "name": "test_tokarev_campaign_example"
    }


@pytest.mark.parametrize(
    argnames=("schema_name", "json", "field_name", "error_type"),
    argvalues=[
        ("KeitaroCreateCampaignRequestSchema", {}, "name", "missing"),
        (
            "KeitaroCreateCampaignRequestSchema",
            {"name": ""},
            "name",
            "string_too_short",
        ),
        (
            "KeitaroUpdateCampaignRequestSchema",
            {"name": ""},
            "name",
            "string_too_short",
        ),
        (
            "KeitaroCampaignResponseSchema",
            {"id": 0, "name": "Campaign"},
            "id",
            "greater_than",
        ),
    ],
)
def test_campaign_schemas_reject_invalid_required_values(
    keitaro_schemas_module: ModuleType,
    schema_name: str,
    json: dict[str, JsonValue],
    field_name: str,
    error_type: str,
) -> None:
    """Reject missing or empty names and invalid response identifiers."""
    schema_class: type[BaseModel] = getattr(
        keitaro_schemas_module, schema_name
    )

    with pytest.raises(expected_exception=ValidationError) as exception_info:
        schema_class.model_validate(obj=json)

    errors: list[ErrorDetails] = exception_info.value.errors()
    assert len(errors) == 1
    assert errors[0]["loc"] == (field_name,)
    assert errors[0]["type"] == error_type


def test_update_campaign_distinguishes_omitted_fields_from_null(
    keitaro_schemas_module: ModuleType,
) -> None:
    """Keep partial updates distinct from explicitly clearing a group."""
    empty_update: BaseModel = (
        keitaro_schemas_module.KeitaroUpdateCampaignRequestSchema()
    )
    clear_group: BaseModel = (
        keitaro_schemas_module.KeitaroUpdateCampaignRequestSchema(
            group_id=None
        )
    )
    renamed_campaign: BaseModel = (
        keitaro_schemas_module.KeitaroUpdateCampaignRequestSchema(
            name="New name"
        )
    )

    assert empty_update.model_dump(mode="json", exclude_unset=True) == {}
    assert clear_group.model_dump(mode="json", exclude_unset=True) == {
        "group_id": None
    }
    assert renamed_campaign.model_dump(mode="json", exclude_unset=True) == {
        "name": "New name"
    }
