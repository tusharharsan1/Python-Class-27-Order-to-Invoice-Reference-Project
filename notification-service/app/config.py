from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    kafka_servers: str = "localhost:9092"
    redis_url: str = "redis://localhost:6379/0"
    smtp_host: str = "localhost"  # Mailpit on this laptop: it keeps every email and shows it at http://localhost:8025
    smtp_port: int = 1025


settings = Settings()
