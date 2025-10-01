from functools import lru_cache
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    project_name: str = "Order Processing System"
    version: str = "1.0.0"
    debug: bool = False
    environment: str = "development"
    
    database_url: str = "sqlite+aiosqlite:///./orders.db"
    db_echo: bool = False
    
    api_v1_str: str = "/api/v1"
    
    backend_cors_origins: List[str] = ["*"]
    
    rate_limit_max_requests: int = 5
    rate_limit_window_minutes: int = 1
    
    worker_concurrency: int = 5
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False
    )


@lru_cache()
def get_settings() -> Settings:
    return Settings()