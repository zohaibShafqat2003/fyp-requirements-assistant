import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from apps/api/ directory
api_root = Path(__file__).parent.parent  # apps/api/
env_path = api_root / ".env"
load_dotenv(env_path)

def get_database_url() -> str:
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set")
    return url
