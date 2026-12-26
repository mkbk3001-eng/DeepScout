import os
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=ROOT / ".env", env_file_encoding="utf-8-sig", extra="ignore"
    )
    bind_host: str = "127.0.0.1"
    port: int = 8312
    data_dir: Path = ROOT
    deepseek_model: str = "deepseek-flash"
    deepseek_api_key: SecretStr = SecretStr("")
    brave_search_api_key: SecretStr = SecretStr("")


settings = Settings(_env_file=None) if os.getenv("MCP_ISOLATED") else Settings()
DATA = ROOT / settings.data_dir
