from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_file_encoding="utf-8")

    # LLM API Keys (at least one required, depending on bot configs)
    GEMINI_API_KEY: str = ""
    OPENAI_API_KEY: str = ""

    # PostgreSQL + pgvector (for knowledge base & memory)
    DATABASE_URL: str = "postgresql://wacs:wacs@postgres:5432/wacs"

    # Graph settings
    MEMORY_TOP_K: int = 3
    TOTAL_MESSAGES_SUMMARY_TRIGGER: int = 20
    TOTAL_MESSAGES_AFTER_SUMMARY: int = 5

    # Data paths
    SHORT_TERM_MEMORY_DB_PATH: str = "/app/data/memory.db"
    BOTS_CONFIG_DIR: str = "/app/data/bots"


settings = Settings()
