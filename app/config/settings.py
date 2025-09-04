import os
from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql://user:password@localhost:5432/linkedin_autopost"
    
    # Redis (Celery broker)
    REDIS_URL: str = "redis://localhost:6379/0"
    
    # Ollama LLM
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen3:4b"
    
    # Scraping
    GOOGLE_NEWS_API_KEY: Optional[str] = None
    REDDIT_CLIENT_ID: Optional[str] = None
    REDDIT_CLIENT_SECRET: Optional[str] = None
    REDDIT_USER_AGENT: str = "LinkedInAutoPost/1.0"
    
    # LinkedIn credentials (for Playwright)
    LINKEDIN_EMAIL: str
    LINKEDIN_PASSWORD: str
    
    # Posting schedule
    POSTING_TIME_HOUR: int = 18  # 6 PM
    POSTING_TIME_MINUTE: int = 0
    TIMEZONE: str = "Asia/Karachi"
    
    # Content filtering
    ARTICLE_MAX_AGE_DAYS: int = 5
    MAX_RETRIES: int = 5
    
    class Config:
        env_file = ".env"

settings = Settings()