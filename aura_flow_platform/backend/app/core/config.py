import os
from pydantic_settings import BaseSettings

from google.cloud import secretmanager
import os

def access_secret(secret_id: str, project_id: str) -> str:
    """Fetch secret from Google Cloud Secret Manager"""
    try:
        client = secretmanager.SecretManagerServiceClient()
        name = f"projects/{project_id}/secrets/{secret_id}/versions/latest"
        response = client.access_secret_version(request={"name": name})
        return response.payload.data.decode("UTF-8")
    except Exception:
        return ""   

class Settings(BaseSettings):
    PROJECT_ID: str = os.getenv("GOOGLE_CLOUD_PROJECT", "test-project")
    REGION: str = "us-central1"
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./test.db")
    MOCK_MODE: bool = os.getenv("MOCK_MODE", "True").lower() == "true"

    # Lazy load DB Password
    @property
    def DATABASE_URL(self) -> str:
        # If env var is set (Local Dev), use it.
        if os.getenv("DATABASE_URL"):
            return os.getenv("DATABASE_URL")
        
        # Production: Fetch from Secret Manager
        db_pass = access_secret("aura-db-password", self.PROJECT_ID)
        db_user = os.getenv("DB_USER", "postgres")
        db_name = os.getenv("DB_NAME", "aura_db")
        db_host = os.getenv("DB_HOST", "127.0.0.1") # Usually Cloud SQL Proxy socket
        
        return f"postgresql://{db_user}:{db_pass}@{db_host}/{db_name}"

    class Config:
        env_file = ".env"

settings = Settings()