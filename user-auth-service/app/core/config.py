from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    database_url: str
    jwt_expire_seconds: int = 900  # 15 minutes
    jwt_issuer: str = "userauthservice"
    jwt_audience: str = "shopnest-api"  # the API that our token is for
    sql_echo: bool = False
    google_client_id: str
    google_client_secret: str
    session_secret: str = Field(min_length=32)
    kafka_servers: str = "localhost:9092"  # where our Kafka broker listens


settings = Settings()
