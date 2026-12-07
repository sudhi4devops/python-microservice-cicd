import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    environment: str = os.getenv("APP_ENVIRONMENT", "local")
    log_level: str = os.getenv("LOG_LEVEL", "INFO")
    version: str = os.getenv("APP_VERSION", "dev")


settings = Settings()
