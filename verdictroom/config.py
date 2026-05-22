"""Application configuration for VerdictRoom."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings loaded from env / .env."""

    mimo_api_key: str = "demo-key"
    mimo_base_url: str = "https://api.xiaomimimo.com/v1"
    mimo_model: str = "mimo-v2.5-pro"

    rounds: int = 5
    juror_count: int = 12
    daily_token_budget: int = 10_000_000
    cors_origins: str = "*"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


settings = Settings()


# Round labels (canonical order)
ROUND_LABELS = [
    "Opening Positions",
    "Cross-Examination",
    "Evidence Reframing",
    "Last Holdouts",
    "Final Ballot",
]
