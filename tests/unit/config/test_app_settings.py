from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from pydantic import HttpUrl, SecretStr, ValidationError

if TYPE_CHECKING:
    from src.config.app_settings import AppSettings

API_KEY: str = "config-tests-only"


def test_app_settings_uses_defaults(
    app_settings_class: type[AppSettings],
) -> None:
    """Use app and Keitaro defaults when optional values are omitted."""
    app_settings: AppSettings = app_settings_class(
        _env_file=None,
        keitaro_api_key=SecretStr(API_KEY),
    )

    assert app_settings.app_debug is False
    assert app_settings.app_title == "adrobot-keitaro-wrapper"
    assert app_settings.app_version == "0.1.0"
    assert app_settings.app_description == "Keitaro API wrapper"
    assert app_settings.log_level == "INFO"
    assert app_settings.keitaro_api_base_url == HttpUrl(
        "https://keitaro-for-tests.etolegko.com/admin_api/v1"
    )
    assert app_settings.keitaro_api_key.get_secret_value() == API_KEY
    assert app_settings.keitaro_campaign_prefix == "test_tokarev_campaign_"
    assert app_settings.keitaro_default_domain_id == 1813
    assert app_settings.keitaro_default_group_id == 10332
    assert app_settings.keitaro_default_traffic_source_id == 836
    assert app_settings.keitaro_geo_redirect_url == HttpUrl(
        "https://google.com"
    )


def test_app_settings_accepts_overrides(
    app_settings_class: type[AppSettings],
) -> None:
    """Accept explicitly provided app and Keitaro settings."""
    app_settings: AppSettings = app_settings_class.model_validate(
        obj={
            "app_debug": True,
            "app_title": "Test app",
            "app_version": "1.2.3",
            "app_description": "Test description",
            "log_level": "DEBUG",
            "keitaro_api_base_url": "https://example.com/admin_api/v1",
            "keitaro_api_key": API_KEY,
            "keitaro_campaign_prefix": "test_example_campaign_",
            "keitaro_default_domain_id": 101,
            "keitaro_default_group_id": 202,
            "keitaro_default_traffic_source_id": 303,
            "keitaro_geo_redirect_url": "https://redirect.example.com/geo",
        }
    )

    assert app_settings.app_debug is True
    assert app_settings.app_title == "Test app"
    assert app_settings.app_version == "1.2.3"
    assert app_settings.app_description == "Test description"
    assert app_settings.log_level == "DEBUG"
    assert app_settings.keitaro_api_base_url == HttpUrl(
        "https://example.com/admin_api/v1"
    )
    assert app_settings.keitaro_api_key.get_secret_value() == API_KEY
    assert app_settings.keitaro_campaign_prefix == "test_example_campaign_"
    assert app_settings.keitaro_default_domain_id == 101
    assert app_settings.keitaro_default_group_id == 202
    assert app_settings.keitaro_default_traffic_source_id == 303
    assert app_settings.keitaro_geo_redirect_url == HttpUrl(
        "https://redirect.example.com/geo"
    )


def test_app_settings_reads_dotenv(
    app_settings_class: type[AppSettings], tmp_path: Path
) -> None:
    """Read UTF-8 dotenv values and ignore unrelated configuration."""
    (tmp_path / ".env").write_text(
        data=(
            "APP_DEBUG=true\n"
            "APP_TITLE=Тестовое приложение\n"
            "LOG_LEVEL=WARNING\n"
            "KEITARO_API_BASE_URL=http://localhost:8080/admin_api/v1\n"
            f"KEITARO_API_KEY={API_KEY}\n"
            "KEITARO_CAMPAIGN_PREFIX=test_dotenv_campaign_\n"
            "KEITARO_DEFAULT_DOMAIN_ID=101\n"
            "KEITARO_DEFAULT_GROUP_ID=202\n"
            "KEITARO_DEFAULT_TRAFFIC_SOURCE_ID=303\n"
            "KEITARO_GEO_REDIRECT_URL=http://localhost:8080/geo\n"
            "UNRELATED_SETTING=ignored\n"
        ),
        encoding="utf-8",
    )

    app_settings: AppSettings = app_settings_class()

    assert app_settings.app_debug is True
    assert app_settings.app_title == "Тестовое приложение"
    assert app_settings.log_level == "WARNING"
    assert app_settings.keitaro_api_base_url == HttpUrl(
        "http://localhost:8080/admin_api/v1"
    )
    assert app_settings.keitaro_api_key.get_secret_value() == API_KEY
    assert app_settings.keitaro_campaign_prefix == "test_dotenv_campaign_"
    assert app_settings.keitaro_default_domain_id == 101
    assert app_settings.keitaro_default_group_id == 202
    assert app_settings.keitaro_default_traffic_source_id == 303
    assert app_settings.keitaro_geo_redirect_url == HttpUrl(
        "http://localhost:8080/geo"
    )


