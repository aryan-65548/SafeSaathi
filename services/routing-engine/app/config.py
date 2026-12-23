from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    database_url: str
    redis_url: str
    env: str = "development"
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    cors_origins: str = "http://localhost:3000"  # comma-separated

    class Config:
        env_file = "../../.env"
        extra = "ignore"

settings = Settings()