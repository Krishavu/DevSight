"""Configuration management with environment variables and credential encryption."""

import os
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict
from cryptography.fernet import Fernet


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # API Configuration
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    
    # Database Configuration
    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_database: str = "devsight"
    
    # Redis Configuration
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0
    
    # External API Keys
    github_token: str
    groq_api_key: str
    tavily_api_key: str
    
    # Optional Integration Keys
    slack_webhook_url: Optional[str] = None
    sendgrid_api_key: Optional[str] = None
    google_sheets_id: Optional[str] = None
    
    # Encryption Key for Sensitive Data
    encryption_key: Optional[str] = None
    
    # CORS Configuration
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:5678"]
    
    # Rate Limiting
    rate_limit_requests: int = 60
    rate_limit_window: int = 60
    
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")
    
    def validate_required_credentials(self) -> bool:
        """Validate that all required credentials are present."""
        required_fields = ["github_token", "groq_api_key", "tavily_api_key"]
        missing = [field for field in required_fields if not getattr(self, field, None)]
        
        if missing:
            raise ValueError(f"Missing required credentials: {', '.join(missing)}")
        
        return True


class SecureConfig:
    """Handle encryption and decryption of sensitive credentials."""
    
    def __init__(self, encryption_key: Optional[str] = None):
        if encryption_key:
            self.cipher = Fernet(encryption_key.encode())
        else:
            # Generate new key if none provided
            self.cipher = Fernet(Fernet.generate_key())
    
    def encrypt_credential(self, credential: str) -> str:
        """Encrypt a credential string."""
        return self.cipher.encrypt(credential.encode()).decode()
    
    def decrypt_credential(self, encrypted_credential: str) -> str:
        """Decrypt an encrypted credential string."""
        return self.cipher.decrypt(encrypted_credential.encode()).decode()


# Global settings instance
settings = Settings()
