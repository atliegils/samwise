"""Centralized configuration using pydantic-settings."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PACKAGE_DIR = Path(__file__).resolve().parent
ROOT_DIR = PACKAGE_DIR.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=ROOT_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM Configuration
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"

    # Paths
    vault_dir: Path = ROOT_DIR / "vault"
    soul_file: Path = PACKAGE_DIR / "soul.md"

    # Google Cloud & Workspace Configuration
    gcp_bucket_name: str = ""
    google_application_credentials: Path = ROOT_DIR / "secrets" / "gcs_key.json"
    google_token_file: Path = ROOT_DIR / "secrets" / "token.json"

    # WhatsApp / Webhook Configuration
    user_phone_number: str = ""
    whatsapp_api_url: str = "http://whatsapp-gateway:8080"
    whatsapp_api_key: str = ""
    whatsapp_instance: str = "personal-agent"

    # Scheduler Configuration (defaults to SQLite inside vault/Sam if not overridden)
    scheduler_db_url: str = ""


settings = Settings()
