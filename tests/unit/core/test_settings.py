from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

import pytest
from pydantic import HttpUrl, SecretStr, ValidationError
from pydantic_core import ErrorDetails

if TYPE_CHECKING:
    from src.core.settings import Settings

API_KEY: str = "config-tests-only"
DATABASE_PASSWORD: str = "config-test-password"  # noqa: S105 - test credential
DATABASE_URL: str = (
    "postgresql+asyncpg://config:config-test-password@db.invalid:5433/config"
)


def test_settings_uses_defaults(
    settings_class: type[Settings],
) -> None:
    """Use app and Keitaro defaults when optional values are omitted."""
    settings: Settings = settings_class(
        _env_file=None,
        keitaro_api_key=SecretStr(API_KEY),
    )

    assert settings.app_debug is False
    assert settings.app_title == "adrobot-keitaro-wrapper"
    assert settings.app_version == "0.1.0"
    assert settings.app_description == "Keitaro API wrapper"
    assert settings.log_level == "INFO"
    assert settings.database_url.render_as_string(hide_password=False) == (
        "postgresql+asyncpg://adrobot:adrobot@localhost:5432/adrobot"
    )
    assert settings.keitaro_api_base_url == HttpUrl(
        "https://keitaro-for-tests.etolegko.com/admin_api/v1"
    )
    assert settings.keitaro_api_key.get_secret_value() == API_KEY
    assert settings.keitaro_campaign_prefix == "test_tokarev_campaign_"
    assert settings.keitaro_default_domain_id == 1813
    assert settings.keitaro_default_group_id == 10332
    assert settings.keitaro_default_traffic_source_id == 836
    assert settings.keitaro_geo_redirect_url == HttpUrl("https://google.com")


def test_settings_accepts_overrides(
    settings_class: type[Settings],
) -> None:
    """Accept explicitly provided app and Keitaro settings."""
    settings: Settings = settings_class.model_validate(
        obj={
            "app_debug": True,
            "app_title": "Test app",
            "app_version": "1.2.3",
            "app_description": "Test description",
            "log_level": "DEBUG",
            "database_host": "db.invalid",
            "database_port": 5433,
            "database_name": "config",
            "database_user": "config",
            "database_password": SecretStr(DATABASE_PASSWORD),
            "keitaro_api_base_url": "https://example.com/admin_api/v1",
            "keitaro_api_key": API_KEY,
            "keitaro_campaign_prefix": "test_example_campaign_",
            "keitaro_default_domain_id": 101,
            "keitaro_default_group_id": 202,
            "keitaro_default_traffic_source_id": 303,
            "keitaro_geo_redirect_url": "https://redirect.example.com/geo",
        }
    )

    assert settings.app_debug is True
    assert settings.app_title == "Test app"
    assert settings.app_version == "1.2.3"
    assert settings.app_description == "Test description"
    assert settings.log_level == "DEBUG"
    assert (
        settings.database_url.render_as_string(hide_password=False)
        == DATABASE_URL
    )
    assert settings.keitaro_api_base_url == HttpUrl(
        "https://example.com/admin_api/v1"
    )
    assert settings.keitaro_api_key.get_secret_value() == API_KEY
    assert settings.keitaro_campaign_prefix == "test_example_campaign_"
    assert settings.keitaro_default_domain_id == 101
    assert settings.keitaro_default_group_id == 202
    assert settings.keitaro_default_traffic_source_id == 303
    assert settings.keitaro_geo_redirect_url == HttpUrl(
        "https://redirect.example.com/geo"
    )


