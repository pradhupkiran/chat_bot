from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    # core
    database_url: str = "postgresql+psycopg://chatbot:chatbot@db:5432/chatbot"
    redis_url: str = "redis://redis:6379/0"
    secret_key: str = "dev-insecure-change-me"
    access_token_expire_minutes: int = 720
    timezone: str = "Asia/Kolkata"
    # comma-separated origins allowed to call the API from another site.
    # Empty = same-origin only (the panel is served via nginx at /api, so that is enough).
    cors_origins: str = ""

    # first admin bootstrap
    admin_email: str = "admin@example.com"
    admin_password: str = "admin12345"

    # llm defaults (can be overridden by the Settings row in the DB)
    llm_provider: str = "claude"
    llm_model: str = "claude-sonnet-5-5"
    anthropic_api_key: str = ""
    gemini_api_key: str = ""
    openai_api_key: str = ""

    # embeddings
    # must be a fastembed-supported model; e5-large covers Malayalam
    embed_model: str = "intfloat/multilingual-e5-large"
    embed_dim: int = 1024

    # whatsapp
    wa_provider: str = "web"
    wa_bridge_url: str = "http://wa-bridge:3001"
    wa_bridge_token: str = "change_me_bridge_token"
    meta_phone_number_id: str = ""
    meta_access_token: str = ""
    meta_verify_token: str = "change_me_verify_token"
    meta_app_secret: str = ""

    # sending safety
    send_daily_cap: int = 200
    send_min_delay_sec: int = 8
    send_max_delay_sec: int = 25
    business_hour_start: int = 9
    business_hour_end: int = 20


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
