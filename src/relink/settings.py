from dataclasses import dataclass

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


DEFAULT_RELINK_TIMEZONE = "Asia/Shanghai"
DEFAULT_PACK_CATALOG_URL = (
    "https://raw.githubusercontent.com/poleHansen/"
    "relink-plugins/main/catalog.toml"
)


@dataclass(frozen=True)
class EmbeddingConfig:
    base_url: str
    api_key: str
    model: str


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        env_ignore_empty=True,
        extra="ignore",
    )

    database_url: str
    embedding_base_url: str | None = None
    embedding_api_key: SecretStr | None = None
    embedding_model: str | None = None
    relink_env: str = "development"
    relink_timezone: str = DEFAULT_RELINK_TIMEZONE
    pack_catalog_url: str = Field(
        default=DEFAULT_PACK_CATALOG_URL,
        validation_alias="RELINK_PACK_CATALOG_URL",
    )
    pack_repository_revision: str | None = Field(
        default=None,
        validation_alias="RELINK_PACK_REPOSITORY_REVISION",
    )

    @model_validator(mode="after")
    def validate_embedding_configuration(self) -> "Settings":
        values = (
            self.embedding_base_url,
            self.embedding_api_key,
            self.embedding_model,
        )
        if any(value is not None for value in values) and not all(values):
            raise ValueError(
                "embedding configuration requires EMBEDDING_BASE_URL, "
                "EMBEDDING_API_KEY, and EMBEDDING_MODEL"
            )
        return self

    @property
    def embedding_config(self) -> EmbeddingConfig | None:
        if self.embedding_base_url is None:
            return None
        assert self.embedding_api_key is not None
        assert self.embedding_model is not None
        return EmbeddingConfig(
            base_url=self.embedding_base_url.rstrip("/"),
            api_key=self.embedding_api_key.get_secret_value(),
            model=self.embedding_model,
        )