def test_settings_reads_dotenv(
    settings_class: type[Settings], tmp_path: Path
) -> None:
    """Read UTF-8 dotenv values and ignore unrelated configuration."""
    (tmp_path / ".env").write_text(
        data=(
            "APP_DEBUG=true\n"
            "APP_TITLE=Тестовое приложение\n"
            "LOG_LEVEL=WARNING\n"
            "DATABASE_HOST=db.invalid\nDATABASE_PORT=5433\n"
            "DATABASE_NAME=config\nDATABASE_USER=config\n"
            "DATABASE_PASSWORD=config-test-password\n"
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

    settings: Settings = settings_class()

    assert settings.app_debug is True
    assert settings.app_title == "Тестовое приложение"
    assert settings.log_level == "WARNING"
    assert (
        settings.database_url.render_as_string(hide_password=False)
        == DATABASE_URL
    )
    assert settings.keitaro_api_base_url == HttpUrl(
        "http://localhost:8080/admin_api/v1"
    )
    assert settings.keitaro_api_key.get_secret_value() == API_KEY
    assert settings.keitaro_campaign_prefix == "test_dotenv_campaign_"
    assert settings.keitaro_default_domain_id == 101
    assert settings.keitaro_default_group_id == 202
    assert settings.keitaro_default_traffic_source_id == 303
    assert settings.keitaro_geo_redirect_url == HttpUrl(
        "http://localhost:8080/geo"
    )


@pytest.mark.parametrize(argnames="lowercase", argvalues=[False, True])
def test_settings_reads_environment(
    settings_class: type[Settings],
    monkeypatch: pytest.MonkeyPatch,
    lowercase: bool,
) -> None:
    """Read environment values regardless of variable name casing."""
    environment: dict[str, str] = {
        "APP_DEBUG": "true",
        "LOG_LEVEL": "ERROR",
        "DATABASE_HOST": "db.invalid",
        "DATABASE_PORT": "5433",
        "DATABASE_NAME": "config",
        "DATABASE_USER": "config",
        "DATABASE_PASSWORD": DATABASE_PASSWORD,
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

    settings: Settings = settings_class(_env_file=None)

    assert settings.app_debug is True
    assert settings.log_level == "ERROR"
    assert (
        settings.database_url.render_as_string(hide_password=False)
        == DATABASE_URL
    )
    assert settings.keitaro_api_base_url == HttpUrl(
        "https://example.com/admin_api/v1"
    )
    assert settings.keitaro_api_key.get_secret_value() == API_KEY
    assert settings.keitaro_campaign_prefix == "test_environment_campaign_"
    assert settings.keitaro_default_domain_id == 101
    assert settings.keitaro_default_group_id == 202
    assert settings.keitaro_default_traffic_source_id == 303
    assert settings.keitaro_geo_redirect_url == HttpUrl(
        "https://redirect.example.com/environment"
    )


def test_settings_prefers_environment_to_dotenv(
    settings_class: type[Settings],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """Prefer process configuration over values from the dotenv file."""
    (tmp_path / ".env").write_text(
        data=(
            "KEITARO_API_KEY=dotenv-key\nKEITARO_DEFAULT_DOMAIN_ID=101\n"
            "DATABASE_HOST=dotenv\n"
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv(name="KEITARO_API_KEY", value=API_KEY)
    monkeypatch.setenv(name="KEITARO_DEFAULT_DOMAIN_ID", value="202")
    monkeypatch.setenv(name="DATABASE_HOST", value="db.invalid")

    settings: Settings = settings_class()

    assert settings.keitaro_api_key.get_secret_value() == API_KEY
    assert settings.keitaro_default_domain_id == 202
    assert settings.database_url.host == "db.invalid"


def test_settings_prefers_explicit_values_to_environment(
    settings_class: type[Settings],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Prefer explicit values over process configuration."""
    monkeypatch.setenv(name="KEITARO_API_KEY", value="environment-key")
    monkeypatch.setenv(name="KEITARO_DEFAULT_DOMAIN_ID", value="101")
    monkeypatch.setenv(
        name="DATABASE_HOST",
        value="environment",
    )

    settings: Settings = settings_class(
        _env_file=None,
        keitaro_api_key=SecretStr(API_KEY),
        keitaro_default_domain_id=202,
        database_host="db.invalid",
        database_port=5433,
        database_name="config",
        database_user="config",
        database_password=SecretStr(DATABASE_PASSWORD),
    )

    assert settings.keitaro_api_key.get_secret_value() == API_KEY
    assert settings.keitaro_default_domain_id == 202
    assert (
        settings.database_url.render_as_string(hide_password=False)
        == DATABASE_URL
    )


def test_settings_requires_api_key(
    settings_class: type[Settings],
) -> None:
    """Reject configuration when the API key setting is missing."""
    with pytest.raises(expected_exception=ValidationError) as exception_info:
        settings_class(_env_file=None)

    errors: list[ErrorDetails] = exception_info.value.errors()
    assert len(errors) == 1
    assert errors[0]["loc"] == ("keitaro_api_key",)
    assert errors[0]["type"] == "missing"


def test_settings_accepts_empty_api_key_from_dotenv(
    settings_class: type[Settings], tmp_path: Path
) -> None:
    """Accept the explicitly empty API key used in the environment template."""
    (tmp_path / ".env").write_text(data="KEITARO_API_KEY=\n", encoding="utf-8")

    settings: Settings = settings_class()

    assert settings.keitaro_api_key.get_secret_value() == ""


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
def test_settings_rejects_invalid_keitaro_urls(
    settings_class: type[Settings],
    field_name: str,
    invalid_url: str,
    error_type: str,
) -> None:
    """Reject malformed Keitaro API and redirect URLs or protocols."""
    with pytest.raises(expected_exception=ValidationError) as exception_info:
        settings_class.model_validate(
            obj={
                "keitaro_api_key": API_KEY,
                field_name: invalid_url,
            }
        )

    errors: list[ErrorDetails] = exception_info.value.errors()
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
def test_settings_rejects_invalid_keitaro_ids(
    settings_class: type[Settings],
    field_name: str,
    invalid_value: int | str,
    error_type: str,
) -> None:
    """Reject non-positive and non-integer Keitaro identifiers."""
    with pytest.raises(expected_exception=ValidationError) as exception_info:
        settings_class.model_validate(
            obj={"keitaro_api_key": API_KEY, field_name: invalid_value}
        )

    errors: list[ErrorDetails] = exception_info.value.errors()
    assert len(errors) == 1
    assert errors[0]["loc"] == (field_name,)
    assert errors[0]["type"] == error_type


@pytest.mark.parametrize(argnames="log_level", argvalues=["TRACE", "debug"])
def test_settings_rejects_invalid_log_level(
    settings_class: type[Settings], log_level: str
) -> None:
    """Reject unknown and incorrectly cased logging levels."""
    with pytest.raises(expected_exception=ValidationError) as exception_info:
        settings_class.model_validate(
            obj={"keitaro_api_key": API_KEY, "log_level": log_level}
        )

    errors: list[ErrorDetails] = exception_info.value.errors()
    assert len(errors) == 1
    assert errors[0]["loc"] == ("log_level",)
    assert errors[0]["type"] == "literal_error"


def test_settings_masks_api_key(
    settings_class: type[Settings],
) -> None:
    """Hide API credentials in settings representations and JSON output."""
    settings: Settings = settings_class(
        _env_file=None, keitaro_api_key=SecretStr(API_KEY)
    )

    assert settings.keitaro_api_key.get_secret_value() == API_KEY
    assert API_KEY not in repr(settings)
    assert API_KEY not in settings.model_dump_json()


def test_settings_masks_database_credentials(
    settings_class: type[Settings],
) -> None:
    """Keep the database URL out of settings representations and JSON."""
    settings: Settings = settings_class(
        _env_file=None,
        keitaro_api_key=SecretStr(API_KEY),
        database_host="db.invalid",
        database_port=5433,
        database_name="config",
        database_user="config",
        database_password=SecretStr(DATABASE_PASSWORD),
    )

    assert (
        settings.database_url.render_as_string(hide_password=False)
        == DATABASE_URL
    )
    assert DATABASE_URL not in repr(settings)
    assert "config-test-password" not in repr(settings)
    assert "config-test-password" not in settings.model_dump_json()


def test_settings_module_exposes_settings(
    settings_class: type[Settings],
) -> None:
    """Expose an initialized settings instance through its module."""
    from src.core.settings import settings

    assert isinstance(settings, settings_class)
    assert settings.keitaro_api_key.get_secret_value() == (
        "pytest-bootstrap-key"
    )


def test_database_url_preserves_special_password_characters(
    settings_class: type[Settings],
) -> None:
    """Preserve reserved URL characters in database passwords."""
    password: str = "p@ss:/?#%word"  # noqa: S105 - test credential
    settings: Settings = settings_class(
        _env_file=None,
        keitaro_api_key=SecretStr(API_KEY),
        database_password=SecretStr(password),
    )
    assert settings.database_url.password == password
    assert password not in str(settings.database_url)
