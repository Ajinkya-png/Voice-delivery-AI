import os
from pydantic_settings import BaseSettings
from dotenv import load_dotenv

load_dotenv()


class Settings(BaseSettings):
    APP_NAME: str = "Food Delivery Voice AI"
    ENVIRONMENT: str = "development"
    DEBUG: bool = False

    # Twilio
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_PHONE_NUMBER: str = ""

    # Speech / Voice
    DEEPGRAM_API_KEY: str = ""
    ELEVENLABS_API_KEY: str = ""

    # LLM
    ANTHROPIC_API_KEY: str = ""
    OPENAI_API_KEY: str = ""
    LLM_PROVIDER: str = "anthropic"         # anthropic | openai
    LLM_MODEL: str = "claude-3-sonnet-20241022"
    LLM_FALLBACK_MODEL: str = "gpt-4o-mini"
    LLM_TEMPERATURE: float = 0.6
    LLM_MAX_TOKENS: int = 1024

    # Database
    DATABASE_URL: str = "postgresql://user:pass@localhost/food_delivery"
    REDIS_URL: str = "redis://localhost:6379"

    # Maps & Payments
    GOOGLE_MAPS_API_KEY: str = ""
    STRIPE_API_KEY: str = ""            # legacy field; prefer STRIPE_SECRET_KEY
    STRIPE_SECRET_KEY: str = ""         # maps to STRIPE_SECRET_KEY in .env
    STRIPE_WEBHOOK_SECRET: str = ""
    STRIPE_PUBLISHABLE_KEY: str = ""

    # Vector DB
    QDRANT_URL: str = "http://localhost:6333"
    QDRANT_API_KEY: str = ""

    # Public URL for Twilio callbacks
    PUBLIC_BASE_URL: str = ""

    class Config:
        case_sensitive = True
        env_file = ".env"
        extra = "allow"


settings = Settings()
