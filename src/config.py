from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    openrouter_api_key: str = ""
    tavily_api_key: str = ""
    database_url: str = "postgresql+asyncpg://user:pass@localhost:5432/market_intel"
    redis_url: str = "redis://localhost:6379/0"

    supervisor_model: str = "nvidia/nemotron-3-super-120b-a12b:free"
    subagent_model: str = "nvidia/nemotron-3-super-120b-a12b:free"
    synthesis_model: str = "nvidia/nemotron-3-super-120b-a12b:free"
    guardrails_model: str = "nvidia/nemotron-3-super-120b-a12b:free"

    max_supervisor_turns: int = 10
    max_subagent_turns: int = 3
    tool_cache_ttl_seconds: int = 86400
    short_term_message_cap: int = 20

    embedding_model: str = "text-embedding-3-small"
    embedding_dim: int = 1536


settings = Settings()
