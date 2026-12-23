from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    database_url: str
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"  # Groq retires models: console.groq.com/docs/deprecations
    env: str = "development"
    jwt_secret: str
    jwt_algorithm: str = "HS256"
    cors_origins: str = "http://localhost:3000"  # comma-separated

    model_config = {
        "env_file": "../../.env",
        "extra": "ignore"
    }

settings = Settings()
