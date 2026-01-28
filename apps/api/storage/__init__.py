"""
Storage module for artifact persistence.

Provides abstraction over object storage backends (Supabase, Railway volumes, etc.)
"""
from .base import StorageAdapter, StoredObject
from .supabase import SupabaseStorage

__all__ = ["StorageAdapter", "StoredObject", "SupabaseStorage"]
