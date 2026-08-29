from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


DEFAULT_RELINK_TIMEZONE = "Asia/Shanghai"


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
    embedding_api_key: str | None = None
    embedding_model: str
    relink_data_dir: Path
    relink_env: str = "development"
    relink_timezone: str = DEFAULT_RELINK_TIMEZONE
