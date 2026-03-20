"""
Application Configuration Settings

Loads environment variables and provides typed settings for the application.
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from apps/api/ directory
api_root = Path(__file__).parent  # apps/api/
env_path = api_root / ".env"
load_dotenv(env_path, override=True)


class Settings:
    """Application settings loaded from environment variables"""
    
    # Database
    DATABASE_URL: str = os.getenv("DATABASE_URL", "")
    
    # API Keys
    GEMINI_API_KEY: str = os.getenv("GEMINI_API_KEY", "")
    OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")
    
    # Supabase
    SUPABASE_URL: str = os.getenv("SUPABASE_URL", "")
    SUPABASE_SERVICE_KEY: str = os.getenv("SUPABASE_SERVICE_KEY", "")
    
    # MAF Feature Toggle
    USE_MAF: bool = os.getenv("USE_MAF", "0") == "1"
    
    # MAF Configuration
    MAF_STRICT_JSON: bool = os.getenv("MAF_STRICT_JSON", "1") == "1"
    MAF_MAX_ITERS: int = int(os.getenv("MAF_MAX_ITERS", "2"))
    MAF_MIN_QUALITY_DELTA: float = float(os.getenv("MAF_MIN_QUALITY_DELTA", "0.05"))
    MAF_STOP_ON_REGRESSION: bool = os.getenv("MAF_STOP_ON_REGRESSION", "0") == "1"
    MAF_RAG_K: int = int(os.getenv("MAF_RAG_K", "8"))
    # Phase 8: RAG as context provider
    # Values: disabled|per_step|per_phase
    MAF_RAG_MODE: str = os.getenv("MAF_RAG_MODE", "per_step")
    MAF_RAG_MIN_SCORE: float = float(os.getenv("MAF_RAG_MIN_SCORE", "0.0"))
    MAF_RAG_QUERY_CAP: int = int(os.getenv("MAF_RAG_QUERY_CAP", "800"))
    # Optional rollout guard: restrict which domains are allowed to use RAG in a deployment.
    # Comma-separated list, e.g. "hospital,finance,ecommerce".
    MAF_RAG_ALLOWED_DOMAINS: str = os.getenv("MAF_RAG_ALLOWED_DOMAINS", "hospital,finance,ecommerce")
    # If enabled, reject RAG injection when domain is outside allowed rollout domains.
    MAF_RAG_ENFORCE_ROLLOUT: bool = os.getenv("MAF_RAG_ENFORCE_ROLLOUT", "0") == "1"
    
    @staticmethod
    def validate():
        """Validate required settings"""
        if not Settings.DATABASE_URL:
            raise RuntimeError("DATABASE_URL is not set")
        if not Settings.GEMINI_API_KEY:
            raise RuntimeError("GEMINI_API_KEY is not set")


# Global settings instance
settings = Settings()


# Backward compatibility with db/settings.py
def get_database_url() -> str:
    """Get database URL (backward compatibility)"""
    if not settings.DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not set")
    return settings.DATABASE_URL


__all__ = ["settings", "Settings", "get_database_url"]
