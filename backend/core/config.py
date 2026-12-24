"""
SwachhLoop AI — Core Configuration
===================================
Loads all application settings from environment variables / .env file.
Using pydantic-settings ensures type safety and clear documentation
of every knob the application exposes.
"""

import logging
import secrets

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

# Published in this repository, so it must never protect a real deployment.
PUBLIC_DEMO_PASSWORD = "demo123"
MIN_SECRET_KEY_LENGTH = 32


class Settings(BaseSettings):
    """
    Central settings object for SwachhLoop AI.

    Values are loaded in this order (highest priority first):
      1. Actual environment variables
      2. .env file (if present)
      3. Default values defined here
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",        # silently ignore unknown env vars
    )

    # --- Application ---
    app_name: str = Field(default="SwachhLoop AI")
    app_version: str = Field(default="0.3.0")
    app_env: str = Field(default="development")  # development | staging | production
    debug: bool = Field(default=False)

    # --- Backend Server ---
    backend_host: str = Field(default="0.0.0.0")
    backend_port: int = Field(default=8000)

    # --- Frontend ---
    frontend_port: int = Field(default=8501)
    api_base_url: str = Field(default="http://localhost:8000")

    # --- Database ---
    # For local development use SQLite:   sqlite+aiosqlite:///./swachhloop.db
    # For production use PostgreSQL:      postgresql+asyncpg://user:pass@host:5432/db
    database_url: str = Field(
        default="sqlite+aiosqlite:///./swachhloop.db"
    )

    # --- Security (Phase 3) ---
    # Generate with: python -c "import secrets; print(secrets.token_hex(32))"
    # Left unset, a random key is generated per process (production refuses to start).
    secret_key: str = Field(default="")
    algorithm: str = Field(default="HS256")
    access_token_expire_minutes: int = Field(default=60)
    login_max_failures: int = Field(default=8)
    login_failure_window_seconds: int = Field(default=300)

    # --- Accounts ---
    # Demo accounts (one per role, including admin) are opt-in.
    seed_demo_users: bool = Field(default=False)
    demo_user_password: str = Field(default=PUBLIC_DEMO_PASSWORD)
    # Creates the first administrator when both are set and no such account exists.
    bootstrap_admin_email: str | None = Field(default=None)
    bootstrap_admin_password: str | None = Field(default=None)

    # --- Storage (Phase 3+) ---
    # local: store uploads on disk under uploads/
    # s3:    store on AWS S3 (Phase 4+)
    storage_backend: str = Field(default="local")
    upload_dir: str = Field(default="uploads")

    # --- Logging ---
    log_level: str = Field(default="INFO")

    # --- AI & Multi-Agent Configuration (Phase 4) ---
    ai_provider: str = Field(default="mock")       # mock | openai | gemini
    ai_model_name: str = Field(default="mock-model")
    openai_api_key: str | None = Field(default=None)
    gemini_api_key: str | None = Field(default=None)
    rag_knowledge_path: str = Field(default="data/knowledge_base.json")
    default_depot_lat: float = Field(default=10.1667)   # Kalady Town Center
    default_depot_lon: float = Field(default=76.4333)
    cleanup_verification_threshold: float = Field(default=0.60)

    # --- AI Guardrails, Resilience & Hardening (Phase 5) ---
    ai_request_timeout_seconds: float = Field(default=15.0)
    ai_max_retries: int = Field(default=3)
    ai_retry_backoff_factor: float = Field(default=1.5)
    max_image_upload_bytes: int = Field(default=10 * 1024 * 1024)  # 10 MB limit
    max_complaint_text_length: int = Field(default=5000)
    max_route_stops: int = Field(default=50)
    max_rag_query_length: int = Field(default=1000)
    rag_relevance_threshold: float = Field(default=0.25)
    guardrails_enabled: bool = Field(default=True)
    sanitize_logs_pii: bool = Field(default=True)
    workflow_recursion_limit: int = Field(default=25)
    workflow_max_steps: int = Field(default=15)

    @property
    def is_production(self) -> bool:
        return self.app_env.strip().lower() == "production"

    @model_validator(mode="after")
    def _enforce_safe_secrets(self) -> "Settings":
        weak_key = (
            self.secret_key.startswith("CHANGE_ME")
            or len(self.secret_key) < MIN_SECRET_KEY_LENGTH
        )
        if self.is_production:
            if weak_key:
                raise ValueError(
                    "SECRET_KEY must be set to a private random value of at least "
                    f"{MIN_SECRET_KEY_LENGTH} characters when APP_ENV=production."
                )
            if self.seed_demo_users and self.demo_user_password == PUBLIC_DEMO_PASSWORD:
                raise ValueError(
                    "SEED_DEMO_USERS=true in production needs a private DEMO_USER_PASSWORD: "
                    "the default password is public and one demo account is an admin."
                )
        elif weak_key:
            self.secret_key = secrets.token_hex(32)
            logger.warning(
                "SECRET_KEY is not set: using a temporary random key. "
                "Everyone is signed out whenever the server restarts."
            )
        if self.bootstrap_admin_password is not None and len(self.bootstrap_admin_password) < 8:
            raise ValueError("BOOTSTRAP_ADMIN_PASSWORD must be at least 8 characters.")
        return self


# ---------------------------------------------------------------------------
# Module-level singleton — import this everywhere instead of re-instantiating
# ---------------------------------------------------------------------------
settings = Settings()
