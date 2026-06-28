from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    groq_api_key: str = ""
    env: str = "development"
    jwt_secret: str
    jwt_algorithm: str = "HS256"

    model_config = {
        "env_file": "../../.env",
        "extra": "ignore"
    }

settings = Settings()
