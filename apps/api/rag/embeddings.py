"""
Centralized embedding model loader for RAG and validation.

Loads once per process via @lru_cache, preventing repeated torch DLL init issues.
"""
from functools import lru_cache


@lru_cache(maxsize=1)
def get_embed_model():
    """
    Load and cache the sentence transformer embedding model.
    
    Returns:
        SentenceTransformer instance for "all-MiniLM-L6-v2"
    """
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer("all-MiniLM-L6-v2")
