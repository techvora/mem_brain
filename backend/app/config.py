from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Azure OpenAI
    azure_openai_endpoint: str = ""
    azure_openai_api_key: str = ""
    azure_openai_api_version: str = "2024-02-01"
    azure_openai_mini_deployment: str = "gpt-5-mini"
    azure_openai_full_deployment: str = "gpt-5-mini"
    azure_openai_embedding_deployment: str = "text-embedding-3-small"

    # LangSmith
    langchain_api_key: str = ""
    langchain_tracing_v2: str = "true"
    langchain_project: str = "executive-assistant"

    # Auth
    jwt_secret_key: str = "change-this-in-production-use-32-chars"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 480

    # Redis
    redis_url: str = "redis://localhost:6379/0"

    # ChromaDB
    chroma_path: str = "./chroma_data"

    # DB
    database_url: str = "sqlite+aiosqlite:///./executive_assistant.db"


settings = Settings()
