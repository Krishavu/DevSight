"""Configuration management with environment variables and credential encryption."""

import os
from datetime import datetime
from typing import Any, Optional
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
    
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")
    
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

    def store_credential(
        self,
        credential_name: str,
        credential_value: str,
        collection: Any,
    ) -> bool:
        """Encrypt and store a credential in a MongoDB collection.

        Args:
            credential_name: Stable name for the credential, e.g. "github_token".
            credential_value: Plaintext credential to encrypt before storage.
            collection: MongoDB collection or compatible test double.

        Returns:
            bool: True when MongoDB acknowledges the upsert.
        """
        encrypted_value = self.encrypt_credential(credential_value)
        result = collection.update_one(
            {"credential_name": credential_name},
            {
                "$set": {
                    "credential_name": credential_name,
                    "encrypted_value": encrypted_value,
                    "updated_at": datetime.utcnow(),
                }
            },
            upsert=True,
        )

        return bool(getattr(result, "acknowledged", True))


# Global settings instance
settings = Settings()
