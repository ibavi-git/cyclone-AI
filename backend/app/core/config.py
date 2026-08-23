"""
Application configuration.

All configuration is loaded from environment variables (via .env in local dev).
No secrets are hardcoded anywhere in this module.
"""
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Ambee
    AMBEE_API_KEY: str = ""
    AMBEE_BASE_URL: str = "https://api.ambeedata.com"

    # LLM (OpenAI-compatible)
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = "https://api.openai.com/v1"
    LLM_MODEL: str = "gpt-4o-mini"

    # Default location: India / Bay of Bengal region
    DEFAULT_LAT: float = 13.0827
    DEFAULT_LNG: float = 80.2707

    # Cache
    CACHE_TTL_SECONDS: int = 180

    # ML forecast model (scikit-learn .pkl / .joblib). Optional - if unset
    # or the file is missing, forecasting falls back to a labeled trend estimate.
    ML_MODEL_PATH: str = ""
    ML_FORECAST_HORIZON_HOURS: int = 6

    # HTTP
    HTTP_TIMEOUT_SECONDS: float = 15.0
    HTTP_MAX_RETRIES: int = 2

    @property
    def ambee_configured(self) -> bool:
        return bool(self.AMBEE_API_KEY)

    @property
    def llm_configured(self) -> bool:
        return bool(self.LLM_API_KEY)


@lru_cache
def get_settings() -> Settings:
    return Settings()
