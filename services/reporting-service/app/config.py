from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    database_url: str
    redis_url: str
    env: str = "development"
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    cors_origins: str = "http://localhost:3000"  # comma-separated
    access_token_expire_minutes: int = 20
    refresh_token_expire_days: int = 30

    class Config:
        env_file = "../../.env"
        extra = "ignore"

settings = Settings()
