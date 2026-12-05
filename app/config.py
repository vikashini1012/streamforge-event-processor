from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./streamforge.db"
    worker_count: int = 4
    poll_interval_seconds: float = 0.5
    retry_base_seconds: float = 2.0
    max_event_payload_bytes: int = 65536
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