@pytest.mark.parametrize(argnames="lowercase", argvalues=[False, True])
def test_app_settings_reads_environment(
    app_settings_class: type[AppSettings],
    monkeypatch: pytest.MonkeyPatch,
    lowercase: bool,
) -> None:
    """Read environment values regardless of variable name casing."""
    environment: dict[str, str] = {
        "APP_DEBUG": "true",
        "LOG_LEVEL": "ERROR",
        "KEITARO_API_BASE_URL": "https://example.com/admin_api/v1",
        "KEITARO_API_KEY": API_KEY,
        "KEITARO_CAMPAIGN_PREFIX": "test_environment_campaign_",
        "KEITARO_DEFAULT_DOMAIN_ID": "101",
        "KEITARO_DEFAULT_GROUP_ID": "202",
        "KEITARO_DEFAULT_TRAFFIC_SOURCE_ID": "303",
        "KEITARO_GEO_REDIRECT_URL": "https://redirect.example.com/environment",
    }
    for name, value in environment.items():
        monkeypatch.setenv(
            name=name.lower() if lowercase else name,
            value=value,
        )

    app_settings: AppSettings = app_settings_class(_env_file=None)

    assert app_settings.app_debug is True
    assert app_settings.log_level == "ERROR"
    assert app_settings.keitaro_api_base_url == HttpUrl(
        "https://example.com/admin_api/v1"
    )
    assert app_settings.keitaro_api_key.get_secret_value() == API_KEY
    assert app_settings.keitaro_campaign_prefix == "test_environment_campaign_"
    assert app_settings.keitaro_default_domain_id == 101
    assert app_settings.keitaro_default_group_id == 202
    assert app_settings.keitaro_default_traffic_source_id == 303
    assert app_settings.keitaro_geo_redirect_url == HttpUrl(
        "https://redirect.example.com/environment"
    )


