from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

class Settings(BaseSettings):
    DATABASE_URL: str
    SQL_ECHO: bool = False
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1_440  # 1 day
    DEFAULT_CURRENCY: str = "USD"
    OLLAMA_BASE_URL: str = "http://127.0.0.1:11434"
    OLLAMA_MODEL: str = "qwen3.5:9b"
    OLLAMA_TIMEOUT_SECONDS: float = 3.0
    OLLAMA_GENERATE_TIMEOUT_SECONDS: float = 120.0
    OLLAMA_KEEP_ALIVE: str = "30m"
    OLLAMA_WARM_TIMEOUT_SECONDS: float = 180.0

    model_config = SettingsConfigDict(env_file=".env")

settings = Settings()

