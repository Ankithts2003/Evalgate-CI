from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="EVALGATE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "local"
    log_level: str = "INFO"

    api_host: str = "0.0.0.0"
    api_port: int = 8000
    demo_host: str = "0.0.0.0"
    demo_port: int = 8001

    database_url: str = "sqlite:///./evalgate.db"
    redis_url: str | None = None

    rag_target_url: str = "http://127.0.0.1:8001"
    rag_query_path: str = "/query"
    request_timeout_seconds: float = 30.0
    rag_input_price_per_1m: float = 0.0
    rag_output_price_per_1m: float = 0.0

    dataset_dir: str = "datasets"
    default_dataset: str = "golden/golden-qa.yaml"
    policy_path: str = "config/policy.yaml"

    judge_mode: str = "deterministic"
    judge_api_key: str | None = None
    judge_base_url: str = "https://api.openai.com/v1"
    judge_model: str = "gpt-4o-mini"
    judge_temperature: float = 0.0
    judge_samples: int = 1
    judge_timeout_seconds: float = 60.0
    judge_cache_ttl_seconds: int = 60 * 60 * 24 * 7
    judge_input_price_per_1m: float = 0.0
    judge_output_price_per_1m: float = 0.0

    concurrency: int = 4


@lru_cache
def get_settings() -> Settings:
    return Settings()


def dataset_path(settings: Settings, path: str | None = None) -> Path:
    candidate = Path(path or settings.default_dataset)
    if candidate.is_absolute():
        return candidate
    dataset_dir = Path(settings.dataset_dir)
    direct = dataset_dir / candidate
    if direct.exists():
        return direct
    return Path(candidate)
