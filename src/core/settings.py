from typing import ClassVar, Literal

from pydantic import Field, HttpUrl, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    """Application settings."""

    app_debug: bool = Field(default=False)
    app_title: str = Field(default="adrobot-keitaro-wrapper")
    app_version: str = Field(default="0.1.0")
    app_description: str = Field(default="Keitaro API wrapper")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = (
        Field(default="INFO")
    )
    database_host: str = "localhost"
    database_port: int = 5432
    database_name: str = "adrobot"
    database_user: str = "adrobot"
    database_password: SecretStr = SecretStr("adrobot")
    keitaro_api_base_url: HttpUrl = HttpUrl(
        url="https://keitaro-for-tests.etolegko.com/admin_api/v1"
    )
    keitaro_api_key: SecretStr
    keitaro_campaign_prefix: str = Field(default="test_tokarev_campaign_")
    keitaro_default_domain_id: int = Field(default=1813, gt=0)
    keitaro_default_group_id: int = Field(default=10332, gt=0)
    keitaro_default_traffic_source_id: int = Field(default=836, gt=0)
    keitaro_geo_redirect_url: HttpUrl = HttpUrl(url="https://google.com")

    model_config: ClassVar[SettingsConfigDict] = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @property
    def database_url(self) -> URL:
        """Build the database connection URL."""
        return URL.create(
            drivername="postgresql+asyncpg",
            username=self.database_user,
            password=self.database_password.get_secret_value(),
            host=self.database_host,
            port=self.database_port,
            database=self.database_name,
        )


settings: Settings = Settings()
