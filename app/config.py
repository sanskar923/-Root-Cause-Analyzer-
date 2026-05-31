from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    openai_api_key: str | None = None
    slack_webhook_url: str | None = None
    llm_model: str = "gpt-4o"

    chroma_db_path: str = str(DATA_DIR / "chroma")
    incident_history_db_path: str = str(DATA_DIR / "incidents.db")
    rag_sqlite_db_path: str = str(DATA_DIR / "incident_rag.db")

    company_hourly_revenue: float = 125_000.0
    engineering_hourly_cost: float = 350.0
    default_downtime_minutes: float = 45.0

    service_revenue_weight_payment_api: float = 0.55
    service_revenue_weight_user_service: float = 0.30
    service_revenue_weight_default: float = 0.15


@lru_cache
def get_settings() -> Settings:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    return Settings()


settings = get_settings()