def test_app_settings_prefers_environment_to_dotenv(
    app_settings_class: type[AppSettings],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Prefer process configuration over values from the dotenv file."""
    (tmp_path / ".env").write_text(
        data="KEITARO_API_KEY=dotenv-key\nKEITARO_DEFAULT_DOMAIN_ID=101\n",
        encoding="utf-8",
    )
    monkeypatch.setenv(name="KEITARO_API_KEY", value=API_KEY)
    monkeypatch.setenv(name="KEITARO_DEFAULT_DOMAIN_ID", value="202")

    app_settings: AppSettings = app_settings_class()

    assert app_settings.keitaro_api_key.get_secret_value() == API_KEY
    assert app_settings.keitaro_default_domain_id == 202


def test_app_settings_prefers_explicit_values_to_environment(
    app_settings_class: type[AppSettings],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Prefer explicit values over process configuration."""
    monkeypatch.setenv(name="KEITARO_API_KEY", value="environment-key")
    monkeypatch.setenv(name="KEITARO_DEFAULT_DOMAIN_ID", value="101")

    app_settings: AppSettings = app_settings_class(
        _env_file=None,
        keitaro_api_key=SecretStr(API_KEY),
        keitaro_default_domain_id=202,
    )

    assert app_settings.keitaro_api_key.get_secret_value() == API_KEY
    assert app_settings.keitaro_default_domain_id == 202


def test_app_settings_requires_api_key(
    app_settings_class: type[AppSettings],
) -> None:
    """Reject configuration when the API key setting is missing."""
    with pytest.raises(expected_exception=ValidationError) as exception_info:
        app_settings_class(_env_file=None)

    errors = exception_info.value.errors()
    assert len(errors) == 1
    assert errors[0]["loc"] == ("keitaro_api_key",)
    assert errors[0]["type"] == "missing"


def test_app_settings_accepts_empty_api_key_from_dotenv(
    app_settings_class: type[AppSettings], tmp_path: Path
) -> None:
    """Accept the explicitly empty API key used in the environment template."""
    (tmp_path / ".env").write_text(data="KEITARO_API_KEY=\n", encoding="utf-8")

    app_settings: AppSettings = app_settings_class()

    assert app_settings.keitaro_api_key.get_secret_value() == ""


@pytest.mark.parametrize(
    argnames="field_name",
    argvalues=["keitaro_api_base_url", "keitaro_geo_redirect_url"],
)
@pytest.mark.parametrize(
    argnames=("invalid_url", "error_type"),
    argvalues=[
        ("not-a-url", "url_parsing"),
        ("ftp://example.com", "url_scheme"),
    ],
)
def test_app_settings_rejects_invalid_keitaro_urls(
    app_settings_class: type[AppSettings],
    field_name: str,
    invalid_url: str,
    error_type: str,
) -> None:
    """Reject malformed Keitaro API and redirect URLs or protocols."""
    with pytest.raises(expected_exception=ValidationError) as exception_info:
        app_settings_class.model_validate(
            obj={
                "keitaro_api_key": API_KEY,
                field_name: invalid_url,
            }
        )

    errors = exception_info.value.errors()
    assert len(errors) == 1
    assert errors[0]["loc"] == (field_name,)
    assert errors[0]["type"] == error_type


@pytest.mark.parametrize(
    argnames="field_name",
    argvalues=[
        "keitaro_default_domain_id",
        "keitaro_default_group_id",
        "keitaro_default_traffic_source_id",
    ],
)
@pytest.mark.parametrize(
    argnames=("invalid_value", "error_type"),
    argvalues=[
        (0, "greater_than"),
        (-1, "greater_than"),
        ("not-an-integer", "int_parsing"),
    ],
)
def test_app_settings_rejects_invalid_keitaro_ids(
    app_settings_class: type[AppSettings],
    field_name: str,
    invalid_value: int | str,
    error_type: str,
) -> None:
    """Reject non-positive and non-integer Keitaro identifiers."""
    with pytest.raises(expected_exception=ValidationError) as exception_info:
        app_settings_class.model_validate(
            obj={"keitaro_api_key": API_KEY, field_name: invalid_value}
        )

    errors = exception_info.value.errors()
    assert len(errors) == 1
    assert errors[0]["loc"] == (field_name,)
    assert errors[0]["type"] == error_type


@pytest.mark.parametrize(argnames="log_level", argvalues=["TRACE", "debug"])
def test_app_settings_rejects_invalid_log_level(
    app_settings_class: type[AppSettings], log_level: str
) -> None:
    """Reject unknown and incorrectly cased logging levels."""
    with pytest.raises(expected_exception=ValidationError) as exception_info:
        app_settings_class.model_validate(
            obj={"keitaro_api_key": API_KEY, "log_level": log_level}
        )

    errors = exception_info.value.errors()
    assert len(errors) == 1
    assert errors[0]["loc"] == ("log_level",)
    assert errors[0]["type"] == "literal_error"


def test_app_settings_masks_api_key(
    app_settings_class: type[AppSettings],
) -> None:
    """Hide API credentials in settings representations and JSON output."""
    app_settings: AppSettings = app_settings_class(
        _env_file=None, keitaro_api_key=SecretStr(API_KEY)
    )

    assert app_settings.keitaro_api_key.get_secret_value() == API_KEY
    assert API_KEY not in repr(app_settings)
    assert API_KEY not in app_settings.model_dump_json()


def test_config_exports_app_settings(
    app_settings_class: type[AppSettings],
) -> None:
    """Expose an initialized settings instance through the config package."""
    from src.config import app_settings

    assert isinstance(app_settings, app_settings_class)
    assert app_settings.keitaro_api_key.get_secret_value() == (
        "pytest-bootstrap-key"
    )
