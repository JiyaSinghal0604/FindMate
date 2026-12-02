from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./findmate.db"
    jwt_secret: str = "findmate-local-dev-secret-key-change-in-prod"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 1440

    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"

    llm_provider: str = "none"  # "none" | "gemini" | "openai" | "openrouter" | "ollama"
    open_router_api_key: str = ""
    gemini_api_key: str = ""
    openai_api_key: str = ""

    match_min_score: float = 0.52
    auto_verify_threshold: float = 0.78
    max_investigation_iterations: int = 10
    tool_timeout_seconds: float = 10.0
    max_tool_retries: int = 2

    default_admin_email: str = "admin@findmate.ai"
    default_admin_password: str = "Admin@FindMate2026"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


settings = Settings()
