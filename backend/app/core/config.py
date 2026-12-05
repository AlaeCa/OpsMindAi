from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "OpsMindAI"
    app_env: str = "development"
    log_level: str = "INFO"
    cors_origins: str = "http://localhost:5173,http://localhost:3000,http://localhost"

    # Persistence
    database_url: str = "sqlite+aiosqlite:///./opsmind_dev.db"
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str = ""

    # Observability endpoints
    prometheus_url: str = "http://localhost:9090"
    loki_url: str = "http://localhost:3100"
    tempo_url: str = "http://localhost:3200"
    alertmanager_webhook_secret: str = "dev-webhook-secret-change-me"

    # Executor
    infrastructure_adapter_url: str = "http://localhost:8001"
    remediation_executor_url: str = "http://localhost:8001"
    executor_service_token: str = "dev-executor-token-change-me"

    # Auth & Security
    jwt_secret_key: str = "dev-jwt-secret-key-at-least-32-chars-long"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60
    jwt_refresh_token_expire_days: int = 7
    rate_limit_per_minute: int = 120

    # LLM & Embeddings
    llm_provider: str = "mock"
    llm_model: str = "gpt-4o-mini"
    llm_api_key: str = ""
    ollama_base_url: str = "http://localhost:11434"
    embedding_provider: str = "local_hash"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    reranker_model: str = "BAAI/bge-reranker-base"

    # Multi-agent budgets (CDC 9.4)
    max_investigation_rounds: int = Field(default=3, ge=1, le=10)
    max_tool_calls: int = Field(default=30, ge=1, le=100)
    max_agent_calls: int = Field(default=20, ge=1, le=100)
    max_parallel_agents: int = Field(default=4, ge=1, le=10)
    tool_timeout_seconds: float = Field(default=15.0, ge=0.5, le=60.0)
    tool_max_retries: int = Field(default=2, ge=0, le=5)
    investigation_timeout_seconds: float = Field(default=120.0, ge=5.0, le=600.0)

    # Guardrails
    remediation_enabled: bool = False
    require_human_approval: bool = True
    approval_expiry_minutes: int = Field(default=30, ge=1, le=1440)
    allowed_remediation_environments: str = "development,lab"
    allowed_remediation_services: str = (
        "api-gateway,delivery-service,chauffeur-service,postgres-lab,redis-lab"
    )

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_jwt_secret(cls, v: str) -> str:
        if len(v) < 16:
            raise ValueError("JWT_SECRET_KEY must be at least 16 characters")
        return v

    @property
    def allowed_environments_set(self) -> set[str]:
        return {e.strip() for e in self.allowed_remediation_environments.split(",") if e.strip()}

    @property
    def allowed_services_set(self) -> set[str]:
        return {s.strip() for s in self.allowed_remediation_services.split(",") if s.strip()}

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
