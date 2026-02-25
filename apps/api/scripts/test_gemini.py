# scripts/test_gemini.py

import os
from pathlib import Path

from dotenv import load_dotenv
import google.generativeai as genai


def load_root_env() -> Path:
    """
    Walk up from this file until we find a .env.
    This makes it work even if folder layout changes a bit.
    """
    current = Path(__file__).resolve()

    for parent in [current.parent, *current.parents]:
        candidate = parent / ".env"
        if candidate.is_file():
            load_dotenv(candidate)
            print("Loaded .env from:", candidate)
            return candidate

    raise FileNotFoundError("Could not find .env by walking up directories.")


def main() -> None:
    env_path = load_root_env()

    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise SystemExit(f"GEMINI_API_KEY is not set. (Checked {env_path})")

    model_id = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite")

    print("GEMINI_API_KEY loaded (first 6 chars):", api_key[:6], "********")
    print("Using model:", model_id)

    genai.configure(api_key=api_key)
    model = genai.GenerativeModel(model_id)

    resp = model.generate_content(
        'Return ONLY this JSON: {"hello": "world"}'
    )

    print("Gemini raw output:")
    print(resp.text)


if __name__ == "__main__":
    main()
