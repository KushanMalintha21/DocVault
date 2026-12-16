"""Application configuration: environment variables validated at startup."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=None, extra="ignore")

    environment: str = Field(default="local", description="local, test, staging or production")
    database_url: str = Field(description="SQLAlchemy async URL, e.g. postgresql+asyncpg://...")
    cors_origins: list[str] = Field(default=["http://localhost:5173"])

    # Cognito (dev pool locally, production pool on AWS). If unset, every authenticated
    # request is rejected (fail closed).
    cognito_user_pool_id: str | None = None
    cognito_app_client_id: str | None = None

    aws_region: str = "ap-south-1"
    # Set only for local development (LocalStack); leave empty on AWS.
    aws_endpoint_url: str | None = None
    documents_bucket: str = "docvault-documents-local"
    ingest_queue_url: str | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
